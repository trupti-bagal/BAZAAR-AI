"""Cart checkout, order lifecycle, stock movement and tracking tests."""

from app.models.models import Cart, CartItem, Inventory, Notification, Order
from tests.conftest import ADDRESS_PAYLOAD, create_product, create_shop_with_owner, register_user


def _setup_customer_with_address(client):
    headers, user = register_user(client, "buyer")
    address = client.post(
        "/api/customers/addresses", headers=headers, json=ADDRESS_PAYLOAD
    )
    assert address.status_code == 201, address.text
    return headers, user, address.json()


def test_cart_add_update_remove_and_clear(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=10)
    customer_headers, customer = register_user(client, "cartuser")

    added = client.post(
        "/api/cart/items",
        headers=customer_headers,
        json={"product_id": product["id"], "quantity": 2},
    )
    assert added.status_code == 200
    body = added.json()
    assert body["item_count"] == 2
    assert body["subtotal"] == round(product["price"] * 2, 2)
    assert body["items"][0]["shop_id"] == shop["store"]["id"]

    merged = client.post(
        "/api/cart/items",
        headers=customer_headers,
        json={"product_id": product["id"], "quantity": 1},
    )
    assert merged.json()["item_count"] == 3

    updated = client.put(
        f"/api/cart/items/{product['id']}",
        headers=customer_headers,
        json={"quantity": 5},
    )
    assert updated.json()["item_count"] == 5

    removed = client.delete(
        f"/api/cart/items/{product['id']}", headers=customer_headers
    )
    assert removed.json()["item_count"] == 0

    db.expire_all()
    assert db.query(Cart).filter(Cart.customer_id == customer["id"]).count() == 1
    assert db.query(CartItem).filter(CartItem.product_id == product["id"]).count() == 0


def test_cart_rejects_more_than_available_stock(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=2)
    customer_headers, _ = register_user(client, "stockcart")

    response = client.post(
        "/api/cart/items",
        headers=customer_headers,
        json={"product_id": product["id"], "quantity": 3},
    )
    assert response.status_code == 400
    assert "Insufficient stock" in response.json()["detail"]

    clear = client.delete("/api/cart", headers=customer_headers)
    assert clear.status_code == 200
    assert clear.json()["data"]["item_count"] == 0


def test_cart_checkout_creates_order_moves_stock_and_notifies(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], price=50.0, stock_quantity=9)
    customer_headers, customer, address = _setup_customer_with_address(client)

    added = client.post(
        "/api/cart/items",
        headers=customer_headers,
        json={"product_id": product["id"], "quantity": 3},
    )
    assert added.status_code == 200

    checkout = client.post(
        "/api/cart/checkout",
        headers=customer_headers,
        json={
            "shop_id": shop["store"]["id"],
            "address_id": address["id"],
            "order_type": "delivery",
            "payment_method": "cash_on_delivery",
            "customer_notes": "Leave at the door",
        },
    )
    assert checkout.status_code == 201, checkout.text
    order = checkout.json()
    assert order["status"] == "placed"
    assert order["payment_method"] == "cash_on_delivery"
    assert order["payment_status"] == "pending"
    assert order["subtotal"] == 150.0
    assert order["delivery_fee"] == 10.0
    assert order["total_amount"] == 160.0
    assert "Test Layout" in order["delivery_address"]

    db.expire_all()
    assert db.query(Inventory).filter(Inventory.product_id == product["id"]).one().quantity == 6
    cart = db.query(Cart).filter(Cart.customer_id == customer["id"]).one()
    assert db.query(CartItem).filter(CartItem.cart_id == cart.id).count() == 0
    assert db.query(Order).filter(Order.id == order["id"]).one().order_number == order["order_number"]
    assert (
        db.query(Notification)
        .filter(Notification.user_id == shop["shopkeeper"]["id"], Notification.type == "order")
        .count()
        >= 1
    )
    assert (
        db.query(Notification)
        .filter(Notification.user_id == customer["id"], Notification.related_id == order["id"])
        .count()
        >= 1
    )

    empty_checkout = client.post(
        "/api/cart/checkout",
        headers=customer_headers,
        json={"shop_id": shop["store"]["id"]},
    )
    assert empty_checkout.status_code == 400


def test_cart_available_stock_excludes_reserved_quantity(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=4)
    customer_headers, _ = register_user(client, "reservedstock")

    added = client.post(
        "/api/cart/items",
        headers=customer_headers,
        json={"product_id": product["id"], "quantity": 1},
    )
    assert added.status_code == 200

    db.expire_all()
    inventory = db.query(Inventory).filter(Inventory.product_id == product["id"]).one()
    inventory.reserved_quantity = inventory.quantity
    db.commit()

    cart = client.get("/api/cart", headers=customer_headers)
    assert cart.status_code == 200
    item = cart.json()["items"][0]
    assert item["available_stock"] == 0
    assert item["is_available"] is False

    update = client.put(
        f"/api/cart/items/{product['id']}",
        headers=customer_headers,
        json={"quantity": 2},
    )
    assert update.status_code == 400
    assert "Insufficient stock" in update.json()["detail"]


