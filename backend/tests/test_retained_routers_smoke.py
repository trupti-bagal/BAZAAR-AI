"""Smoke coverage for the retained Stage 1 routers.

Every endpoint in categories, complaints, offers, wishlist, delivery, lists,
analytics, suppliers and AI is exercised against the live test database. These
tests complement the deeper Stage 2 integration tests.
"""

import uuid

from app.models.models import Store
from tests.conftest import create_product, create_shop_with_owner, make_admin, register_user


def _set_store_coordinates(db, store_id: int, latitude: float = 12.9716, longitude: float = 77.5946):
    db.expire_all()
    store = db.query(Store).filter(Store.id == store_id).one()
    store.latitude = latitude
    store.longitude = longitude
    db.commit()


def test_categories_admin_crud(client):
    admin_headers, _ = make_admin(client)

    listed = client.get("/api/categories")
    assert listed.status_code == 200
    assert len(listed.json()) >= 8

    suffix = uuid.uuid4().hex[:8]
    created = client.post(
        "/api/categories",
        headers=admin_headers,
        json={"name": f"Smoke Category {suffix}", "slug": f"smoke-{suffix}", "icon": "Store"},
    )
    assert created.status_code == 201
    category_id = created.json()["id"]

    updated = client.put(
        f"/api/categories/{category_id}",
        headers=admin_headers,
        json={"name": f"Renamed Smoke {suffix}", "slug": f"smoke-{suffix}", "icon": "Tag"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == f"Renamed Smoke {suffix}"


def test_complaints_lifecycle(client):
    shop = create_shop_with_owner(client)
    customer_headers, _ = register_user(client, "complainant")

    created = client.post(
        "/api/complaints",
        headers=customer_headers,
        json={
            "title": "Damaged item",
            "description": "The package arrived damaged.",
            "store_id": shop["store"]["id"],
            "severity": "high",
        },
    )
    assert created.status_code == 201
    complaint = created.json()
    complaint_id = complaint["id"]
    assert complaint["status"] == "open"

    assert client.get("/api/complaints/my", headers=customer_headers).status_code == 200
    assert client.get("/api/complaints/store", headers=shop["shop_headers"]).status_code == 200
    assert client.get("/api/complaints/admin/all", headers=shop["admin_headers"]).status_code == 200

    escalated = client.post(
        f"/api/complaints/{complaint_id}/escalate", headers=shop["admin_headers"]
    )
    assert escalated.status_code == 200
    assert escalated.json()["escalated_to_admin"] is True

    reviewed = client.put(
        f"/api/complaints/{complaint_id}/status",
        headers=shop["shop_headers"],
        json={"status": "under_review"},
    )
    assert reviewed.status_code == 200

    resolved = client.put(
        f"/api/complaints/{complaint_id}/status",
        headers=shop["shop_headers"],
        json={"status": "resolved", "resolution_notes": "Replacement dispatched."},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"


def test_offers_crud(client):
    shop = create_shop_with_owner(client)

    created = client.post(
        "/api/offers",
        headers=shop["shop_headers"],
        json={"store_id": shop["store"]["id"], "title": "10% off", "discount_percent": 10.0},
    )
    assert created.status_code == 201
    offer_id = created.json()["id"]

    listed = client.get("/api/offers", params={"store_id": shop["store"]["id"]})
    assert listed.status_code == 200
    assert any(item["id"] == offer_id for item in listed.json())

    updated = client.put(
        f"/api/offers/{offer_id}",
        headers=shop["shop_headers"],
        json={"store_id": shop["store"]["id"], "title": "15% off", "discount_percent": 15.0},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "15% off"

    deleted = client.delete(f"/api/offers/{offer_id}", headers=shop["shop_headers"])
    assert deleted.status_code == 200
    assert deleted.json()["id"] == offer_id


def test_wishlist_add_list_reorder_and_remove(client):
    shop = create_shop_with_owner(client)
    reorder_product = create_product(client, shop["shop_headers"], stock_quantity=8)
    removable_product = create_product(client, shop["shop_headers"], stock_quantity=8)
    customer_headers, _ = register_user(client, "wishlistuser")

    for product in (reorder_product, removable_product):
        added = client.post(
            "/api/wishlist",
            headers=customer_headers,
            params={"product_id": product["id"], "store_id": shop["store"]["id"]},
        )
        assert added.status_code == 201

    listed = client.get("/api/wishlist", headers=customer_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 2
    removable_entry = next(
        item for item in listed.json() if item["product"]["id"] == removable_product["id"]
    )
    reorder_entry = next(
        item for item in listed.json() if item["product"]["id"] == reorder_product["id"]
    )

    removed = client.delete(
        f"/api/wishlist/{removable_entry['id']}", headers=customer_headers
    )
    assert removed.status_code == 200

    reordered = client.post(
        f"/api/wishlist/{reorder_entry['id']}/reorder", headers=customer_headers
    )
    assert reordered.status_code == 200
    cart = reordered.json()
    assert any(item["product_id"] == reorder_product["id"] for item in cart["items"])
    assert cart["item_count"] == 1

    remaining = client.get("/api/wishlist", headers=customer_headers)
    assert remaining.status_code == 200
    assert [item["id"] for item in remaining.json()] == [reorder_entry["id"]]


def test_delivery_rest_endpoints_and_websocket(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=6)
    customer_headers, _ = register_user(client, "deliverycustomer")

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

    tracker = client.get(f"/api/delivery/order/{order_id}", headers=customer_headers)
    assert tracker.status_code == 200
    tracker_id = tracker.json()["id"]

    assert client.get(
        f"/api/delivery/order/{order_id}/events", headers=customer_headers
    ).status_code == 200
    assert client.get(
        f"/api/delivery/store/{shop['store']['id']}", headers=shop["shop_headers"]
    ).status_code == 200

    created = client.post(
        f"/api/delivery/order/{order_id}/create", headers=shop["shop_headers"]
    )
    assert created.status_code == 200
    assert created.json()["id"] == tracker_id

    updated = client.post(
        f"/api/delivery/{tracker_id}/update",
        headers=shop["shop_headers"],
        json={"status": "on_the_way", "partner_latitude": 12.98, "partner_longitude": 77.60},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "on_the_way"

    located = client.post(
        f"/api/delivery/{tracker_id}/set-customer-location",
        headers=shop["shop_headers"],
        params={"latitude": 12.97, "longitude": 77.59},
    )
    assert located.status_code == 200

    token = customer_headers["Authorization"].split(" ", 1)[1]
    with client.websocket_connect(
        f"/api/delivery/ws/{tracker_id}", subprotocols=["bearer", token]
    ) as websocket:
        message = websocket.receive_json()
        assert message["type"] == "tracker_update"
        assert message["tracker"]["id"] == tracker_id


def test_shopping_lists_all_endpoints(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=10)
    customer_headers, _ = register_user(client, "listsuser")
    _set_store_coordinates(db, shop["store"]["id"])

    assert client.get("/api/lists", headers=customer_headers).status_code == 200
    templates = client.get("/api/lists/templates")
    assert templates.status_code == 200
    assert templates.json()

    from_template = client.post(
        "/api/lists/from-template",
        headers=customer_headers,
        params={"template_key": "weekly_essentials", "name": "Weekly smoke list"},
    )
    assert from_template.status_code == 201

    created = client.post(
        "/api/lists", headers=customer_headers, json={"name": "Smoke list"}
    )
    assert created.status_code == 201
    list_id = created.json()["id"]

    detail = client.get(f"/api/lists/{list_id}", headers=customer_headers)
    assert detail.status_code == 200

    renamed = client.put(
        f"/api/lists/{list_id}", headers=customer_headers, json={"name": "Renamed smoke list"}
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Renamed smoke list"

    added_item = client.post(
        f"/api/lists/{list_id}/items",
        headers=customer_headers,
        json={"product_id": product["id"], "name": product["name"], "quantity": 1},
    )
    assert added_item.status_code == 201
    item_id = added_item.json()["id"]

    toggled = client.post(
        f"/api/lists/{list_id}/items/{item_id}/toggle", headers=customer_headers
    )
    assert toggled.status_code == 200
    assert toggled.json()["checked"] is True

    updated_item = client.put(
        f"/api/lists/{list_id}/items/{item_id}",
        headers=customer_headers,
        json={"quantity": 2, "notes": "Smoke note"},
    )
    assert updated_item.status_code == 200

    assert client.get(f"/api/lists/{list_id}/estimate", headers=customer_headers).status_code == 200
    assert client.get(f"/api/lists/{list_id}/compare", headers=customer_headers).status_code == 200
    stores = client.get(
        f"/api/lists/{list_id}/stores",
        headers=customer_headers,
        params={"latitude": 12.9716, "longitude": 77.5946, "radius_km": 50},
    )
    assert stores.status_code == 200
    assert stores.json()["total"] >= 1

    ordered = client.post(
        f"/api/lists/{list_id}/add-to-cart",
        headers=customer_headers,
        params={"store_id": shop["store"]["id"]},
    )
    assert ordered.status_code == 200
    assert ordered.json()["order_id"]

    completions = client.get(
        f"/api/ai/list-completions/{list_id}", headers=customer_headers
    )
    assert completions.status_code == 200

    duplicated = client.post(
        f"/api/lists/{list_id}/duplicate", headers=customer_headers
    )
    assert duplicated.status_code == 201

    generated = client.post(
        "/api/lists/ai/generate",
        headers=customer_headers,
        params={"budget": 1000},
        json={"query": "milk, bread"},
    )
    assert generated.status_code == 200

    from_image = client.post(
        "/api/lists/ai/from-image",
        headers=customer_headers,
        json={"image_base64": "data:image/png;base64,iVBORw0KGgo=", "name": "Photo list"},
    )
    assert from_image.status_code == 200

    suggestions = client.get("/api/lists/ai/suggestions", params={"query": "milk"})
    assert suggestions.status_code == 200

    deleted_item = client.delete(
        f"/api/lists/{list_id}/items/{item_id}", headers=customer_headers
    )
    assert deleted_item.status_code == 204

    deleted_list = client.delete(f"/api/lists/{list_id}", headers=customer_headers)
    assert deleted_list.status_code == 204
    assert deleted_list.content == b""


def test_suppliers_and_analytics(client):
    shop = create_shop_with_owner(client)

    empty = client.get("/api/suppliers", headers=shop["shop_headers"])
    assert empty.status_code == 200
    assert empty.json() == []

    created = client.post(
        "/api/suppliers", headers=shop["shop_headers"], json={"name": "Smoke Supplier"}
    )
    assert created.status_code == 201
    supplier_id = created.json()["id"]

    listed = client.get("/api/suppliers", headers=shop["shop_headers"])
    assert listed.status_code == 200
    assert any(item["id"] == supplier_id for item in listed.json())

    deleted = client.delete(
        f"/api/suppliers/{supplier_id}", headers=shop["shop_headers"]
    )
    assert deleted.status_code == 200

    shopkeeper_analytics = client.get(
        "/api/analytics/shopkeeper", headers=shop["shop_headers"]
    )
    assert shopkeeper_analytics.status_code == 200
    assert shopkeeper_analytics.json()["has_store"] is True

    customer_analytics = client.get(
        "/api/analytics/shopkeeper/customers", headers=shop["shop_headers"]
    )
    assert customer_analytics.status_code == 200

    admin_analytics = client.get(
        "/api/analytics/admin", headers=shop["admin_headers"]
    )
    assert admin_analytics.status_code == 200
    assert "total_customers" in admin_analytics.json()
    assert "total_shopkeepers" in admin_analytics.json()


def test_ai_engine_all_endpoints(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=10)
    customer_headers, _ = register_user(client, "aiconsumer")
    _set_store_coordinates(db, shop["store"]["id"])

    languages = client.get("/api/ai/languages")
    assert languages.status_code == 200
    assert len(languages.json()) >= 1

    complaint_analysis = client.post(
        "/api/ai/analyze-complaint",
        json={"title": "Broken item", "description": "The item arrived broken."},
    )
    assert complaint_analysis.status_code == 200

    basket = client.get(
        "/api/ai/budget-basket",
        params={"store_id": shop["store"]["id"], "target_budget": 1000},
    )
    assert basket.status_code == 200

    nearby = client.get(
        "/api/ai/nearby-stores",
        params={"latitude": 12.9716, "longitude": 77.5946, "radius_km": 50},
    )
    assert nearby.status_code == 200
    assert nearby.json()["total"] >= 1

    comparison = client.get(
        "/api/ai/price-comparison", params={"product_name": product["name"]}
    )
    assert comparison.status_code == 200

    generated = client.post(
        "/api/ai/generate-shopping-list", json={"query": "milk, bread"}
    )
    assert generated.status_code == 200

    reviews = client.get(f"/api/ai/reviews/{shop['store']['id']}")
    assert reviews.status_code == 200

    chat = client.post(
        "/api/ai/chat", headers=customer_headers, json={"message": "milk"}
    )
    assert chat.status_code == 200

    recommendations = client.get(
        "/api/ai/recommendations", headers=customer_headers
    )
    assert recommendations.status_code == 200

    predictive = client.get(
        f"/api/ai/predictive-bi/{shop['store']['id']}", headers=shop["shop_headers"]
    )
    assert predictive.status_code == 200

    alerts = client.get(
        f"/api/ai/stock-alerts/{shop['store']['id']}", headers=shop["shop_headers"]
    )
    assert alerts.status_code == 200
