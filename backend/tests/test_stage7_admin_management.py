"""Stage 7 admin management regression tests."""

from fastapi.testclient import TestClient

from app.models.models import User
from tests.conftest import create_product, create_shop_with_owner, make_admin, register_user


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


def _create_pending_shop(client: TestClient, label: str) -> dict:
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


def test_admin_shop_management_flow(client):
    admin_headers, _ = make_admin(client)
    shop_a = create_shop_with_owner(client)
    shop_b = create_shop_with_owner(client)

    listing = client.get("/api/stores/admin/all", headers=admin_headers, params={"page_size": 100})
    assert listing.status_code == 200, listing.text
    assert {shop["id"] for shop in listing.json()["data"]} >= {shop_a["store"]["id"], shop_b["store"]["id"]}

    searched = client.get(
        "/api/stores/admin/all",
        headers=admin_headers,
        params={"search": shop_a["store"]["name"], "page_size": 100},
    )
    assert searched.status_code == 200, searched.text
    assert [shop["id"] for shop in searched.json()["data"]] == [shop_a["store"]["id"]]

    pending = _create_pending_shop(client, "stage7pending")
    pending_list = client.get(
        "/api/stores/admin/all",
        headers=admin_headers,
        params={"status_filter": "pending", "page_size": 100},
    )
    assert pending_list.status_code == 200, pending_list.text
    assert pending["store"]["id"] in [shop["id"] for shop in pending_list.json()["data"]]

    approved_list = client.get(
        "/api/stores/admin/all",
        headers=admin_headers,
        params={"status_filter": "approved", "page_size": 100},
    )
    assert approved_list.status_code == 200, approved_list.text
    assert all(shop["verification_status"] == "approved" for shop in approved_list.json()["data"])

    suspended = client.post(f"/api/stores/admin/{shop_a['store']['id']}/suspend", headers=admin_headers)
    assert suspended.status_code == 200, suspended.text
    assert suspended.json()["verification_status"] == "suspended"
    assert suspended.json()["is_verified"] is False
    assert suspended.json()["owner_full_name"] == shop_a["shopkeeper"]["full_name"]

    reactivated = client.post(f"/api/stores/admin/{shop_a['store']['id']}/reactivate", headers=admin_headers)
    assert reactivated.status_code == 200, reactivated.text
    assert reactivated.json()["verification_status"] == "approved"

    edited = client.put(
        f"/api/stores/admin/{shop_b['store']['id']}",
        headers=admin_headers,
        json={"address": "99 Admin Street", "city": "Mumbai"},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["address"] == "99 Admin Street"


def test_admin_product_moderation_flow(client):
    shop = create_shop_with_owner(client)
    admin_headers = shop["admin_headers"]
    in_stock = create_product(client, shop["shop_headers"], name="Mod In Stock", stock_quantity=20, low_stock_threshold=3)
    low_stock = create_product(client, shop["shop_headers"], name="Mod Low Stock", stock_quantity=2, low_stock_threshold=3)
    out_of_stock = create_product(client, shop["shop_headers"], name="Mod Out Of Stock", stock_quantity=0, low_stock_threshold=3)

    listing = client.get("/api/products", headers=admin_headers, params={"search": "Mod In Stock", "page_size": 50})
    assert listing.status_code == 200, listing.text
    assert in_stock["id"] in [product["id"] for product in listing.json()["data"]]

    by_stock = client.get("/api/products", headers=admin_headers, params={"stock_status": "in_stock", "page_size": 50})
    assert by_stock.status_code == 200, by_stock.text
    stock_ids = [product["id"] for product in by_stock.json()["data"]]
    assert in_stock["id"] in stock_ids
    assert low_stock["id"] not in stock_ids
    assert out_of_stock["id"] not in stock_ids

    by_low = client.get("/api/products", headers=admin_headers, params={"stock_status": "low_stock", "page_size": 50})
    assert by_low.status_code == 200, by_low.text
    assert low_stock["id"] in [product["id"] for product in by_low.json()["data"]]

    by_out = client.get("/api/products", headers=admin_headers, params={"stock_status": "out_of_stock", "page_size": 50})
    assert by_out.status_code == 200, by_out.text
    assert out_of_stock["id"] in [product["id"] for product in by_out.json()["data"]]

    invalid_status = client.get("/api/products", headers=admin_headers, params={"stock_status": "bogus", "page_size": 50})
    assert invalid_status.status_code == 422

    renamed = client.put(
        f"/api/products/admin/{in_stock['id']}",
        headers=admin_headers,
        json={"name": "Mod In Stock Renamed"},
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name"] == "Mod In Stock Renamed"

    deactivated = client.put(
        f"/api/products/admin/{in_stock['id']}/availability",
        headers=admin_headers,
        json={"is_available": False},
    )
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["is_available"] is False

    removed = client.delete(f"/api/products/admin/{low_stock['id']}", headers=admin_headers)
    assert removed.status_code == 200, removed.text
    assert client.get(f"/api/products/{low_stock['id']}").status_code == 404

    low_stock_list = client.get("/api/products/admin/low-stock", headers=admin_headers)
    assert low_stock_list.status_code == 200, low_stock_list.text
    listed_ids = [product["id"] for product in low_stock_list.json()]
    assert out_of_stock["id"] in listed_ids


def test_admin_user_last_admin_protection_and_details(client, db):
    admin_headers, admin = make_admin(client)

    # Normalize the admin roster deterministically so the fixture admin is the
    # last active administrator before exercising the protection rules.
    other_admins = db.query(User).filter(User.role == "admin", User.id != admin["id"]).all()
    for other in other_admins:
        other.is_active = False
    db.commit()
    db.expire_all()

    demote_self = client.put(f"/api/admin/users/{admin['id']}", headers=admin_headers, json={"role": "customer"})
    assert demote_self.status_code == 400, demote_self.text

    deactivate_self = client.put(f"/api/admin/users/{admin['id']}", headers=admin_headers, json={"is_active": False})
    assert deactivate_self.status_code == 400, deactivate_self.text

    created_admin = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={
            "email": f"stage7admin.{admin['id']}@example.test",
            "full_name": "Stage Seven Admin",
            "password": "Stage7Pass123",
            "role": "admin",
        },
    )
    assert created_admin.status_code == 201, created_admin.text

    second_admin_id = created_admin.json()["id"]
    deactivate_second = client.put(
        f"/api/admin/users/{second_admin_id}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert deactivate_second.status_code == 200, deactivate_second.text

    customer_headers, customer = register_user(client, "adminmodcustomer2")
    shops_response = client.get(f"/api/admin/users/{customer['id']}/shops", headers=admin_headers)
    assert shops_response.status_code == 200, shops_response.text
    assert shops_response.json() == []

    shop = create_shop_with_owner(client)
    owner_shops = client.get(f"/api/admin/users/{shop['shopkeeper']['id']}/shops", headers=admin_headers)
    assert owner_shops.status_code == 200, owner_shops.text
    assert any(store["id"] == shop["store"]["id"] for store in owner_shops.json())

    customer_orders = client.get(
        f"/api/admin/users/{customer['id']}/orders",
        headers=admin_headers,
        params={"page_size": 10},
    )
    assert customer_orders.status_code == 200, customer_orders.text


def test_admin_order_search_filter_and_detail(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=5)
    customer_headers, _ = register_user(client, "adminorderbuyer2")
    order = _place_pickup_order(client, customer_headers, shop, product)

    found = client.get(
        "/api/orders/admin/all",
        headers=shop["admin_headers"],
        params={"search": order["order_number"], "page_size": 10},
    )
    assert found.status_code == 200, found.text
    assert order["id"] in [item["id"] for item in found.json()["data"]]

    by_shop = client.get(
        "/api/orders/admin/all",
        headers=shop["admin_headers"],
        params={"store_id": shop["store"]["id"], "page_size": 10},
    )
    assert by_shop.status_code == 200, by_shop.text
    assert [item["id"] for item in by_shop.json()["data"]] == [order["id"]]

    detail = client.get(f"/api/orders/{order['id']}", headers=shop["admin_headers"])
    assert detail.status_code == 200, detail.text
    assert isinstance(detail.json()["customer_email"], (str, type(None)))


def test_admin_order_status_intervention_respects_transitions(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=4)
    customer_headers, _ = register_user(client, "admininterventbuyer")
    order = _place_pickup_order(client, customer_headers, shop, product)

    invalid = client.put(
        f"/api/orders/{order['id']}/status",
        headers=shop["admin_headers"],
        json={"status": "delivered"},
    )
    assert invalid.status_code == 400

    confirmed = client.put(
        f"/api/orders/{order['id']}/status",
        headers=shop["admin_headers"],
        json={"status": "confirmed"},
    )
    assert confirmed.status_code == 200, confirmed.text
    cancelled = client.put(
        f"/api/orders/{order['id']}/status",
        headers=shop["admin_headers"],
        json={"status": "cancelled"},
    )
    assert cancelled.status_code == 200, cancelled.text


def test_admin_analytics_includes_management_metrics(client):
    admin_headers, _ = make_admin(client)
    response = client.get("/api/analytics/admin", headers=admin_headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    for key in (
        "total_products",
        "active_products",
        "inactive_products",
        "low_stock_products",
        "orders_by_status",
        "cod_order_value",
        "most_popular_categories",
        "top_performing_shops",
        "recent_registrations",
        "suspended_stores",
    ):
        assert key in payload, f"Missing analytics key: {key}"


def test_admin_shop_product_approval_workflow(client):
    admin_headers, _ = make_admin(client)

    # A pending shop starts with pending product submissions that stay hidden.
    pending_shop = _create_pending_shop(client, "stage7approvable")
    product_a = create_product(client, pending_shop["headers"], name="Stage7 Approvable Product", stock_quantity=6)
    product_b = create_product(client, pending_shop["headers"], name="Stage7 Second Approvable Product", stock_quantity=6)

    assert client.get(f"/api/products/{product_a['id']}").status_code == 404
    assert client.get(f"/api/products/{product_b['id']}").status_code == 404

    # Approving the shop auto-approves its pending submissions.
    approved_shop = client.post(
        f"/api/stores/admin/{pending_shop['store']['id']}/verify",
        headers=admin_headers,
        json={"status": "approved"},
    )
    assert approved_shop.status_code == 200, approved_shop.text
    assert approved_shop.json()["verification_status"] == "approved"
    assert client.get(f"/api/products/{product_a['id']}").status_code == 200
    assert client.get(f"/api/products/{product_b['id']}").status_code == 200

    # Approving an individual product of an approved shop publishes it immediately.
    single_product = create_product(client, pending_shop["headers"], name="Stage7 Single Approvable Product", stock_quantity=4)
    single_approved = client.put(
        f"/api/products/admin/{single_product['id']}/approval",
        headers=admin_headers,
        json={"status": "approved"},
    )
    assert single_approved.status_code == 200, single_approved.text
    assert single_approved.json()["approval_status"] == "approved"

    # Rejecting a product keeps it hidden even after the shop is approved.
    rejected_shop = _create_pending_shop(client, "stage7rejectedprod")
    rejected_product = create_product(client, rejected_shop["headers"], name="Stage7 Rejected Product", stock_quantity=6)
    rejected_decision = client.put(
        f"/api/products/admin/{rejected_product['id']}/approval",
        headers=admin_headers,
        json={"status": "rejected", "rejection_reason": "Incomplete packaging details."},
    )
    assert rejected_decision.status_code == 200, rejected_decision.text
    assert rejected_decision.json()["approval_status"] == "rejected"
    assert rejected_decision.json()["approval_rejected_reason"] == "Incomplete packaging details."

    rejected_approved_shop = client.post(
        f"/api/stores/admin/{rejected_shop['store']['id']}/verify",
        headers=admin_headers,
        json={"status": "approved"},
    )
    assert rejected_approved_shop.status_code == 200, rejected_approved_shop.text
    # Shop approval must not automatically approve an already rejected product.
    assert client.get(f"/api/products/{rejected_product['id']}").status_code == 404
    assert client.get(f"/api/products/{rejected_product['id']}", headers=admin_headers).status_code == 200

    # Rejecting the shop hides its products again.
    rejected_shop_decision = client.post(
        f"/api/stores/admin/{pending_shop['store']['id']}/verify",
        headers=admin_headers,
        json={"status": "rejected", "rejection_reason": "Incomplete documents."},
    )
    assert rejected_shop_decision.status_code == 200, rejected_shop_decision.text
    assert rejected_shop_decision.json()["verification_status"] == "rejected"
    assert client.get(f"/api/products/{product_a['id']}").status_code == 404


def test_admin_management_endpoints_reject_non_admins(client):
    shop = create_shop_with_owner(client)
    customer_headers, _ = register_user(client, "adminmodcustomer3")

    low_stock = client.get("/api/products/admin/low-stock", headers=customer_headers)
    assert low_stock.status_code == 403

    suspend = client.post(f"/api/stores/admin/{shop['store']['id']}/suspend", headers=customer_headers)
    assert suspend.status_code == 403

    user_shops = client.get(f"/api/admin/users/{shop['shopkeeper']['id']}/shops", headers=customer_headers)
    assert user_shops.status_code == 403
