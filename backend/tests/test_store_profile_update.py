"""Stage 5 regressions for shop profile persistence and ownership scope."""

import uuid

from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.models.models import Store
from tests.conftest import (
    create_product,
    create_shop_with_owner,
    make_admin,
    register_user,
)


def test_profile_update_persists_all_editable_fields(client: TestClient):
    shop = create_shop_with_owner(client)
    response = client.put(
        "/api/stores/my-store",
        headers=shop["shop_headers"],
        json={
            "name": "Updated Shop",
            "description": "Stage 5 profile regression",
            "address": "42 Market Road",
            "city": "Pune",
            "state": "Maharashtra",
            "pincode": "411001",
            "phone": "+91 90000 22222",
            "email": "shop@example.test",
            "latitude": 18.5236,
            "longitude": 73.8499,
            "opens_at": "09:00 AM",
            "closes_at": "08:00 PM",
            "delivery_enabled": False,
            "pickup_enabled": True,
            "min_order_amount": 199.0,
            "delivery_fee": 25.5,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["name"] == "Updated Shop"
    assert body["latitude"] == 18.5236
    assert body["longitude"] == 73.8499
    assert body["delivery_enabled"] is False
    assert body["delivery_fee"] == 25.5

    refreshed = client.get("/api/stores/my-store", headers=shop["shop_headers"])
    assert refreshed.status_code == 200
    saved = refreshed.json()
    for key, expected in (
        ("name", "Updated Shop"),
        ("description", "Stage 5 profile regression"),
        ("address", "42 Market Road"),
        ("city", "Pune"),
        ("state", "Maharashtra"),
        ("pincode", "411001"),
        ("phone", "+91 90000 22222"),
        ("email", "shop@example.test"),
        ("latitude", 18.5236),
        ("longitude", 73.8499),
        ("opens_at", "09:00 AM"),
        ("closes_at", "08:00 PM"),
        ("delivery_enabled", False),
        ("pickup_enabled", True),
        ("min_order_amount", 199.0),
        ("delivery_fee", 25.5),
    ):
        assert saved[key] == expected, key


def test_profile_update_rejects_unknown_keys_and_invalid_values(client: TestClient):
    shop = create_shop_with_owner(client)

    unknown = client.put(
        "/api/stores/my-store",
        headers=shop["shop_headers"],
        json={"store_name": "Silently Ignored"},
    )
    assert unknown.status_code == 422, unknown.text
    assert client.get("/api/stores/my-store", headers=shop["shop_headers"]).json()["name"] != "Silently Ignored"

    null_name = client.put(
        "/api/stores/my-store",
        headers=shop["shop_headers"],
        json={"name": None},
    )
    assert null_name.status_code == 422, null_name.text

    negative_fee = client.put(
        "/api/stores/my-store",
        headers=shop["shop_headers"],
        json={"delivery_fee": -5},
    )
    assert negative_fee.status_code == 422, negative_fee.text

    bad_category = client.put(
        "/api/stores/my-store",
        headers=shop["shop_headers"],
        json={"category_id": 99999},
    )
    assert bad_category.status_code == 404, bad_category.text

    bad_coordinates = client.put(
        "/api/stores/my-store",
        headers=shop["shop_headers"],
        json={"latitude": 100, "longitude": 73.8},
    )
    assert bad_coordinates.status_code == 422, bad_coordinates.text


def test_saved_get_response_can_be_resubmitted(client: TestClient):
    shop = create_shop_with_owner(client)
    current = client.get("/api/stores/my-store", headers=shop["shop_headers"]).json()
    current["name"] = "Resubmitted Shop"
    response = client.put(
        "/api/stores/my-store",
        headers=shop["shop_headers"],
        json=current,
    )
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Resubmitted Shop"


def test_profile_update_is_scoped_to_owned_store(client: TestClient):
    shop = create_shop_with_owner(client)
    session = SessionLocal()
    try:
        second = Store(
            shopkeeper_id=shop["shopkeeper"]["id"],
            category_id=shop["category_id"],
            name="Second Owned Shop",
            address="2 Market Road",
            city="Pune",
            state="Maharashtra",
            pincode="411001",
            phone="+91 90000 33333",
            is_verified=True,
            verification_status="approved",
        )
        session.add(second)
        session.commit()
        second_id = second.id
    finally:
        session.close()

    scoped = client.put(
        f"/api/stores/my-store?store_id={second_id}",
        headers=shop["shop_headers"],
        json={"name": "Renamed Second Shop"},
    )
    assert scoped.status_code == 200, scoped.text
    assert scoped.json()["id"] == second_id

    scoped_get = client.get(
        f"/api/stores/my-store?store_id={second_id}",
        headers=shop["shop_headers"],
    )
    assert scoped_get.status_code == 200
    assert scoped_get.json()["name"] == "Renamed Second Shop"
    assert client.get("/api/stores/my-store", headers=shop["shop_headers"]).json()["name"] == shop["store"]["name"]

    other_shop = create_shop_with_owner(client)
    foreign = client.put(
        f"/api/stores/my-store?store_id={other_shop['store']['id']}",
        headers=shop["shop_headers"],
        json={"name": "Stolen Shop"},
    )
    assert foreign.status_code == 404, foreign.text
    assert client.get("/api/stores/my-store", headers=other_shop["shop_headers"]).json()["name"] == other_shop["store"]["name"]


def test_profile_update_requires_shopkeeper_role(client: TestClient):
    shop = create_shop_with_owner(client)
    customer_headers, _ = register_user(client, "buyer")
    admin_headers, _ = make_admin(client)

    for headers in (customer_headers, admin_headers):
        response = client.put(
            "/api/stores/my-store",
            headers=headers,
            json={"name": "Unauthorized Change"},
        )
        assert response.status_code == 403, response.text

    assert client.get("/api/stores/my-store", headers=shop["shop_headers"]).json()["name"] == shop["store"]["name"]


def test_shopkeeper_can_clear_order_note(client: TestClient):
    shop = create_shop_with_owner(client)
    customer_headers, _ = register_user(client, "buyer")
    product = create_product(client, shop["shop_headers"], price=120.0, stock_quantity=5)
    placed = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "store_id": shop["store"]["id"],
            "items": [{"product_id": product["id"], "quantity": 1}],
            "order_type": "pickup",
            "payment_method": "cash_on_delivery",
            "delivery_address": "Collection counter",
        },
    )
    assert placed.status_code == 201, placed.text
    order_id = placed.json()["id"]

    noted = client.put(
        f"/api/orders/{order_id}/status",
        headers=shop["shop_headers"],
        json={"status": "confirmed", "shopkeeper_notes": "Ready for pickup"},
    )
    assert noted.status_code == 200, noted.text

    cleared = client.put(
        f"/api/orders/{order_id}/status",
        headers=shop["shop_headers"],
        json={"status": "confirmed", "shopkeeper_notes": ""},
    )
    assert cleared.status_code == 200, cleared.text

    detail = client.get(f"/api/orders/{order_id}", headers=shop["shop_headers"])
    assert detail.status_code == 200, detail.text
    assert detail.json()["shopkeeper_notes"] in (None, "")


def test_store_creation_accepts_coordinates(client: TestClient):
    headers, _ = register_user(client, "shopkeeper", role="shopkeeper")
    categories = client.get("/api/categories").json()
    response = client.post(
        "/api/stores",
        headers=headers,
        json={
            "name": f"Coordinate Shop {uuid.uuid4().hex[:6]}",
            "category_id": categories[0]["id"],
            "address": "1 Discovery Lane",
            "city": "Pune",
            "state": "Maharashtra",
            "pincode": "411001",
            "phone": "+91 90000 44444",
            "latitude": 18.5236,
            "longitude": 73.8499,
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["latitude"] == 18.5236
    assert response.json()["longitude"] == 73.8499
