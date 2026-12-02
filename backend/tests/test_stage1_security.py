"""Stage 1 security regression tests.

Covers every critical authorization/authentication fix: customer-only cart and
wishlist APIs, inactive-user rejection in optional and WebSocket auth,
WebSocket tokens in handshake headers instead of URLs, complaint order
ownership, public visibility of offers and galleries, strict roles, and
bcrypt's 72-byte limit.
"""

import pytest
from starlette.datastructures import Headers
from starlette.websockets import WebSocketDisconnect

from app.core.security import (
    get_password_hash,
    verify_password,
    websocket_bearer_token,
)
from tests.conftest import (
    create_product,
    create_shop_with_owner,
    make_admin,
    register_user,
    unique_email,
)


def _pending_store(client):
    """Register a shopkeeper and create a store that remains pending review."""
    headers, shopkeeper = register_user(client, "pendingstore", role="shopkeeper")
    category_id = client.get("/api/categories").json()[0]["id"]
    response = client.post(
        "/api/stores",
        headers=headers,
        json={
            "name": f"Pending Shop {category_id}",
            "category_id": category_id,
            "description": "Security test shop",
            "address": "1 Security Street",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pincode": "560001",
            "phone": "+91 90000 11111",
        },
    )
    assert response.status_code == 201, response.text
    store = response.json()
    assert store["verification_status"] == "pending"
    return headers, shopkeeper, store


def _place_pickup_order(client, customer_headers, shop, product):
    response = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "store_id": shop["store"]["id"],
            "items": [{"product_id": product["id"], "quantity": 1}],
            "order_type": "pickup",
            "payment_method": "cash_on_delivery",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _token(headers):
    return headers["Authorization"].split(" ", 1)[1]


