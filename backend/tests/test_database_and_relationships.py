"""Database schema, constraint, relationship and legacy-migration tests."""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy import inspect

from app.models.models import (
    Address,
    Cart,
    CartItem,
    Category,
    DeliveryTracker,
    Inventory,
    Notification,
    Order,
    OrderItem,
    Product,
    ProductImage,
    Role,
    Store,
    StoreReview,
    User,
)
from app.core.database import engine
from tests.conftest import (
    ADDRESS_PAYLOAD,
    BACKEND_DIR,
    create_product,
    create_shop_with_owner,
    register_user,
)


REQUIRED_TABLES = {
    "users",
    "roles",
    "shops",
    "categories",
    "products",
    "product_images",
    "inventory",
    "carts",
    "cart_items",
    "orders",
    "order_items",
    "addresses",
    "reviews",
    "customer_wishlist",
    "notifications",
    "delivery_trackers",
    "delivery_events",
}


def test_required_tables_and_foreign_keys_exist():
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert REQUIRED_TABLES.issubset(tables)

    expected_foreign_keys = {
        "users": {"roles"},
        "shops": {"users", "categories"},
        "products": {"shops"},
        "product_images": {"products"},
        "inventory": {"products"},
        "carts": {"users"},
        "cart_items": {"carts", "products"},
        "orders": {"users", "shops"},
        "order_items": {"orders", "products"},
        "addresses": {"users"},
        "reviews": {"shops", "products", "users"},
        "notifications": {"users"},
    }
    for table, expected_targets in expected_foreign_keys.items():
        actual_targets = {
            foreign_key["referred_table"]
            for foreign_key in inspector.get_foreign_keys(table)
        }
        assert expected_targets.issubset(actual_targets), table


def test_orm_relationships_are_navigable(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"])
    customer_headers, customer = register_user(client, "relationships")

    address_response = client.post(
        "/api/customers/addresses", headers=customer_headers, json=ADDRESS_PAYLOAD
    )
    assert address_response.status_code == 201

    client.post(
        "/api/cart/items",
        headers=customer_headers,
        json={"product_id": product["id"], "quantity": 2},
    )
    order_response = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "store_id": shop["store"]["id"],
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )
    assert order_response.status_code == 201
    order_id = order_response.json()["id"]

    review_response = client.post(
        "/api/reviews",
        headers=customer_headers,
        json={"target_type": "store", "target_id": shop["store"]["id"], "rating": 4},
    )
    assert review_response.status_code == 201

    product_review_response = client.post(
        "/api/reviews",
        headers=customer_headers,
        json={"target_type": "product", "target_id": product["id"], "rating": 5},
    )
    assert product_review_response.status_code == 201

    db.expire_all()
    db_user = db.query(User).filter(User.email == customer["email"]).one()
    db_shop = db.query(Store).filter(Store.id == shop["store"]["id"]).one()
    db_product = db.query(Product).filter(Product.id == product["id"]).one()
    db_order = db.query(Order).filter(Order.id == order_id).one()

    assert isinstance(db_user.role_ref, Role)
    assert db_user.role_ref.name == "customer"
    assert db_user.addresses and isinstance(db_user.addresses[0], Address)
    assert isinstance(db_user.cart, Cart)
    assert db_user.cart.items and isinstance(db_user.cart.items[0], CartItem)
    assert db_user.notifications and isinstance(db_user.notifications[0], Notification)
    assert db_user.reviews and isinstance(db_user.reviews[0], StoreReview)

    assert db_shop.shopkeeper.id == shop["shopkeeper"]["id"]
    assert db_shop.category and isinstance(db_shop.category, Category)
    assert db_shop.products and db_shop.products[0].id == product["id"]
    assert db_shop.orders and db_shop.orders[0].id == order_id
    assert db_shop.reviews and db_shop.reviews[0].customer_id == customer["id"]

    assert db_product.images and isinstance(db_product.images[0], ProductImage)
    assert isinstance(db_product.inventory, Inventory)
    assert db_product.cart_items and db_product.cart_items[0].product_id == product["id"]
    assert db_product.order_items and isinstance(db_product.order_items[0], OrderItem)
    assert db_product.reviews

    assert db_order.customer.id == customer["id"]
    assert db_order.store.id == shop["store"]["id"]
    assert len(db_order.items) == 1
    assert any(isinstance(tracker, DeliveryTracker) for tracker in db_shop.trackers)


