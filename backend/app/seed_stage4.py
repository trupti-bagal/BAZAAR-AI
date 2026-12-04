"""Small, idempotent Pune demo dataset for local development.

This module is deliberately separate from the older generic demo catalogue. It
adds only the five requested shops, 4–5 illustrative products per shop, and a
handful of linked customer/shop-owner records. Every listing says DEMO DATA in
its description; locations are rounded approximations and never presented as
verified coordinates or official business partnerships.

Nothing here runs unless the caller has already enabled the opt-in demo seed.
"""

from dataclasses import dataclass
from datetime import datetime
import secrets
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_password_hash
from app.models.models import (
    Address,
    Category,
    CustomerWishlist,
    Inventory,
    Order,
    OrderItem,
    Product,
    Role,
    Store,
    User,
)


DEMO_MARKER = "DEMO DATA — sample listing, not an official partnership or live inventory."

# The demo password is never hardcoded here. Callers pass it explicitly or the
# seeded value comes from the DEMO_STAGE4_PASSWORD environment variable; seeding
# is refused when no password has been configured.

DEMO_EMAILS = {
    "customer": "demo.customer@bazaar.ai",
    "shopkeeper": "demo.owner@bazaar.ai",
    "admin": "demo.admin@bazaar.ai",
}

# Non-login owner for the four catalogue-only demo shops. It keeps the working
# shop-owner account assigned to exactly one shop without adding public logins.
DEMO_CATALOGUE_OWNER_EMAIL = "demo.catalogue-owner@bazaar.ai"

# Non-login customers used only so the working customer demo has exactly two
# orders while the shop owner still has a small order list.
DEMO_ORDER_BUYERS = (
    ("demo.order-buyer-1@bazaar.ai", "Demo Order Buyer 1", "+91 90000 10005"),
    ("demo.order-buyer-2@bazaar.ai", "Demo Order Buyer 2", "+91 90000 10006"),
)

DEMO_USER_NAMES = {
    "customer": "Demo Customer",
    "shopkeeper": "Demo Shop Owner",
    "admin": "Demo Administrator",
}

DEMO_PHONES = {
    "customer": "+91 90000 10001",
    "shopkeeper": "+91 90000 10002",
    "admin": "+91 90000 10003",
}

# The demo shop owner is assigned exactly one shop.
DEMO_OWNER_SHOP = "Burger King"

# Approximate locality points, rounded to three decimals (~100 m). These are
# demo reference points only; they are not verified premises coordinates.
APPROXIMATE_PUNE_CENTRE = (18.520, 73.856)


@dataclass(frozen=True)
class ShopSeed:
    name: str
    area: str
    address: str
    latitude: float
    longitude: float
    category_slug: str
    description: str


@dataclass(frozen=True)
class ProductSeed:
    name: str
    category_name: str
    price: float
    stock_quantity: int
    unit: str
    brand: str
    low_stock_threshold: int = 5


