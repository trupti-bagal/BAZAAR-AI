"""Shared Stage 2 test fixtures.

Environment variables are set at import time, before `app.main` is imported,
so the application's config/engine bind to an isolated test database.
"""

import os
import sys
import uuid
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB_DIR = BACKEND_DIR / ".pytest_temp"
TEST_DB_PATH = TEST_DB_DIR / f"bazaar_stage2_{uuid.uuid4().hex[:10]}.db"
TEST_DB_DIR.mkdir(parents=True, exist_ok=True)

os.environ["SECRET_KEY"] = "stage2-verification-secret-key-not-for-production"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["LLM_API_KEY"] = ""
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.core.database import SessionLocal, engine  # noqa: E402
from app.core.security import get_password_hash  # noqa: E402
from app.models.models import Role, User  # noqa: E402

TEST_PASSWORD = "TestPass123"
ADMIN_PASSWORD = "AdminPass123"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@example.test"


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def register_user(client: TestClient, prefix: str, role: str = "customer", password: str = TEST_PASSWORD):
    email = unique_email(prefix)
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": f"Test {prefix.title()}",
            "password": password,
            "role": role,
            "phone": "+91 90000 00000",
        },
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    return auth_headers(payload["access_token"]), payload["user"]


def login(client: TestClient, email: str, password: str = TEST_PASSWORD):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    payload = response.json()
    return auth_headers(payload["access_token"]), payload["user"]


def make_admin(client: TestClient):
    """Create an admin directly (public registration is intentionally blocked)."""
    email = unique_email("admin")
    session = SessionLocal()
    try:
        role = session.query(Role).filter(Role.name == "admin").first()
        assert role is not None, "Admin role reference data was not seeded"
        admin = User(
            email=email,
            full_name="Verification Admin",
            hashed_password=get_password_hash(ADMIN_PASSWORD),
            role="admin",
            role_id=role.id,
            is_active=True,
        )
        session.add(admin)
        session.commit()
        session.refresh(admin)
        admin_id = admin.id
    finally:
        session.close()
    headers, user = login(client, email, ADMIN_PASSWORD)
    assert user["id"] == admin_id
    return headers, user


def create_shop_with_owner(client: TestClient):
    """Register a shopkeeper, onboard a shop, and have an admin approve it."""
    shop_headers, shopkeeper = register_user(client, "shopkeeper", role="shopkeeper")
    admin_headers, _ = make_admin(client)

    categories = client.get("/api/categories").json()
    assert categories, "Categories were not seeded"
    category_id = categories[0]["id"]

    store_response = client.post(
        "/api/stores",
        headers=shop_headers,
        json={
            "name": f"Test Shop {uuid.uuid4().hex[:6]}",
            "category_id": category_id,
            "description": "Verification shop",
            "address": "1 Verification Street",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pincode": "560001",
            "phone": "+91 90000 11111",
            "delivery_fee": 10.0,
            "min_order_amount": 0.0,
        },
    )
    assert store_response.status_code == 201, store_response.text
    store = store_response.json()

    verify_response = client.post(
        f"/api/stores/admin/{store['id']}/verify",
        headers=admin_headers,
        json={"status": "approved"},
    )
    assert verify_response.status_code == 200, verify_response.text
    return {
        "shop_headers": shop_headers,
        "shopkeeper": shopkeeper,
        "admin_headers": admin_headers,
        "store": verify_response.json(),
        "category_id": category_id,
    }


def create_product(client: TestClient, shop_headers: dict, **overrides):
    payload = {
        "name": f"Verification Product {uuid.uuid4().hex[:6]}",
        "description": "A product used by the Stage 2 verification suite.",
        "sku": f"SKU-{uuid.uuid4().hex[:8]}",
        "brand": "Bazaar Test",
        "category_name": "Essentials",
        "price": 25.0,
        "stock_quantity": 20,
        "low_stock_threshold": 3,
        "image_url": "/images/products/test-product.jpg",
        "unit": "pcs",
    }
    payload.update(overrides)
    response = client.post("/api/products", headers=shop_headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


ADDRESS_PAYLOAD = {
    "label": "home",
    "line1": "12 Test Layout",
    "line2": "Near Verification Park",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pincode": "560001",
    "country": "India",
    "phone": "+91 90000 22222",
    "is_default": True,
}