def test_database_check_constraints(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"])

    db.add(Product(store_id=shop["store"]["id"], name="Invalid price", price=-1.0))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    db.add(
        StoreReview(
            review_type="product",
            product_id=product["id"],
            rating=6.0,
            is_approved=True,
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    cart = Cart(customer_id=shop["shopkeeper"]["id"])
    db.add(cart)
    db.flush()
    db.add(CartItem(cart_id=cart.id, product_id=product["id"], quantity=0, unit_price=1.0))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_legacy_sqlite_migration_renames_tables_and_preserves_rows():
    migration_script = r'''
import json
import os
import sqlite3
import sys
from pathlib import Path

db_path = Path(sys.argv[1])
os.environ["SECRET_KEY"] = "legacy-migration-test-secret"
os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "false"

conn = sqlite3.connect(db_path)
conn.executescript(
    """
    CREATE TABLE users (
        id INTEGER PRIMARY KEY,
        email VARCHAR(255) UNIQUE NOT NULL,
        full_name VARCHAR(255) NOT NULL,
        hashed_password VARCHAR(255) NOT NULL,
        role VARCHAR(50) NOT NULL DEFAULT 'customer',
        phone VARCHAR(50),
        is_active BOOLEAN DEFAULT 1,
        created_at DATETIME
    );
    CREATE TABLE categories (
        id INTEGER PRIMARY KEY,
        name VARCHAR(100) UNIQUE NOT NULL,
        slug VARCHAR(100) UNIQUE NOT NULL,
        icon VARCHAR(100) NOT NULL,
        description TEXT,
        is_active BOOLEAN DEFAULT 1
    );
    CREATE TABLE stores (
        id INTEGER PRIMARY KEY,
        shopkeeper_id INTEGER NOT NULL REFERENCES users(id),
        category_id INTEGER NOT NULL REFERENCES categories(id),
        name VARCHAR(255) NOT NULL,
        description TEXT,
        address VARCHAR(255) NOT NULL,
        city VARCHAR(100) NOT NULL,
        state VARCHAR(100) NOT NULL,
        pincode VARCHAR(20) NOT NULL,
        phone VARCHAR(50) NOT NULL,
        email VARCHAR(255),
        latitude FLOAT,
        longitude FLOAT,
        rating FLOAT,
        is_verified BOOLEAN DEFAULT 0,
        verification_status VARCHAR(50) DEFAULT 'pending',
        rejection_reason TEXT,
        opens_at VARCHAR(50) DEFAULT '08:00 AM',
        closes_at VARCHAR(50) DEFAULT '10:00 PM',
        delivery_enabled BOOLEAN DEFAULT 1,
        pickup_enabled BOOLEAN DEFAULT 1,
        min_order_amount FLOAT DEFAULT 0,
        delivery_fee FLOAT DEFAULT 30,
        created_at DATETIME,
        updated_at DATETIME
    );
    CREATE TABLE products (
        id INTEGER PRIMARY KEY,
        store_id INTEGER NOT NULL REFERENCES stores(id),
        name VARCHAR(255) NOT NULL,
        description TEXT,
        sku VARCHAR(100),
        brand VARCHAR(100),
        category_name VARCHAR(100),
        price FLOAT NOT NULL,
        compare_at_price FLOAT,
        cost_price FLOAT,
        stock_quantity INTEGER NOT NULL DEFAULT 0,
        low_stock_threshold INTEGER DEFAULT 5,
        is_available BOOLEAN DEFAULT 1,
        image_url TEXT,
        unit VARCHAR(50) DEFAULT 'item',
        created_at DATETIME,
        updated_at DATETIME
    );
    CREATE TABLE store_reviews (
        id INTEGER PRIMARY KEY,
        store_id INTEGER NOT NULL REFERENCES stores(id),
        customer_id INTEGER REFERENCES users(id),
        rating FLOAT NOT NULL,
        comment TEXT,
        created_at DATETIME
    );
    INSERT INTO users (id, email, full_name, hashed_password, role, phone, is_active)
        VALUES (1, 'legacy@example.test', 'Legacy Owner', 'hashed-value', 'shopkeeper', NULL, 1);
    INSERT INTO categories (id, name, slug, icon, description, is_active)
        VALUES (1, 'Legacy Category', 'legacy', 'Store', 'Legacy', 1);
    INSERT INTO stores (id, shopkeeper_id, category_id, name, address, city, state, pincode, phone, verification_status)
        VALUES (1, 1, 1, 'Legacy Shop', '1 Old Road', 'Bengaluru', 'Karnataka', '560001', '9000000000', 'approved');
    INSERT INTO products (id, store_id, name, price, stock_quantity)
        VALUES (1, 1, 'Legacy Product', 99.0, 5);
    INSERT INTO store_reviews (id, store_id, customer_id, rating, comment)
        VALUES (1, 1, 1, 4.0, 'Legacy review');
    """
)
conn.commit()
conn.close()

import app.models.models  # noqa: F401 - registers metadata
from app.core.database import engine, migrate_database, inspect
from app.seed_data import seed_database

changes = migrate_database()
seed_database()
inspector = inspect(engine)
tables = set(inspector.get_table_names())
review_columns = {column["name"] for column in inspector.get_columns("reviews")}
product_fks = inspector.get_foreign_keys("products")
with engine.connect() as connection:
    from sqlalchemy import text
    role_id = connection.execute(
        text("SELECT role_id FROM users WHERE id = 1")
    ).scalar()
    review_type = connection.execute(
        text("SELECT review_type FROM reviews WHERE id = 1")
    ).scalar()

print(json.dumps({
    "changes": changes,
    "has_shops": "shops" in tables,
    "has_reviews": "reviews" in tables,
    "has_stores": "stores" in tables,
    "has_store_reviews": "store_reviews" in tables,
    "shop_count": inspector.has_table("shops"),
    "review_type": review_type,
    "role_id": role_id,
    "product_fk_tables": sorted({fk["referred_table"] for fk in product_fks}),
    "review_columns": sorted(review_columns),
}))
'''

    with tempfile.TemporaryDirectory() as temp_dir:
        legacy_path = Path(temp_dir) / "legacy.db"
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{legacy_path.as_posix()}"
        env["SECRET_KEY"] = "legacy-migration-test-secret"
        env["SEED_DEMO_DATA"] = "false"
        result = subprocess.run(
            [sys.executable, "-c", migration_script, str(legacy_path)],
            cwd=str(BACKEND_DIR),
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        output = json.loads(result.stdout.strip().splitlines()[-1])

    assert output["changes"] > 0
    assert output["has_shops"] is True
    assert output["has_reviews"] is True
    assert output["has_stores"] is False
    assert output["has_store_reviews"] is False
    assert output["review_type"] == "store"
    assert output["role_id"] is not None
    assert "shops" in output["product_fk_tables"]
    assert {"review_type", "product_id", "is_approved"}.issubset(
        set(output["review_columns"])
    )


def test_migration_is_idempotent():
    first = inspect(engine).get_table_names()
    from app.core.database import migrate_database

    assert migrate_database() == 0
    assert set(inspect(engine).get_table_names()) == set(first)
