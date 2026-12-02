"""Stage 3 shop-owner regression tests.

These exercise the real backend contracts used by the shop dashboard: status
transition guards, shopkeeper notes, predictive BI fields, low-stock errors,
product validation messages, and the no-store onboarding response.
"""

import uuid

from tests.conftest import (
    create_product,
    create_shop_with_owner,
    register_user,
)


def _place_pickup_order(client, shop, product, quantity=1):
    customer_headers, customer = register_user(client, "stage3buyer", role="customer")
    response = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "store_id": shop["store"]["id"],
            "items": [{"product_id": product["id"], "quantity": quantity}],
            "order_type": "pickup",
            "payment_method": "cash_on_delivery",
        },
    )
    assert response.status_code == 201, response.text
    return customer_headers, customer, response.json()


def test_order_status_guards_terminal_note_visibility_and_ownership(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], price=40.0, stock_quantity=12)
    customer_headers, customer, order = _place_pickup_order(client, shop, product)
    order_id = order["id"]

    invalid = client.put(
        f"/api/orders/{order_id}/status",
        headers=shop["shop_headers"],
        json={"status": "delivered"},
    )
    assert invalid.status_code == 400
    assert "cannot change order status" in invalid.json()["detail"].lower()

    for target in ("confirmed", "preparing", "ready", "out_for_delivery", "delivered"):
        advanced = client.put(
            f"/api/orders/{order_id}/status",
            headers=shop["shop_headers"],
            json={"status": target},
        )
        assert advanced.status_code == 200, advanced.text
        assert advanced.json()["status"] == target

    terminal = client.put(
        f"/api/orders/{order_id}/status",
        headers=shop["shop_headers"],
        json={"status": "confirmed"},
    )
    assert terminal.status_code == 400
    assert "cannot be changed" in terminal.json()["detail"].lower()

    noted = client.put(
        f"/api/orders/{order_id}/status",
        headers=shop["shop_headers"],
        json={"status": "delivered", "shopkeeper_notes": "Packed and handed to the customer."},
    )
    assert noted.status_code == 200
    assert noted.json()["shopkeeper_notes"] == "Packed and handed to the customer."

    customer_detail = client.get(f"/api/orders/{order_id}", headers=customer_headers)
    assert customer_detail.status_code == 200
    assert customer_detail.json()["shopkeeper_notes"] == "Packed and handed to the customer."

    other_headers, _ = register_user(client, "stage3otherbuyer", role="customer")
    forbidden_detail = client.get(f"/api/orders/{order_id}", headers=other_headers)
    assert forbidden_detail.status_code == 403

    other_shop_headers, _ = register_user(client, "stage3othershop", role="shopkeeper")
    forbidden_status = client.put(
        f"/api/orders/{order_id}/status",
        headers=other_shop_headers,
        json={"status": "cancelled"},
    )
    assert forbidden_status.status_code in (403, 404)


def test_predictive_bi_exposes_real_slow_movers_and_seven_day_forecast(client):
    shop = create_shop_with_owner(client)
    token = uuid.uuid4().hex[:8]
    sold = create_product(
        client,
        shop["shop_headers"],
        name=f"Stage3 Sold {token}",
        price=30.0,
        stock_quantity=20,
    )
    idle = create_product(
        client,
        shop["shop_headers"],
        name=f"Stage3 Idle {token}",
        price=90.0,
        stock_quantity=7,
    )
    _, _, _ = _place_pickup_order(client, shop, sold, quantity=3)

    response = client.get(
        f"/api/ai/predictive-bi/{shop['store']['id']}",
        headers=shop["shop_headers"],
    )
    assert response.status_code == 200, response.text
    payload = response.json()

    slow_ids = {item["id"] for item in payload["slow_moving_products"]}
    assert idle["id"] in slow_ids
    assert sold["id"] not in slow_ids
    assert all("recommendation" in item for item in payload["slow_moving_products"])

    forecast_ids = {item["product_id"] for item in payload["demand_forecast_7d"]}
    assert {sold["id"], idle["id"]}.issubset(forecast_ids)
    sold_forecast = next(
        item for item in payload["demand_forecast_7d"] if item["product_id"] == sold["id"]
    )
    assert sold_forecast["historical_sold"] == 3
    assert sold_forecast["forecast_demand_7d"] >= 0
    assert "days_until_stockout" in sold_forecast
    assert payload["forecast_note"]

    other_shop_headers, _ = register_user(client, "stage3bioutsider", role="shopkeeper")
    forbidden = client.get(
        f"/api/ai/predictive-bi/{shop['store']['id']}",
        headers=other_shop_headers,
    )
    assert forbidden.status_code == 403


def test_low_stock_and_no_store_contracts_are_explicit(client):
    shop = create_shop_with_owner(client)
    low = create_product(client, shop["shop_headers"], stock_quantity=1, low_stock_threshold=4)

    low_stock = client.get(
        "/api/products/store/low-stock",
        headers=shop["shop_headers"],
    )
    assert low_stock.status_code == 200
    assert any(item["id"] == low["id"] for item in low_stock.json())

    no_store_headers, _ = register_user(client, "stage3nostore", role="shopkeeper")
    my_store = client.get("/api/stores/my-store", headers=no_store_headers)
    assert my_store.status_code == 200
    assert my_store.json() is None

    low_stock_without_store = client.get(
        "/api/products/store/low-stock",
        headers=no_store_headers,
    )
    assert low_stock_without_store.status_code == 404
    assert "store not found" in low_stock_without_store.json()["detail"].lower()


def test_product_validation_errors_and_categories_are_returned_by_api(client):
    shop = create_shop_with_owner(client)
    categories = client.get("/api/categories")
    assert categories.status_code == 200
    assert categories.json(), "Categories should be seeded for product forms"

    payload = {
        "name": "Stage3 Valid Product",
        "price": 25.0,
        "category_name": categories.json()[0]["name"],
        "stock_quantity": 5,
        "unit": "pcs",
    }
    created = client.post("/api/products", headers=shop["shop_headers"], json=payload)
    assert created.status_code == 201, created.text
    assert created.json()["category_name"] == categories.json()[0]["name"]

    invalid = client.post(
        "/api/products",
        headers=shop["shop_headers"],
        json={**payload, "name": "Stage3 Invalid Product", "price": -1},
    )
    assert invalid.status_code == 422
    assert "price" in invalid.json()["detail"][0]["location"]

    bad_image = client.post(
        "/api/products",
        headers=shop["shop_headers"],
        json={**payload, "name": "Stage3 Remote Image", "image_url": "https://example.test/x.jpg"},
    )
    assert bad_image.status_code == 422
    assert "image_url" in bad_image.json()["detail"][0]["location"]
