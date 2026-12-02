"""Stage 5 regression tests for critical and high-priority backend fixes."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from tests.conftest import (
    create_product,
    create_shop_with_owner,
    make_admin,
    register_user,
)

from app.models.models import Product


def _place_pickup_order(client: TestClient, customer_headers: dict, shop: dict, product: dict, quantity: int = 1):
    response = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "store_id": shop["store"]["id"],
            "items": [{"product_id": product["id"], "quantity": quantity}],
            "order_type": "pickup",
            "payment_method": "cash_on_delivery",
            "delivery_address": "Collection counter",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_shopkeeper_analytics_with_real_order_returns_200(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], price=120.0, stock_quantity=8)
    customer_headers, _ = register_user(client, "analyticscustomer")
    _place_pickup_order(client, customer_headers, shop, product, quantity=2)

    response = client.get("/api/analytics/shopkeeper", headers=shop["shop_headers"])
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["has_store"] is True
    assert payload["total_orders"] == 1
    assert payload["total_sales"] == 240.0
    assert payload["today_sales"] == 240.0


def test_delivery_reads_require_order_ownership(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=6)
    owner_headers, _ = register_user(client, "deliveryowner")
    customer_headers, _ = register_user(client, "deliverybuyer")
    other_shop = create_shop_with_owner(client)
    other_customer_headers, _ = register_user(client, "otherdeliverybuyer")

    order = _place_pickup_order(client, customer_headers, shop, product)
    order_id = order["id"]

    owner_read = client.get(f"/api/delivery/order/{order_id}", headers=owner_headers)
    assert owner_read.status_code == 403
    other_owner_events = client.get(f"/api/delivery/order/{order_id}/events", headers=other_shop["shop_headers"])
    assert other_owner_events.status_code == 403
    other_customer_read = client.get(f"/api/delivery/order/{order_id}", headers=other_customer_headers)
    assert other_customer_read.status_code == 403

    customer_read = client.get(f"/api/delivery/order/{order_id}", headers=customer_headers)
    assert customer_read.status_code == 200
    assert customer_read.json()["order_id"] == order_id
    events = client.get(f"/api/delivery/order/{order_id}/events", headers=customer_headers)
    assert events.status_code == 200

    shopkeeper_read = client.get(f"/api/delivery/order/{order_id}", headers=shop["shop_headers"])
    assert shopkeeper_read.status_code == 200


def test_delivery_websocket_rejects_unrelated_shopkeeper(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=6)
    customer_headers, _ = register_user(client, "wsbuyer")
    unrelated_shop = create_shop_with_owner(client)
    order = _place_pickup_order(client, customer_headers, shop, product)

    store_trackers = client.get(
        f"/api/delivery/store/{shop['store']['id']}", headers=shop["shop_headers"]
    )
    assert store_trackers.status_code == 200, store_trackers.text
    tracker = next(t for t in store_trackers.json() if t["order_id"] == order["id"])
    tracker_id = tracker["id"]

    token = unrelated_shop["shop_headers"]["Authorization"].split(" ", 1)[1]
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect(
            f"/api/delivery/ws/{tracker_id}", subprotocols=["bearer", token]
        ):
            pass
    assert exc.value.code == 4403


def test_order_status_transitions_are_validated_and_restock_is_idempotent(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=5)
    customer_headers, _ = register_user(client, "statusbuyer")
    order = _place_pickup_order(client, customer_headers, shop, product, quantity=2)

    invalid = client.put(
        f"/api/orders/{order['id']}/status",
        headers=shop["shop_headers"],
        json={"status": "delivered"},
    )
    assert invalid.status_code == 400

    confirmed = client.put(
        f"/api/orders/{order['id']}/status",
        headers=shop["shop_headers"],
        json={"status": "confirmed"},
    )
    assert confirmed.status_code == 200

    cancelled = client.put(
        f"/api/orders/{order['id']}/status",
        headers=shop["shop_headers"],
        json={"status": "cancelled"},
    )
    assert cancelled.status_code == 200

    db.expire_all()
    assert db.query(Product).filter(Product.id == product["id"]).one().stock_quantity == 5

    reopen = client.put(
        f"/api/orders/{order['id']}/status",
        headers=shop["shop_headers"],
        json={"status": "placed"},
    )
    assert reopen.status_code == 400
    db.expire_all()
    assert db.query(Product).filter(Product.id == product["id"]).one().stock_quantity == 5


def _create_pending_store(client, label: str):
    headers, user = register_user(client, label, role="shopkeeper")
    categories = client.get("/api/categories").json()
    response = client.post(
        "/api/stores",
        headers=headers,
        json={
            "name": f"Pending Shop {label}",
            "category_id": categories[0]["id"],
            "address": "1 Pending Street",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pincode": "560001",
            "phone": "+91 90000 33333",
        },
    )
    assert response.status_code == 201, response.text
    return {"headers": headers, "user": user, "store": response.json()}


def test_public_catalogue_hides_unapproved_stores_and_products(client):
    pending = _create_pending_store(client, "hiddenstore")
    product = create_product(client, pending["headers"], name="Hidden Pending Product")

    public_products = client.get("/api/products", params={"search": "Hidden Pending Product"})
    assert public_products.status_code == 200
    assert all(item["id"] != product["id"] for item in public_products.json()["data"])

    public_detail = client.get(f"/api/products/{product['id']}")
    assert public_detail.status_code == 404
    owner_detail = client.get(f"/api/products/{product['id']}", headers=pending["headers"])
    assert owner_detail.status_code == 200
    admin_headers, _ = make_admin(client)
    admin_detail = client.get(f"/api/products/{product['id']}", headers=admin_headers)
    assert admin_detail.status_code == 200

    public_store = client.get(f"/api/stores/{pending['store']['id']}")
    assert public_store.status_code == 404
    owner_store = client.get(f"/api/stores/{pending['store']['id']}", headers=pending["headers"])
    assert owner_store.status_code == 200


def test_store_radius_filter_applies_with_category(client):
    first = create_shop_with_owner(client)
    second = create_shop_with_owner(client)
    category_id = first["category_id"]

    for shop, latitude, longitude in ((first, 12.9716, 77.5946), (second, 28.6139, 77.2090)):
        updated = client.put(
            "/api/stores/my-store",
            headers=shop["shop_headers"],
            json={"latitude": latitude, "longitude": longitude},
        )
        assert updated.status_code == 200, updated.text

    response = client.get(
        "/api/stores",
        params={
            "category_id": category_id,
            "latitude": 12.9716,
            "longitude": 77.5946,
            "radius_km": 5,
            "page_size": 100,
        },
    )
    assert response.status_code == 200, response.text
    ids = [store["id"] for store in response.json()["data"]]
    assert first["store"]["id"] in ids
    assert second["store"]["id"] not in ids


def test_remote_image_urls_are_rejected(client):
    shop = create_shop_with_owner(client)
    remote_product = client.post(
        "/api/products",
        headers=shop["shop_headers"],
        json={
            "name": "Remote Image Rejection Test",
            "price": 10.0,
            "image_url": "https://example.test/remote.jpg",
        },
    )
    assert remote_product.status_code == 422

    local_product = create_product(client, shop["shop_headers"], image_url="/images/products/test-product.jpg")
    assert local_product["image_url"] == "/images/products/test-product.jpg"

    remote_store_image = client.post(
        "/api/stores",
        headers=register_user(client, "remoteimagestore", role="shopkeeper")[0],
        json={
            "name": "Remote Store Image",
            "category_id": client.get("/api/categories").json()[0]["id"],
            "address": "1 Test Street",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pincode": "560001",
            "phone": "+91 90000 44444",
            "banner_url": "https://example.test/banner.jpg",
        },
    )
    assert remote_store_image.status_code == 422


def test_order_creation_rejects_shopkeepers_and_invalid_order_types(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=5)
    customer_headers, _ = register_user(client, "invalidorderbuyer")

    shopkeeper_attempt = client.post(
        "/api/orders",
        headers=shop["shop_headers"],
        json={
            "store_id": shop["store"]["id"],
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )
    assert shopkeeper_attempt.status_code == 403

    invalid_type = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "store_id": shop["store"]["id"],
            "items": [{"product_id": product["id"], "quantity": 1}],
            "order_type": "rocket",
        },
    )
    assert invalid_type.status_code == 422

    invalid_checkout_role = client.post(
        "/api/cart/checkout",
        headers=shop["shop_headers"],
        json={"shop_id": shop["store"]["id"]},
    )
    assert invalid_checkout_role.status_code == 403
