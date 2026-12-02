"""Product catalogue, image gallery, inventory and price management tests."""

from app.models.models import Inventory, Product, ProductImage
from tests.conftest import create_product, create_shop_with_owner, register_user


def test_product_crud_creates_inventory_and_primary_image(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(
        client,
        shop["shop_headers"],
        name="Amul Milk 1L",
        price=68.0,
        stock_quantity=12,
        low_stock_threshold=4,
    )

    db.expire_all()
    db_product = db.query(Product).filter(Product.id == product["id"]).one()
    inventory = db.query(Inventory).filter(Inventory.product_id == product["id"]).one()
    images = db.query(ProductImage).filter(ProductImage.product_id == product["id"]).all()

    assert db_product.store_id == shop["store"]["id"]
    assert inventory.quantity == 12
    assert inventory.low_stock_threshold == 4
    assert len(images) == 1
    assert images[0].is_primary is True

    detail = client.get(f"/api/products/{product['id']}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Amul Milk 1L"

    updated = client.put(
        f"/api/products/{product['id']}",
        headers=shop["shop_headers"],
        json={"name": "Amul Taza Milk 1L", "stock_quantity": 7},
    )
    assert updated.status_code == 200
    db.expire_all()
    assert db.query(Inventory).filter(Inventory.product_id == product["id"]).one().quantity == 7

    deleted = client.delete(
        f"/api/products/{product['id']}", headers=shop["shop_headers"]
    )
    assert deleted.status_code == 200
    db.expire_all()
    assert db.query(Product).filter(Product.id == product["id"]).first() is None
    assert db.query(Inventory).filter(Inventory.product_id == product["id"]).first() is None
    assert db.query(ProductImage).filter(ProductImage.product_id == product["id"]).count() == 0


def test_product_search_filters_sorting_and_pagination(client):
    shop = create_shop_with_owner(client)
    for index in range(4):
        create_product(
            client,
            shop["shop_headers"],
            name=f"Filter Product {index}",
            price=10.0 + index,
            category_name="Searchable",
            stock_quantity=10,
        )

    response = client.get(
        "/api/products",
        params={
            "search": "filter product",
            "category_name": "searchable",
            "min_price": 11,
            "max_price": 13,
            "available_only": True,
            "sort_by": "price",
            "sort_order": "desc",
            "page": 1,
            "page_size": 2,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert [item["price"] for item in body["data"]] == [13.0, 12.0]
    assert body["meta"]["total"] == 3
    assert body["meta"]["total_pages"] == 2
    assert body["meta"]["has_next"] is True
    assert body["meta"]["has_prev"] is False

    page_two = client.get(
        "/api/products",
        params={"search": "filter product", "page": 2, "page_size": 2},
    ).json()
    assert len(page_two["data"]) == 2
    assert page_two["meta"]["has_prev"] is True


def test_product_image_gallery(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"])

    created = client.post(
        f"/api/products/{product['id']}/images",
        headers=shop["shop_headers"],
        json={
            "image_url": "/images/products/test-gallery-1.jpg",
            "alt_text": "Gallery image",
            "sort_order": 1,
            "is_primary": True,
        },
    )
    assert created.status_code == 201
    image_id = created.json()["id"]

    listed = client.get(f"/api/products/{product['id']}/images")
    assert listed.status_code == 200
    assert len(listed.json()) == 2
    assert any(item["image_url"].endswith("gallery-1.jpg") for item in listed.json())

    deleted = client.delete(
        f"/api/products/{product['id']}/images/{image_id}",
        headers=shop["shop_headers"],
    )
    assert deleted.status_code == 200
    db.expire_all()
    assert db.query(ProductImage).filter(ProductImage.id == image_id).first() is None


def test_inventory_and_price_management(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"], price=100.0, stock_quantity=10)

    initial = client.get(f"/api/products/{product['id']}/inventory")
    assert initial.status_code == 200
    assert initial.json()["quantity"] == 10
    assert initial.json()["available_quantity"] == 10

    updated = client.put(
        f"/api/products/{product['id']}/inventory",
        headers=shop["shop_headers"],
        json={
            "quantity": 4,
            "low_stock_threshold": 5,
            "reorder_level": 2,
            "unit_cost": 60.0,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["quantity"] == 4
    assert updated.json()["available_quantity"] == 4

    low_stock = client.get(
        "/api/products/store/low-stock", headers=shop["shop_headers"]
    )
    assert low_stock.status_code == 200
    assert any(item["id"] == product["id"] for item in low_stock.json())

    priced = client.put(
        f"/api/products/{product['id']}/price",
        headers=shop["shop_headers"],
        json={"price": 120.0, "compare_at_price": 150.0, "cost_price": 70.0},
    )
    assert priced.status_code == 200
    assert priced.json()["price"] == 120.0

    invalid_price = client.put(
        f"/api/products/{product['id']}/price",
        headers=shop["shop_headers"],
        json={"price": 120.0, "compare_at_price": 100.0},
    )
    assert invalid_price.status_code == 400

    db.expire_all()
    row = db.query(Product).filter(Product.id == product["id"]).one()
    assert row.price == 120.0
    assert row.is_available is True


def test_shopkeeper_cannot_modify_another_shops_product(client):
    first_shop = create_shop_with_owner(client)
    product = create_product(client, first_shop["shop_headers"])

    other_headers, _ = register_user(client, "othershop", role="shopkeeper")
    response = client.put(
        f"/api/products/{product['id']}",
        headers=other_headers,
        json={"price": 1.0},
    )
    assert response.status_code == 404
