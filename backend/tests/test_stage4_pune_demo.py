"""Stage 4 regression tests: small Pune demo, role logins and location.

These tests use an isolated SQLite database and dependency override so the
shared verification database is never modified.
"""

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.main import app
from app.models.models import Address, Product, Role, Store, User
from app.seed_data import _ensure_categories, _ensure_roles
from app.seed_stage4 import (
    DEMO_CATALOGUE_OWNER_EMAIL,
    DEMO_EMAILS,
    DEMO_MARKER,
    DEMO_OWNER_SHOP,
    STAGE4_DEMO_PRODUCTS,
    STAGE4_DEMO_SHOPS,
    seed_stage4_pune_demo,
)
from app.services.geo import haversine_distance_km

# Throwaway credential for the isolated test database only; never a real demo password.
TEST_DEMO_PASSWORD = "bazaar-stage4-local-test-password"


BACKEND_DIR = Path(__file__).resolve().parents[1]
TEMP_DB_DIR = BACKEND_DIR / ".pytest_temp"
TEMP_DB_DIR.mkdir(parents=True, exist_ok=True)


@pytest.fixture
def stage4():
    db_path = TEMP_DB_DIR / f"stage4_{uuid.uuid4().hex[:10]}.db"
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    previous_overrides = dict(app.dependency_overrides)

    def override_get_db():
        session = SessionFactory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    session = SessionFactory()
    try:
        role_map = _ensure_roles(session)
        category_map = _ensure_categories(session)
        seeded = seed_stage4_pune_demo(
            session,
            role_map=role_map,
            category_map=category_map,
            password=TEST_DEMO_PASSWORD,
        )
    finally:
        session.close()

    client = TestClient(app)
    yield client, SessionFactory, seeded

    app.dependency_overrides.clear()
    app.dependency_overrides.update(previous_overrides)
    client.close()
    engine.dispose()
    db_path.unlink(missing_ok=True)


def _login(client, email):
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": TEST_DEMO_PASSWORD},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    return {"Authorization": f"Bearer {payload['access_token']}"}, payload["user"]


def _store_products(session, store_id):
    return session.query(Product).filter(Product.store_id == store_id).all()


def test_stage4_seed_adds_only_requested_shops_with_small_labelled_catalogue(stage4):
    client, SessionFactory, seeded = stage4
    assert client is not None
    category_response = client.get("/api/categories")
    assert category_response.status_code == 200, category_response.text
    category_slugs = {item["slug"] for item in category_response.json()}
    assert {seed.category_slug for seed in STAGE4_DEMO_SHOPS}.issubset(category_slugs)

    session = SessionFactory()
    try:
        stores = session.query(Store).all()
        assert len(stores) == 5
        assert {store.name for store in stores} == {seed.name for seed in STAGE4_DEMO_SHOPS}
        assert all(store.city == "Pune" for store in stores)
        assert all(store.verification_status == "approved" for store in stores)
        assert all("DEMO DATA" in (store.description or "") for store in stores)
        assert all("Approximate demo location" in store.address for store in stores)
        assert all(round(store.latitude, 3) == store.latitude for store in stores)
        assert all(round(store.longitude, 3) == store.longitude for store in stores)

        products = session.query(Product).all()
        assert len(products) == 25
        for store in stores:
            store_products = _store_products(session, store.id)
            assert 4 <= len(store_products) <= 6
            assert len(store_products) == 5
            expected_categories = {
                seed.category_name for seed in STAGE4_DEMO_PRODUCTS[store.name]
            }
            assert {product.category_name for product in store_products} == expected_categories
            assert all(DEMO_MARKER in (product.description or "") for product in store_products)

        low_stock = next(
            product
            for product in _store_products(session, seeded["store_ids"][DEMO_OWNER_SHOP])
            if product.name == "Chocolate Sundae"
        )
        assert low_stock.stock_quantity == 2
        assert low_stock.stock_quantity <= low_stock.low_stock_threshold
    finally:
        session.close()


