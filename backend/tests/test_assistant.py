"""Stage 4 assistant contract tests.

The tests force LLM mode where needed so both the real LLM success path and
the honest fallback path are covered without calling an external provider.
"""

from tests.conftest import create_product, create_shop_with_owner, register_user

from app.services.ai_service import ai_service


def test_assistant_status_reports_catalogue_mode_without_llm_key(client):
    response = client.get("/api/ai/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["configured"] is False
    assert payload["mode"] == "catalogue_fallback"
    assert "deterministic" in payload["notice"].lower()


def test_assistant_status_reports_configured_but_degraded_llm(client, monkeypatch):
    monkeypatch.setattr(ai_service, "api_key", "test-key")
    monkeypatch.setattr(ai_service, "provider", "gemini")
    monkeypatch.setattr(ai_service, "client", object())
    monkeypatch.setattr(ai_service, "last_error", "quota exceeded")

    response = client.get("/api/ai/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["configured"] is True
    assert payload["degraded"] is True
    assert "falling back" in payload["notice"].lower()


def test_assistant_chat_grounds_results_in_live_catalogue(client):
    shop = create_shop_with_owner(client)
    product = create_product(
        client,
        shop["shop_headers"],
        name="Verification Champa Rice 1kg",
        price=120.0,
        stock_quantity=9,
        brand="Verification Fields",
    )

    response = client.post(
        "/api/ai/chat",
        json={"message": "I need Verification Champa Rice 1kg", "language": "en"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["ai_status"] == "catalogue_assistant"
    assert payload["source"] == "heuristic"
    assert payload["items"]
    assert any(item["product_id"] == product["id"] for item in payload["items"])
    item = next(item for item in payload["items"] if item["product_id"] == product["id"])
    assert item["brand"] == "Verification Fields"
    assert item["store_name"] == shop["store"]["name"]


def test_assistant_llm_success_verifies_ids_against_live_products(client, monkeypatch):
    shop = create_shop_with_owner(client)
    product = create_product(
        client,
        shop["shop_headers"],
        name="Verification Atlas Notebook",
        price=80.0,
        stock_quantity=12,
    )

    monkeypatch.setattr(ai_service, "_llm_available", lambda: True)
    monkeypatch.setattr(
        ai_service,
        "_call_llm_json",
        lambda *args, **kwargs: {
            "response_text": "I found your notebook.",
            "matched_product_ids": [
                {"product_id": product["id"], "quantity": 2},
                {"product_id": 999999, "quantity": 1},
            ],
            "budget_advice": "Good value.",
            "suggested_replies": ["Compare prices"],
        },
    )

    response = client.post(
        "/api/ai/chat",
        json={"message": "one notebook", "budget_limit": 200, "language": "en"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["source"] == "ai"
    assert payload["ai_status"] == "ai"
    assert [item["product_id"] for item in payload["items"]] == [product["id"]]
    assert payload["items"][0]["quantity"] == 2
    assert payload["total_subtotal"] == 160.0
    assert payload["is_within_budget"] is True
    assert "verified against the live catalogue" in payload["response_text"].lower()


def test_assistant_llm_failure_is_never_presented_as_ai_output(client, monkeypatch):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], name="Verification Failure Fallback Item")

    def fail(*args, **kwargs):
        ai_service.last_error = "simulated provider outage"
        return None

    monkeypatch.setattr(ai_service, "_llm_available", lambda: True)
    monkeypatch.setattr(ai_service, "_call_llm_json", fail)

    response = client.post("/api/ai/chat", json={"message": "Verification Failure Fallback Item"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["source"] == "heuristic"
    assert payload["ai_status"] == "ai_unavailable"
    assert payload["notice"]
    assert "did not return a usable answer" in payload["response_text"]
    assert any(item["product_id"] == product["id"] for item in payload["items"])


def test_assistant_inline_budget_filters_products(client):
    shop = create_shop_with_owner(client)
    affordable = create_product(
        client, shop["shop_headers"], name="Verification Budget Milk 1L", price=60.0
    )
    create_product(
        client, shop["shop_headers"], name="Verification Premium C100 Serum", price=900.0
    )

    response = client.post(
        "/api/ai/chat", json={"message": "Verification Budget Milk under ₹100"}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["budget_limit"] == 100.0
    assert affordable["id"] in [item["product_id"] for item in payload["items"]]
    assert all(item["price"] <= 100.0 for item in payload["items"])


def test_assistant_inline_budget_basket_total_fits_budget(client):
    shop = create_shop_with_owner(client)
    create_product(client, shop["shop_headers"], name="Verification Staple Rice", price=150.0)
    create_product(client, shop["shop_headers"], name="Verification Cooking Oil", price=120.0)
    create_product(client, shop["shop_headers"], name="Verification Luxury Gift Box", price=900.0)

    response = client.post(
        "/api/ai/chat", json={"message": "What can I buy under ₹250?"}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["items"]
    assert payload["budget_limit"] == 250.0
    assert payload["total_subtotal"] <= 250.0


def test_assistant_category_query_includes_shop_category_products(client):
    shop = create_shop_with_owner(client)
    product = create_product(
        client, shop["shop_headers"], name="Verification Unrelated Gadget", price=50.0
    )
    categories = client.get("/api/categories").json()
    category_name = next(
        category["name"] for category in categories
        if category["id"] == shop["category_id"]
    )

    response = client.post(
        "/api/ai/chat", json={"message": f"Show me {category_name} products"}
    )
    assert response.status_code == 200
    assert product["id"] in [item["product_id"] for item in response.json()["items"]]


def test_assistant_recommendations_require_authentication(client):
    response = client.get("/api/ai/recommendations")
    assert response.status_code == 401


def test_assistant_budget_basket_uses_real_store_catalogue(client):
    shop = create_shop_with_owner(client)
    create_product(client, shop["shop_headers"], name="Budget Pencil", price=20.0)
    create_product(client, shop["shop_headers"], name="Budget Eraser", price=10.0)

    response = client.get(
        "/api/ai/budget-basket",
        params={"store_id": shop["store"]["id"], "target_budget": 35},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_spent"] <= 35
    assert payload["basket_items"]
    assert all(item["stock_quantity"] >= 0 for item in payload["basket_items"])


def test_assistant_price_comparison_only_returns_real_products(client):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], name="Verification Comparison Pen")

    response = client.get(
        "/api/ai/price-comparison",
        params={"product_name": product["name"]},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["product"]
    assert any(
        store.get("product_name") == product["name"]
        or store.get("name") == shop["store"]["name"]
        for store in payload["stores"]
    )


def test_assistant_shopping_list_context_requires_owner(client):
    headers, _ = register_user(client, "assistant-list", role="customer")
    response = client.post(
        "/api/ai/chat",
        json={"message": "milk", "list_id": 999999},
        headers=headers,
    )
    assert response.status_code == 404