def test_checkout_requires_delivery_address(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=5)
    customer_headers, _ = register_user(client, "deliveryaddress")

    added = client.post(
        "/api/cart/items",
        headers=customer_headers,
        json={"product_id": product["id"], "quantity": 1},
    )
    assert added.status_code == 200

    checkout = client.post(
        "/api/cart/checkout",
        headers=customer_headers,
        json={
            "shop_id": shop["store"]["id"],
            "order_type": "delivery",
            "payment_method": "cash_on_delivery",
        },
    )
    assert checkout.status_code == 400
    assert "delivery address" in checkout.json()["detail"].lower()


def test_order_placement_status_restock_and_tracking(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], price=20.0, stock_quantity=8)
    customer_headers, customer, _ = _setup_customer_with_address(client)

    placed = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "store_id": shop["store"]["id"],
            "items": [{"product_id": product["id"], "quantity": 2}],
            "order_type": "pickup",
            "payment_method": "cash_on_delivery",
            "delivery_address": "Pickup from counter",
        },
    )
    assert placed.status_code == 201, placed.text
    order = placed.json()
    assert order["delivery_fee"] == 0.0
    assert order["total_amount"] == 40.0

    db.expire_all()
    assert db.query(Inventory).filter(Inventory.product_id == product["id"]).one().quantity == 6

    track = client.get(f"/api/orders/{order['id']}/track", headers=customer_headers)
    assert track.status_code == 200
    assert track.json()["data"]["order_status"] == "placed"
    assert track.json()["data"]["tracker_status"] == "placed"

    confirmed = client.put(
        f"/api/orders/{order['id']}/status",
        headers=shop["shop_headers"],
        json={"status": "confirmed", "shopkeeper_notes": "Accepted"},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"

    rejected = client.put(
        f"/api/orders/{order['id']}/status",
        headers=shop["shop_headers"],
        json={"status": "cancelled"},
    )
    assert rejected.status_code == 200
    db.expire_all()
    assert db.query(Inventory).filter(Inventory.product_id == product["id"]).one().quantity == 8

    status_notification = (
        db.query(Notification)
        .filter(
            Notification.user_id == customer["id"],
            Notification.related_entity == "order",
            Notification.related_id == order["id"],
        )
        .order_by(Notification.id.desc())
        .first()
    )
    assert status_notification is not None
    assert "cancelled" in status_notification.message


def test_order_authorization_and_paginated_order_lists(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=10)
    customer_headers, _, _ = _setup_customer_with_address(client)
    other_headers, _ = register_user(client, "otherbuyer")

    placed = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "store_id": shop["store"]["id"],
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )
    assert placed.status_code == 201
    order_id = placed.json()["id"]

    forbidden_detail = client.get(f"/api/orders/{order_id}", headers=other_headers)
    assert forbidden_detail.status_code == 403
    forbidden_track = client.get(f"/api/orders/{order_id}/track", headers=other_headers)
    assert forbidden_track.status_code == 403

    my_orders = client.get("/api/orders/my-orders", headers=customer_headers)
    assert my_orders.status_code == 200
    assert my_orders.json()["success"] is True
    assert my_orders.json()["meta"]["total"] >= 1
    assert any(item["id"] == order_id for item in my_orders.json()["data"])

    store_orders = client.get("/api/orders/store-orders", headers=shop["shop_headers"])
    assert store_orders.status_code == 200
    assert store_orders.json()["meta"]["total"] >= 1

    admin_orders = client.get("/api/orders/admin/all", headers=shop["admin_headers"])
    assert admin_orders.status_code == 200
    assert admin_orders.json()["meta"]["total"] >= 1


def test_insufficient_order_stock_is_rejected(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=1)
    customer_headers, _, _ = _setup_customer_with_address(client)

    response = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "store_id": shop["store"]["id"],
            "items": [{"product_id": product["id"], "quantity": 5}],
        },
    )
    assert response.status_code == 400
    assert "Insufficient stock" in response.json()["detail"]

    db.expire_all()
    assert db.query(Inventory).filter(Inventory.product_id == product["id"]).one().quantity == 1


def test_online_payment_methods_are_rejected(client):
    """Stage 2 must not simulate gateway payments or generate payment references."""
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=5)
    customer_headers, _, _ = _setup_customer_with_address(client)

    direct = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "store_id": shop["store"]["id"],
            "items": [{"product_id": product["id"], "quantity": 1}],
            "payment_method": "online_upi",
        },
    )
    assert direct.status_code == 422

    client.post(
        "/api/cart/items",
        headers=customer_headers,
        json={"product_id": product["id"], "quantity": 1},
    )
    checkout = client.post(
        "/api/cart/checkout",
        headers=customer_headers,
        json={
            "shop_id": shop["store"]["id"],
            "payment_method": "card",
        },
    )
    assert checkout.status_code == 422