def test_three_demo_logins_have_correct_roles_and_scoped_dashboards(stage4):
    client, SessionFactory, seeded = stage4
    customer_headers, customer = _login(client, DEMO_EMAILS["customer"])
    owner_headers, owner = _login(client, DEMO_EMAILS["shopkeeper"])
    admin_headers, admin = _login(client, DEMO_EMAILS["admin"])

    assert customer["role"] == "customer"
    assert owner["role"] == "shopkeeper"
    assert admin["role"] == "admin"

    wishlist = client.get("/api/wishlist", headers=customer_headers)
    assert wishlist.status_code == 200, wishlist.text
    assert len(wishlist.json()) == 3

    orders = client.get("/api/orders/my-orders", headers=customer_headers)
    assert orders.status_code == 200, orders.text
    assert orders.json()["meta"]["total"] == 2
    assert all(
        "DEMO DATA" in (order["customer_notes"] or "")
        for order in orders.json()["data"]
    )

    session = SessionFactory()
    try:
        assert session.query(Address).filter(Address.user_id == customer["id"]).count() == 1
        owned = session.query(Store).filter(Store.shopkeeper_id == owner["id"]).all()
        assert len(owned) == 1
        assert owned[0].name == DEMO_OWNER_SHOP
    finally:
        session.close()

    my_store = client.get("/api/stores/my-store", headers=owner_headers)
    assert my_store.status_code == 200, my_store.text
    assert my_store.json()["name"] == DEMO_OWNER_SHOP

    owner_products = client.get(
        f"/api/products?store_id={my_store.json()['id']}&page_size=100",
        headers=owner_headers,
    )
    assert owner_products.status_code == 200, owner_products.text
    assert owner_products.json()["meta"]["total"] == 5

    owner_orders = client.get("/api/orders/store-orders", headers=owner_headers)
    assert owner_orders.status_code == 200, owner_orders.text
    assert owner_orders.json()["meta"]["total"] == 3

    low_stock = client.get("/api/products/store/low-stock", headers=owner_headers)
    assert low_stock.status_code == 200, low_stock.text
    assert any(item["name"] == "Chocolate Sundae" for item in low_stock.json())

    assert client.get("/api/admin/overview", headers=customer_headers).status_code == 403
    overview = client.get("/api/admin/overview", headers=admin_headers)
    assert overview.status_code == 200, overview.text
    assert overview.json()["total_shops"] >= 5

    users = client.get("/api/admin/users?page_size=100", headers=admin_headers)
    assert users.status_code == 200, users.text
    admin_emails = {item["email"] for item in users.json()["data"]}
    assert set(DEMO_EMAILS.values()).issubset(admin_emails)

    admin_stores = client.get("/api/stores/admin/all?page_size=100", headers=admin_headers)
    assert admin_stores.status_code == 200, admin_stores.text
    assert {seed.name for seed in STAGE4_DEMO_SHOPS}.issubset(
        {item["name"] for item in admin_stores.json()["data"]}
    )

    admin_products = client.get(
        f"/api/products?store_id={seeded['store_ids'][DEMO_OWNER_SHOP]}&page_size=100",
        headers=admin_headers,
    )
    assert admin_products.status_code == 200, admin_products.text
    assert admin_products.json()["meta"]["total"] == 5

    admin_orders = client.get("/api/orders/admin/all?page_size=100", headers=admin_headers)
    assert admin_orders.status_code == 200, admin_orders.text
    order_numbers = {item["order_number"] for item in admin_orders.json()["data"]}
    assert "DEMO-PUNE-C001" in order_numbers
    assert "DEMO-PUNE-S001" in order_numbers
    assert seeded["user_ids"]["shopkeeper"] == owner["id"]


def test_stage4_seed_is_idempotent_and_does_not_overwrite_existing_rows(stage4):
    client, SessionFactory, seeded = stage4
    assert client is not None
    session = SessionFactory()
    try:
        customer = (
            session.query(User).filter(User.email == DEMO_EMAILS["customer"]).first()
        )
        customer.full_name = "Preserved Existing Name"
        product = (
            session.query(Product).filter(Product.name == "Veg Cheese Burger").first()
        )
        product.price = 999.0
        session.commit()

        before = (
            session.query(User).count(),
            session.query(Store).count(),
            session.query(Product).count(),
        )
        seed_stage4_pune_demo(
            session,
            role_map={role.name: role.id for role in session.query(Role).all()},
            password=TEST_DEMO_PASSWORD,
        )
        after = (
            session.query(User).count(),
            session.query(Store).count(),
            session.query(Product).count(),
        )
        assert after == before

        session.refresh(customer)
        session.refresh(product)
        assert customer.full_name == "Preserved Existing Name"
        assert product.price == 999.0
        assert seeded["user_ids"]["customer"] == customer.id

        catalogue_owner = (
            session.query(User)
            .filter(User.email == DEMO_CATALOGUE_OWNER_EMAIL)
            .first()
        )
        assert catalogue_owner is not None
        assert catalogue_owner.role == "shopkeeper"
    finally:
        session.close()


def test_location_calculations_sorting_radius_and_changing_location(stage4):
    client, SessionFactory, seeded = stage4
    assert seeded is not None
    assert haversine_distance_km(18.520, 73.856, 18.520, 73.856) == pytest.approx(0.0)
    assert haversine_distance_km(18.520, 73.856, 19.520, 73.856) == pytest.approx(
        111.19, abs=0.2
    )
    assert haversine_distance_km(18.520, 73.856, 18.523, 73.842) == pytest.approx(
        haversine_distance_km(18.523, 73.842, 18.520, 73.856)
    )

    centre = {"latitude": 18.520, "longitude": 73.856}
    expected_order = sorted(
        STAGE4_DEMO_SHOPS,
        key=lambda seed: haversine_distance_km(
            centre["latitude"], centre["longitude"], seed.latitude, seed.longitude
        ),
    )
    response = client.get(
        "/api/stores",
        params={"latitude": centre["latitude"], "longitude": centre["longitude"], "radius_km": 10, "page_size": 50},
    )
    assert response.status_code == 200, response.text
    results = response.json()["data"]
    assert [item["name"] for item in results] == [seed.name for seed in expected_order]
    assert all(item["distance_km"] <= 10 for item in results)

    narrow = client.get(
        "/api/stores",
        params={"latitude": centre["latitude"], "longitude": centre["longitude"], "radius_km": 5, "page_size": 50},
    )
    assert narrow.status_code == 200, narrow.text
    assert len(narrow.json()["data"]) < len(results)
    assert all(item["distance_km"] <= 5 for item in narrow.json()["data"])

    changed = client.get(
        "/api/stores",
        params={"latitude": 18.548, "longitude": 73.909, "radius_km": 10, "page_size": 50},
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["data"][0]["name"] == "Croma"
    assert changed.json()["data"][0]["distance_km"] == pytest.approx(0.0, abs=0.01)

    nearby = client.get(
        "/api/ai/nearby-stores",
        params={"latitude": centre["latitude"], "longitude": centre["longitude"], "radius_km": 10},
    )
    assert nearby.status_code == 200, nearby.text
    nearby_names = [item["name"] for item in nearby.json()["stores"]]
    assert nearby_names == [seed.name for seed in expected_order]