STAGE4_DEMO_SHOPS: Tuple[ShopSeed, ...] = (
    ShopSeed(
        name="Burger King",
        area="Fatima Nagar, Pune",
        address="Approximate demo location: Fatima Nagar, Pune",
        latitude=18.484,
        longitude=73.927,
        category_slug="restaurants",
        description=(
            "DEMO DATA — sample quick-service restaurant listing for Fatima Nagar, "
            "Pune. No official partnership; prices and stock are illustrative, "
            "and inventory is not live. Approximate demo location."
        ),
    ),
    ShopSeed(
        name="Kaka Halwai",
        area="Shewalwadi, Pune",
        address="Approximate demo location: Shewalwadi, Pune",
        latitude=18.466,
        longitude=73.824,
        category_slug="restaurants",
        description=(
            "DEMO DATA — sample Indian sweets and snacks listing for Shewalwadi, "
            "Pune. No official partnership; prices and stock are illustrative, "
            "and inventory is not live. Approximate demo location."
        ),
    ),
    ShopSeed(
        name="Grahak Peth",
        area="Pune",
        address="Approximate demo location: central Pune",
        latitude=18.522,
        longitude=73.877,
        category_slug="grocery",
        description=(
            "DEMO DATA — sample neighbourhood grocery listing in Pune. No official "
            "partnership; prices and stock are illustrative, and inventory is not "
            "live. Approximate demo location."
        ),
    ),
    ShopSeed(
        name="Venus Traders",
        area="FC Road, Pune",
        address="Approximate demo location: FC Road, Pune",
        latitude=18.523,
        longitude=73.842,
        category_slug="stationery",
        description=(
            "DEMO DATA — sample stationery and books listing for FC Road, Pune. No "
            "official partnership; prices and stock are illustrative, and inventory "
            "is not live. Approximate demo location."
        ),
    ),
    ShopSeed(
        name="Croma",
        area="Pune (Viman Nagar outlet)",
        address="Approximate demo location: Viman Nagar, Pune",
        latitude=18.548,
        longitude=73.909,
        category_slug="electronics",
        description=(
            "DEMO DATA — sample electronics outlet listing in Pune. No official "
            "partnership; prices and stock are illustrative, and inventory is not "
            "live. Approximate demo location."
        ),
    ),
)


def _products_for(shop_name: str, entries: Sequence[Tuple[str, str, float, int, str, str, int]]) -> Tuple[ProductSeed, ...]:
    return tuple(
        ProductSeed(
            name=name,
            category_name=category_name,
            price=price,
            stock_quantity=stock,
            unit=unit,
            brand=brand,
            low_stock_threshold=threshold,
        )
        for name, category_name, price, stock, unit, brand, threshold in entries
    )


STAGE4_DEMO_PRODUCTS: Dict[str, Tuple[ProductSeed, ...]] = {
    "Burger King": _products_for(
        "Burger King",
        (
            ("Veg Cheese Burger", "Burgers", 149.0, 24, "pcs", "Demo Kitchen", 5),
            ("Chicken Burger", "Burgers", 189.0, 18, "pcs", "Demo Kitchen", 5),
            ("Medium Fries", "Sides", 99.0, 30, "pack", "Demo Kitchen", 5),
            ("Cold Coffee", "Beverages", 129.0, 12, "cup", "Demo Kitchen", 5),
            ("Chocolate Sundae", "Desserts", 89.0, 2, "cup", "Demo Kitchen", 5),
        ),
    ),
    "Kaka Halwai": _products_for(
        "Kaka Halwai",
        (
            ("Kaju Katli 250g", "Sweets", 420.0, 12, "pack", "Demo Sweets", 5),
            ("Pista Barfi 250g", "Sweets", 480.0, 8, "pack", "Demo Sweets", 5),
            ("Motichoor Laddu 500g", "Sweets", 280.0, 15, "pack", "Demo Sweets", 5),
            ("Baklava 200g", "Sweets", 350.0, 6, "pack", "Demo Sweets", 5),
            ("Samosa Pack of 4", "Snacks", 80.0, 20, "pack", "Demo Sweets", 5),
        ),
    ),
    "Grahak Peth": _products_for(
        "Grahak Peth",
        (
            ("Basmati Rice 1kg", "Rice & Grains", 150.0, 35, "pack", "Demo Pantry", 5),
            ("Toor Dal 1kg", "Pulses", 135.0, 28, "pack", "Demo Pantry", 5),
            ("Groundnut Oil 1L", "Pantry Oils", 180.0, 14, "bottle", "Demo Pantry", 5),
            ("Whole Wheat Atta 5kg", "Flour & Atta", 260.0, 10, "pack", "Demo Pantry", 5),
            ("Free-range Eggs 6 pcs", "Dairy & Eggs", 72.0, 9, "pack", "Demo Farm", 5),
        ),
    ),
    "Venus Traders": _products_for(
        "Venus Traders",
        (
            ("A4 Notebook 200 Pages", "Notebooks", 80.0, 40, "pcs", "Demo Stationery", 5),
            ("Gel Pen Pack of 5", "Pens", 120.0, 25, "pack", "Demo Stationery", 5),
            ("Drawing Notebook", "Art Supplies", 150.0, 18, "pcs", "Demo Stationery", 5),
            ("Correction Tape", "Office Supplies", 60.0, 4, "pcs", "Demo Stationery", 5),
            ("File Folder Pack", "Office Supplies", 100.0, 22, "pack", "Demo Stationery", 5),
        ),
    ),
    "Croma": _products_for(
        "Croma",
        (
            ("USB-C Charger 20W", "Chargers", 699.0, 16, "pcs", "Demo Electronics", 5),
            ("Bluetooth Speaker", "Audio", 2499.0, 7, "pcs", "Demo Electronics", 5),
            ("Wireless Mouse", "Accessories", 899.0, 12, "pcs", "Demo Electronics", 5),
            ("10000mAh Power Bank", "Power Banks", 1599.0, 9, "pcs", "Demo Electronics", 5),
            ("HDMI Cable 1m", "Cables", 399.0, 3, "pcs", "Demo Electronics", 5),
        ),
    ),
}