# --- Fix 1: cart and wishlist are customer-only ----------------------------
def test_cart_and_wishlist_require_customer_role(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"])
    admin_headers, _ = make_admin(client)

    for headers in (shop["shop_headers"], admin_headers):
        assert client.get("/api/cart", headers=headers).status_code == 403
        assert client.post(
            "/api/cart/items",
            headers=headers,
            json={"product_id": product["id"], "quantity": 1},
        ).status_code == 403
        assert client.put(
            f"/api/cart/items/{product['id']}", headers=headers, json={"quantity": 2}
        ).status_code == 403
        assert client.delete(
            f"/api/cart/items/{product['id']}", headers=headers
        ).status_code == 403
        assert client.delete("/api/cart", headers=headers).status_code == 403
        assert client.post(
            "/api/cart/checkout",
            headers=headers,
            json={"shop_id": shop["store"]["id"], "order_type": "pickup"},
        ).status_code == 403

        assert client.get("/api/wishlist", headers=headers).status_code == 403
        assert client.post(
            "/api/wishlist",
            headers=headers,
            params={"product_id": product["id"], "store_id": shop["store"]["id"]},
        ).status_code == 403
        assert client.delete("/api/wishlist/1", headers=headers).status_code == 403
        assert client.post("/api/wishlist/1/reorder", headers=headers).status_code == 403

    # A real customer still keeps the complete working flow.
    customer_headers, _ = register_user(client, "cartcustomer")
    assert client.get("/api/cart", headers=customer_headers).status_code == 200
    added = client.post(
        "/api/cart/items",
        headers=customer_headers,
        json={"product_id": product["id"], "quantity": 1},
    )
    assert added.status_code == 200
    assert client.get("/api/wishlist", headers=customer_headers).status_code == 200


# --- Fix 2: optional auth rejects inactive accounts -----------------------
def test_optional_auth_does_not_grant_inactive_users_visibility(client):
    shop_headers, shopkeeper, store = _pending_store(client)
    product = create_product(client, shop_headers)

    active = client.get("/api/products", params={"store_id": store["id"]}, headers=shop_headers)
    assert active.status_code == 200
    assert active.json()["meta"]["total"] >= 1

    admin_headers, _ = make_admin(client)
    suspended = client.put(
        f"/api/admin/users/{shopkeeper['id']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert suspended.status_code == 200
    assert suspended.json()["is_active"] is False

    inactive = client.get("/api/products", params={"store_id": store["id"]}, headers=shop_headers)
    assert inactive.status_code == 403
    assert inactive.json()["error"]["code"] == 403


# --- Fixes 3 and 4: WebSocket auth -----------------------------------------
def test_websocket_bearer_token_comes_from_protocol_header():
    headers = Headers({"sec-websocket-protocol": "bearer, header.token.value"})
    assert websocket_bearer_token(headers) == "header.token.value"
    assert websocket_bearer_token(Headers({"sec-websocket-protocol": "access_token, abc"})) == "abc"
    assert websocket_bearer_token(Headers()) is None


def test_websocket_rejects_query_string_tokens(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"])
    customer_headers, _ = register_user(client, "wsquerytoken")
    order = _place_pickup_order(client, customer_headers, shop, product)
    tracker = client.get(f"/api/delivery/order/{order['id']}", headers=customer_headers)
    assert tracker.status_code == 200
    tracker_id = tracker.json()["id"]

    token = _token(customer_headers)
    for query_name in ("token", "access_token"):
        with pytest.raises(WebSocketDisconnect) as exc:
            with client.websocket_connect(
                f"/api/delivery/ws/{tracker_id}?{query_name}={token}"
            ):
                pass
        assert exc.value.code == 4401


def test_websocket_rejects_inactive_user(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"])
    customer_headers, customer = register_user(client, "wsinactive")
    order = _place_pickup_order(client, customer_headers, shop, product)
    tracker = client.get(f"/api/delivery/order/{order['id']}", headers=customer_headers)
    assert tracker.status_code == 200
    tracker_id = tracker.json()["id"]

    admin_headers, _ = make_admin(client)
    suspended = client.put(
        f"/api/admin/users/{customer['id']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert suspended.status_code == 200

    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect(
            f"/api/delivery/ws/{tracker_id}", subprotocols=["bearer", _token(customer_headers)]
        ):
            pass
    assert exc.value.code == 4403


# --- Fix 5: complaint order ownership -------------------------------------
def test_complaint_order_reference_requires_ownership(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"])
    owner_headers, _ = register_user(client, "complainowner")
    intruder_headers, _ = register_user(client, "complainintruder")
    order = _place_pickup_order(client, owner_headers, shop, product)

    foreign = client.post(
        "/api/complaints",
        headers=intruder_headers,
        json={
            "order_id": order["id"],
            "title": "Foreign order complaint",
            "description": "Trying to reference another customer's order",
        },
    )
    assert foreign.status_code == 403

    missing = client.post(
        "/api/complaints",
        headers=owner_headers,
        json={"order_id": 99999999, "title": "Missing", "description": "No such order"},
    )
    assert missing.status_code == 404

    mismatched = client.post(
        "/api/complaints",
        headers=owner_headers,
        json={
            "order_id": order["id"],
            "store_id": 99999999,
            "title": "Mismatch",
            "description": "Store does not match the order",
        },
    )
    assert mismatched.status_code == 400

    valid = client.post(
        "/api/complaints",
        headers=owner_headers,
        json={
            "order_id": order["id"],
            "title": "Damaged item",
            "description": "The item arrived damaged",
        },
    )
    assert valid.status_code == 201
    assert valid.json()["store_id"] == order["store_id"]
    assert valid.json()["customer_id"] == order["customer_id"]

    intruder_list = client.get("/api/complaints/my", headers=intruder_headers)
    assert intruder_list.status_code == 200
    assert all(item["id"] != valid.json()["id"] for item in intruder_list.json())


# --- Fix 6: public offers hide unapproved shops ---------------------------
def test_public_offers_only_come_from_approved_stores(client):
    shop_headers, _shopkeeper, store = _pending_store(client)
    offer = client.post(
        "/api/offers",
        headers=shop_headers,
        json={
            "store_id": store["id"],
            "title": "Secret pending offer",
            "discount_percent": 50,
        },
    )
    assert offer.status_code == 201, offer.text
    offer_id = offer.json()["id"]

    public = client.get("/api/offers", params={"store_id": store["id"]})
    assert public.status_code == 200
    assert all(item["id"] != offer_id for item in public.json())

    owner = client.get("/api/offers", params={"store_id": store["id"]}, headers=shop_headers)
    assert owner.status_code == 200
    assert any(item["id"] == offer_id for item in owner.json())

    admin_headers, _ = make_admin(client)
    admin = client.get(
        "/api/offers", params={"store_id": store["id"]}, headers=admin_headers
    )
    assert admin.status_code == 200
    assert any(item["id"] == offer_id for item in admin.json())


# --- Fix 7: product galleries hide unapproved stores ----------------------
def test_product_gallery_hides_products_from_unapproved_stores(client):
    shop_headers, _shopkeeper, _store = _pending_store(client)
    product = create_product(client, shop_headers)

    public = client.get(f"/api/products/{product['id']}/images")
    assert public.status_code == 404

    owner = client.get(f"/api/products/{product['id']}/images", headers=shop_headers)
    assert owner.status_code == 200
    assert owner.json()

    admin_headers, _ = make_admin(client)
    admin = client.get(
        f"/api/products/{product['id']}/images", headers=admin_headers
    )
    assert admin.status_code == 200


# --- Fix 8: unknown roles are rejected ------------------------------------
def test_registration_rejects_unknown_roles(client):
    base = {
        "email": unique_email("badrole"),
        "full_name": "Bad Role User",
        "password": "ValidPass123",
    }
    unknown = client.post("/api/auth/register", json={**base, "role": "manager"})
    assert unknown.status_code == 422
    assert unknown.json()["error"]["code"] == 422

    blank = client.post("/api/auth/register", json={**base, "role": "   "})
    assert blank.status_code == 422

    admin_attempt = client.post("/api/auth/register", json={**base, "role": "ADMIN"})
    assert admin_attempt.status_code == 403

    valid = client.post("/api/auth/register", json={**base, "role": "customer"})
    assert valid.status_code == 201
    assert valid.json()["user"]["role"] == "customer"


# --- Fix 9: passwords longer than bcrypt's limit --------------------------
def test_passwords_longer_than_72_bytes_are_rejected(client):
    too_long = "a" * 73

    registered = client.post(
        "/api/auth/register",
        json={
            "email": unique_email("longpassword"),
            "full_name": "Long Password User",
            "password": too_long,
        },
    )
    assert registered.status_code == 422

    login = client.post(
        "/api/auth/login",
        json={"email": "anyone@example.test", "password": too_long},
    )
    assert login.status_code == 422

    admin_headers, _ = make_admin(client)
    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={
            "email": unique_email("adminlongpassword"),
            "full_name": "Admin Long Password",
            "password": too_long,
            "role": "customer",
        },
    )
    assert created.status_code == 422

    with pytest.raises(ValueError, match="72 bytes"):
        get_password_hash(too_long)
    assert verify_password(too_long, get_password_hash("ShortPass123")) is False
