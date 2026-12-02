"""Stage 2 customer-experience regression tests.

These tests exercise the real API contracts that the customer pages consume:
combined catalogue filtering, product galleries, wishlist reorder semantics,
profile updates, review submission, honest AI status, comparison best_option,
empty baskets, and stock-checked cart additions.
"""

import uuid

from tests.conftest import create_product, create_shop_with_owner, register_user


def test_products_combine_category_search_price_availability_and_sorting(client):
    shop = create_shop_with_owner(client)
    token = uuid.uuid4().hex[:8]
    category = f"StageTwo Filtered {token}"

    cheaper = create_product(
        client,
        shop["shop_headers"],
        name=f"StageTwo Search {token} Cheap",
        category_name=category,
        price=20.0,
        stock_quantity=5,
    )
    pricier = create_product(
        client,
        shop["shop_headers"],
        name=f"StageTwo Search {token} Premium",
        category_name=category,
        price=80.0,
        stock_quantity=5,
    )
    out_of_stock = create_product(
        client,
        shop["shop_headers"],
        name=f"StageTwo Search {token} Empty",
        category_name=category,
        price=50.0,
        stock_quantity=0,
    )
    other_category = create_product(
        client,
        shop["shop_headers"],
        name=f"StageTwo Search {token} Other",
        category_name=f"Unrelated {token}",
        price=30.0,
        stock_quantity=5,
    )

    response = client.get(
        "/api/products",
        params={
            "search": f"StageTwo Search {token}",
            "category_name": category,
            "available_only": True,
            "min_price": 10,
            "max_price": 100,
            "sort_by": "price",
            "sort_order": "desc",
            "page": 1,
            "page_size": 10,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["meta"]["total"] == 2
    assert [item["id"] for item in payload["data"]] == [pricier["id"], cheaper["id"]]
    assert all(item["category_name"] == category for item in payload["data"])
    excluded = {out_of_stock["id"], other_category["id"]}
    assert excluded.isdisjoint({item["id"] for item in payload["data"]})


def test_product_gallery_returns_saved_images_in_sort_order(client):
    shop = create_shop_with_owner(client)
    product = create_product(
        client,
        shop["shop_headers"],
        image_url="/images/products/stage-two-primary.jpg",
    )

    later = client.post(
        f"/api/products/{product['id']}/images",
        headers=shop["shop_headers"],
        json={
            "image_url": "/images/products/stage-two-later.jpg",
            "alt_text": "Later image",
            "sort_order": 2,
        },
    )
    earlier = client.post(
        f"/api/products/{product['id']}/images",
        headers=shop["shop_headers"],
        json={
            "image_url": "/images/products/stage-two-earlier.jpg",
            "alt_text": "Earlier image",
            "sort_order": 1,
        },
    )
    assert later.status_code == 201
    assert earlier.status_code == 201

    gallery = client.get(f"/api/products/{product['id']}/images")
    assert gallery.status_code == 200
    assert [image["image_url"] for image in gallery.json()] == [
        "/images/products/stage-two-primary.jpg",
        "/images/products/stage-two-earlier.jpg",
        "/images/products/stage-two-later.jpg",
    ]


def test_wishlist_reorder_adds_to_cart_and_keeps_saved_entry(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], price=35.0, stock_quantity=4)
    headers, _ = register_user(client, "stage2-reorder", role="customer")

    saved = client.post(
        "/api/wishlist",
        headers=headers,
        params={"product_id": product["id"], "store_id": product["store_id"]},
    )
    assert saved.status_code == 201
    entry_id = saved.json()["id"]

    reordered = client.post(f"/api/wishlist/{entry_id}/reorder", headers=headers)
    assert reordered.status_code == 200
    cart = reordered.json()
    item = next(item for item in cart["items"] if item["product_id"] == product["id"])
    assert item["quantity"] == 1
    assert item["unit_price"] == 35.0

    wishlist = client.get("/api/wishlist", headers=headers)
    assert [entry["id"] for entry in wishlist.json()] == [entry_id]

    persisted_cart = client.get("/api/cart", headers=headers)
    assert persisted_cart.json()["item_count"] == 1


def test_profile_update_returns_refreshed_user_for_header(client):
    headers, user = register_user(client, "stage2-profile", role="customer")

    updated = client.put(
        "/api/customers/me",
        headers=headers,
        json={"full_name": "Stage Two Updated Name", "phone": "9876543210"},
    )
    assert updated.status_code == 200
    payload = updated.json()
    assert payload["id"] == user["id"]
    assert payload["full_name"] == "Stage Two Updated Name"
    assert payload["phone"] == "9876543210"

    profile = client.get("/api/auth/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["full_name"] == "Stage Two Updated Name"


def test_review_submission_uses_expected_payload_and_backend_owns_approval(client):
    shop = create_shop_with_owner(client)
    headers, user = register_user(client, "stage2-review", role="customer")
    store_id = shop["store"]["id"]

    created = client.post(
        "/api/reviews",
        headers=headers,
        json={
            "target_type": "store",
            "target_id": store_id,
            "rating": 4,
            "comment": "A helpful neighbourhood shop.",
            # Client-supplied moderation and ownership fields must be ignored.
            "is_approved": False,
            "customer_id": 999999,
            "review_type": "product",
        },
    )
    assert created.status_code == 201
    review = created.json()
    assert review["review_type"] == "store"
    assert review["store_id"] == store_id
    assert review["product_id"] is None
    assert review["customer_id"] == user["id"]
    assert review["rating"] == 4
    assert review["comment"] == "A helpful neighbourhood shop."
    assert review["is_approved"] is True

    listed = client.get(
        "/api/reviews",
        params={"target_type": "store", "target_id": store_id},
    )
    assert any(item["id"] == review["id"] for item in listed.json()["data"])


def test_ai_status_reports_honest_fallback_mode(client):
    response = client.get("/api/ai/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["configured"] is False
    assert payload["mode"] == "catalogue_fallback"
    assert "no usable llm api" in payload["notice"].lower()
    assert "catalogue-grounded" in payload["notice"].lower()
    assert "LLM configured" not in payload["notice"]


def test_price_comparison_returns_best_option_from_live_catalogue(client):
    expensive_shop = create_shop_with_owner(client)
    cheap_shop = create_shop_with_owner(client)
    token = uuid.uuid4().hex[:8]
    product_name = f"StageTwo Compare {token}"

    expensive = create_product(
        client,
        expensive_shop["shop_headers"],
        name=f"{product_name} Premium",
        price=75.0,
        stock_quantity=3,
    )
    cheap = create_product(
        client,
        cheap_shop["shop_headers"],
        name=product_name,
        price=40.0,
        stock_quantity=6,
    )

    response = client.get(
        "/api/ai/price-comparison",
        params={"product_name": product_name, "quantity": 1},
    )
    assert response.status_code == 200
    payload = response.json()
    assert {item["product_id"] for item in payload["stores"]} >= {
        cheap["id"],
        expensive["id"],
    }
    assert payload["stores"][0]["total"] == 40.0
    assert payload["best_option"] == {
        "product_id": cheap["id"],
        "product_name": cheap["name"],
        "store_id": cheap_shop["store"]["id"],
        "store_name": cheap_shop["store"]["name"],
        "total": 40.0,
        "price": 40.0,
        "is_available": True,
    }


def test_budget_basket_can_be_empty_when_no_real_product_fits(client):
    shop = create_shop_with_owner(client)
    create_product(
        client,
        shop["shop_headers"],
        name="StageTwo basket-only expensive item",
        price=100.0,
        stock_quantity=2,
    )

    response = client.get(
        "/api/ai/budget-basket",
        params={"store_id": shop["store"]["id"], "target_budget": 10},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["basket_items"] == []
    assert payload["total_spent"] == 0
    assert payload["remaining_balance"] == 10


def test_cart_add_rejects_stock_above_live_inventory(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], stock_quantity=1)
    headers, _ = register_user(client, "stage2-stock", role="customer")

    rejected = client.post(
        "/api/cart/items",
        headers=headers,
        json={"product_id": product["id"], "quantity": 2},
    )
    assert rejected.status_code == 400
    assert "Insufficient stock" in rejected.json()["detail"]

    cart = client.get("/api/cart", headers=headers)
    assert cart.json()["item_count"] == 0

    accepted = client.post(
        "/api/cart/items",
        headers=headers,
        json={"product_id": product["id"], "quantity": 1},
    )
    assert accepted.status_code == 200
    assert accepted.json()["item_count"] == 1