DEMO_ADDRESS = {
    "label": "home",
    "line1": "Approximate demo address, FC Road",
    "line2": "DEMO DATA — not a real delivery address",
    "city": "Pune",
    "state": "Maharashtra",
    "pincode": "411001",
    "country": "India",
}


def _role_map(db: Session) -> Dict[str, int]:
    return {role.name: role.id for role in db.query(Role).all()}


def _category_map(db: Session) -> Dict[str, int]:
    return {category.slug: category.id for category in db.query(Category).all()}


def _ensure_user(
    db: Session,
    email: str,
    role: str,
    role_map: Dict[str, int],
    password: str,
    *,
    full_name: Optional[str] = None,
    phone: Optional[str] = None,
) -> User:
    """Create a demo user, or reuse an existing one without ever resetting it."""
    user = db.query(User).filter(User.email == email).first()
    if user:
        if user.role != role:
            raise ValueError(
                f"Existing account {email} has role '{user.role}'; refusing to overwrite it."
            )
        return user

    user = User(
        email=email,
        full_name=full_name or DEMO_USER_NAMES[role],
        hashed_password=get_password_hash(password),
        role=role,
        role_id=role_map[role],
        phone=phone or DEMO_PHONES[role],
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def _ensure_store(
    db: Session,
    seed: ShopSeed,
    owner: User,
    category_map: Dict[str, int],
) -> Store:
    store = (
        db.query(Store)
        .filter(Store.name == seed.name, Store.city == "Pune")
        .first()
    )
    if store:
        return store

    store = Store(
        shopkeeper_id=owner.id,
        category_id=category_map[seed.category_slug],
        name=seed.name,
        description=seed.description,
        address=seed.address,
        city="Pune",
        state="Maharashtra",
        pincode="411001",
        phone=DEMO_PHONES["shopkeeper"],
        email=None,
        banner_url=None,
        logo_url=None,
        latitude=seed.latitude,
        longitude=seed.longitude,
        rating=None,
        is_verified=True,
        verification_status="approved",
        rejection_reason=None,
        opens_at="10:00 AM",
        closes_at="09:30 PM",
        delivery_enabled=True,
        pickup_enabled=True,
        min_order_amount=0.0,
        delivery_fee=25.0,
    )
    db.add(store)
    db.flush()
    return store


def _ensure_product(db: Session, store: Store, seed: ProductSeed, index: int) -> Product:
    product = (
        db.query(Product)
        .filter(Product.store_id == store.id, Product.name == seed.name)
        .first()
    )
    if product:
        return product

    sku_slug = "".join(char for char in seed.name.upper() if char.isalnum())[:24]
    product = Product(
        store_id=store.id,
        name=seed.name,
        description=(
            f"{DEMO_MARKER} Illustrative {seed.category_name.lower()} item for the "
            f"Pune demo. Sample price ₹{seed.price:.0f} and sample stock "
            f"{seed.stock_quantity} are not live values."
        ),
        sku=f"DEMO-PUNE-{sku_slug}-{index:02d}",
        brand=seed.brand,
        category_name=seed.category_name,
        price=seed.price,
        compare_at_price=None,
        cost_price=None,
        stock_quantity=seed.stock_quantity,
        low_stock_threshold=seed.low_stock_threshold,
        is_available=True,
        image_url=None,
        unit=seed.unit,
    )
    db.add(product)
    db.flush()
    db.add(
        Inventory(
            product_id=product.id,
            quantity=seed.stock_quantity,
            reserved_quantity=0,
            low_stock_threshold=seed.low_stock_threshold,
            reorder_level=0,
            unit_cost=None,
        )
    )
    db.flush()
    return product


def _ensure_address(db: Session, customer: User) -> Address:
    address = (
        db.query(Address)
        .filter(Address.user_id == customer.id, Address.label == DEMO_ADDRESS["label"])
        .first()
    )
    if address:
        return address
    address = Address(user_id=customer.id, is_default=True, **DEMO_ADDRESS)
    db.add(address)
    db.flush()
    return address


def _ensure_wishlist(db: Session, customer: User, products: Sequence[Product]) -> None:
    for product in products:
        existing = (
            db.query(CustomerWishlist)
            .filter(
                CustomerWishlist.customer_id == customer.id,
                CustomerWishlist.product_id == product.id,
            )
            .first()
        )
        if existing:
            continue
        db.add(
            CustomerWishlist(
                customer_id=customer.id,
                store_id=product.store_id,
                product_id=product.id,
            )
        )
    db.flush()


def _ensure_order(
    db: Session,
    *,
    order_number: str,
    customer: User,
    store: Store,
    items: Iterable[Tuple[Product, int]],
    status: str,
    order_type: str,
    created_at: datetime,
    customer_notes: str,
    shopkeeper_notes: str,
) -> Order:
    order = db.query(Order).filter(Order.order_number == order_number).first()
    if order:
        return order

    item_rows = list(items)
    subtotal = round(sum(product.price * quantity for product, quantity in item_rows), 2)
    delivery_fee = 25.0 if order_type == "delivery" else 0.0
    order = Order(
        order_number=order_number,
        customer_id=customer.id,
        store_id=store.id,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        discount=0.0,
        total_amount=round(subtotal + delivery_fee, 2),
        status=status,
        order_type=order_type,
        payment_method="cash_on_delivery",
        payment_status="completed" if status == "delivered" else "pending",
        payment_ref=None,
        delivery_address=(
            "DEMO DATA — approximate demo address, FC Road, Pune; not a real delivery."
        ),
        customer_notes=f"DEMO DATA — {customer_notes}",
        shopkeeper_notes=f"DEMO DATA — {shopkeeper_notes}",
        created_at=created_at,
    )
    db.add(order)
    db.flush()

    for product, quantity in item_rows:
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                product_name=product.name,
                unit_price=product.price,
                quantity=quantity,
                total_price=round(product.price * quantity, 2),
                unit=product.unit or "item",
            )
        )
    db.flush()
    return order


def seed_stage4_pune_demo(
    db: Session,
    role_map: Optional[Dict[str, int]] = None,
    category_map: Optional[Dict[str, int]] = None,
    password: Optional[str] = None,
) -> dict:
    """Seed the five Pune demo shops and their linked sample records.

    Safe to call repeatedly: every row is looked up by its natural key first and
    existing rows are never reset, deleted, or re-ownered.
    """
    roles = dict(role_map or _role_map(db))
    categories = dict(category_map or _category_map(db))
    demo_password = password or settings.DEMO_STAGE4_PASSWORD
    if not demo_password:
        raise ValueError("A Stage 4 demo password is required before seeding.")

    users = {
        role: _ensure_user(db, email, role, roles, demo_password)
        for role, email in DEMO_EMAILS.items()
    }
    customer = users["customer"]
    owner = users["shopkeeper"]
    catalogue_owner = _ensure_user(
        db,
        DEMO_CATALOGUE_OWNER_EMAIL,
        "shopkeeper",
        roles,
        secrets.token_urlsafe(32),
        full_name="Demo Catalogue Owner",
        phone="+91 90000 10004",
    )
    order_buyers = [
        _ensure_user(
            db,
            email,
            "customer",
            roles,
            secrets.token_urlsafe(32),
            full_name=full_name,
            phone=phone,
        )
        for email, full_name, phone in DEMO_ORDER_BUYERS
    ]

    stores: Dict[str, Store] = {}
    products_by_shop: Dict[str, List[Product]] = {}
    for seed in STAGE4_DEMO_SHOPS:
        store_owner = owner if seed.name == DEMO_OWNER_SHOP else catalogue_owner
        store = _ensure_store(db, seed, store_owner, categories)
        stores[seed.name] = store
        products_by_shop[seed.name] = [
            _ensure_product(db, store, product_seed, index)
            for index, product_seed in enumerate(STAGE4_DEMO_PRODUCTS[seed.name], start=1)
        ]

    _ensure_address(db, customer)
    _ensure_wishlist(
        db,
        customer,
        [
            products_by_shop["Burger King"][0],
            products_by_shop["Grahak Peth"][2],
            products_by_shop["Venus Traders"][1],
        ],
    )

    burger = stores["Burger King"]
    kaka = stores["Kaka Halwai"]
    burger_products = products_by_shop["Burger King"]
    kaka_products = products_by_shop["Kaka Halwai"]

    customer_orders = [
        _ensure_order(
            db,
            order_number="DEMO-PUNE-C001",
            customer=customer,
            store=burger,
            items=[(burger_products[0], 2), (burger_products[2], 1)],
            status="delivered",
            order_type="delivery",
            created_at=datetime(2026, 11, 20, 13, 15),
            customer_notes="sample delivered order for the customer demo",
            shopkeeper_notes="sample packed order, no real fulfilment",
        ),
        _ensure_order(
            db,
            order_number="DEMO-PUNE-C002",
            customer=customer,
            store=kaka,
            items=[(kaka_products[1], 1)],
            status="placed",
            order_type="pickup",
            created_at=datetime(2026, 11, 24, 17, 40),
            customer_notes="sample pickup order for the customer demo",
            shopkeeper_notes="sample awaiting confirmation, no real fulfilment",
        ),
    ]

    shop_orders = [
        customer_orders[0],
        _ensure_order(
            db,
            order_number="DEMO-PUNE-S001",
            customer=order_buyers[0],
            store=burger,
            items=[(burger_products[1], 1), (burger_products[3], 2)],
            status="preparing",
            order_type="pickup",
            created_at=datetime(2026, 11, 25, 12, 30),
            customer_notes="sample order for the shop-owner demo",
            shopkeeper_notes="sample preparing order, no real fulfilment",
        ),
        _ensure_order(
            db,
            order_number="DEMO-PUNE-S002",
            customer=order_buyers[1],
            store=burger,
            items=[(burger_products[4], 3)],
            status="placed",
            order_type="delivery",
            created_at=datetime(2026, 11, 26, 19, 5),
            customer_notes="sample low-stock order for the shop-owner demo",
            shopkeeper_notes="sample review stock warning, no real fulfilment",
        ),
    ]

    db.commit()
    # Return plain identifiers rather than live ORM instances so callers may
    # keep this summary after the seeding session has closed.
    return {
        "user_ids": {role: user.id for role, user in users.items()},
        "store_ids": {name: store.id for name, store in stores.items()},
        "product_ids": {
            product.name: product.id
            for products in products_by_shop.values()
            for product in products
        },
        "customer_order_numbers": [order.order_number for order in customer_orders],
        "shop_order_numbers": [order.order_number for order in shop_orders],
    }
