"""SQLAlchemy models for Bazaar AI.

Defines all domain tables and relationships for the multi-store commerce
platform. Designed for SQLite in development and PostgreSQL-ready for
production. Every table uses `id INTEGER PRIMARY KEY` with audit timestamps.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    Text,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    CheckConstraint,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Core identity & access
# ---------------------------------------------------------------------------
class Role(Base):
    """Named access role. Users reference a role row and keep a string mirror
    for fast, backwards-compatible authorization checks."""

    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    users = relationship("User", back_populates="role_ref")


class User(Base):
    """Platform user — customer, shopkeeper, or admin."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('customer', 'shopkeeper', 'admin')", name="ck_users_role"),
    )

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="customer", index=True)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=True, index=True)
    phone = Column(String(50), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    # Relationships
    role_ref = relationship("Role", back_populates="users")
    stores = relationship("Store", back_populates="shopkeeper", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="customer")
    complaints = relationship("Complaint", back_populates="customer")
    wishlist_entries = relationship("CustomerWishlist", back_populates="customer", cascade="all, delete-orphan")
    shopping_lists = relationship("CustomerShoppingList", back_populates="customer", cascade="all, delete-orphan")
    addresses = relationship("Address", back_populates="user", cascade="all, delete-orphan")
    cart = relationship("Cart", back_populates="customer", uselist=False, cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    reviews = relationship("StoreReview", back_populates="customer", cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# Catalogue
# ---------------------------------------------------------------------------
class Category(Base):
    """Business category (Grocery, Clothing, Stationery, Medical, ...)."""

    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    slug = Column(String(100), unique=True, nullable=False)
    icon = Column(String(100), nullable=False, default="Store")
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)

    stores = relationship("Store", back_populates="category")


class Store(Base):
    """Shop entity: shopkeeper-owned store with verification and fulfilment settings.

    The Python class name `Store` is retained for source compatibility with the
    approved Stage 1 routers; `Shop` is exported as an alias below.
    """

    __tablename__ = "shops"
    __table_args__ = (
        CheckConstraint(
            "rating IS NULL OR (rating >= 0 AND rating <= 5)",
            name="ck_shops_rating_range",
        ),
        CheckConstraint("min_order_amount >= 0", name="ck_shops_min_order_nonnegative"),
        CheckConstraint("delivery_fee >= 0", name="ck_shops_delivery_fee_nonnegative"),
    )

    id = Column(Integer, primary_key=True, index=True)
    shopkeeper_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False, index=True)

    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    address = Column(String(255), nullable=False)
    city = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    pincode = Column(String(20), nullable=False)
    phone = Column(String(50), nullable=False)
    email = Column(String(255), nullable=True)
    banner_url = Column(Text, nullable=True)
    logo_url = Column(Text, nullable=True)

    # Map discovery
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    rating = Column(Float, nullable=True)  # 0–5 average from reviews

    # Verification workflow
    is_verified = Column(Boolean, default=False)
    verification_status = Column(String(50), default="pending")  # pending | approved | rejected
    rejection_reason = Column(Text, nullable=True)

    # Fulfilment settings
    opens_at = Column(String(50), default="08:00 AM")
    closes_at = Column(String(50), default="10:00 PM")
    delivery_enabled = Column(Boolean, default=True)
    pickup_enabled = Column(Boolean, default=True)
    min_order_amount = Column(Float, default=0.0)
    delivery_fee = Column(Float, default=30.0)

    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    # Relationships
    shopkeeper = relationship("User", back_populates="stores")
    category = relationship("Category", back_populates="stores")
    products = relationship("Product", back_populates="store", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="store")
    suppliers = relationship("Supplier", back_populates="store", cascade="all, delete-orphan")
    complaints = relationship("Complaint", back_populates="store")
    wishlists = relationship("CustomerWishlist", back_populates="store", cascade="all, delete-orphan")
    offers = relationship("StoreOffer", back_populates="store", cascade="all, delete-orphan")
    reviews = relationship("StoreReview", back_populates="store", cascade="all, delete-orphan")
    trackers = relationship("DeliveryTracker", back_populates="store", cascade="all, delete-orphan")


class Product(Base):
    """A product in a store's catalogue."""

    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    store_id = Column(Integer, ForeignKey("shops.id"), nullable=False, index=True)

    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    sku = Column(String(100), nullable=True)
    brand = Column(String(100), nullable=True)
    category_name = Column(String(100), nullable=True, index=True)  # internal sub-category

    price = Column(Float, nullable=False)
    compare_at_price = Column(Float, nullable=True)
    cost_price = Column(Float, nullable=True)

    stock_quantity = Column(Integer, default=0, nullable=False)
    low_stock_threshold = Column(Integer, default=5, nullable=False)
    is_available = Column(Boolean, default=True)

    # Moderation workflow: pending -> approved | rejected (admin controlled).
    approval_status = Column(String(50), default="pending", server_default="pending", index=True)
    approval_rejected_reason = Column(Text, nullable=True)

    image_url = Column(Text, nullable=True)
    unit = Column(String(50), default="item")  # kg, g, pcs, pack, dose, plate

    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    # Indexes and constraints for common queries and data integrity
    __table_args__ = (
        Index("ix_products_store_available", "store_id", "is_available"),
        Index("ix_products_store_category", "store_id", "category_name"),
        CheckConstraint("price >= 0", name="ck_products_price_nonnegative"),
        CheckConstraint("stock_quantity >= 0", name="ck_products_stock_nonnegative"),
    )

    store = relationship("Store", back_populates="products")
    order_items = relationship("OrderItem", back_populates="product")
    wishlist_entries = relationship("CustomerWishlist", back_populates="product", cascade="all, delete-orphan")
    images = relationship(
        "ProductImage",
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductImage.sort_order",
    )
    inventory = relationship("Inventory", back_populates="product", uselist=False, cascade="all, delete-orphan")
    cart_items = relationship("CartItem", back_populates="product", cascade="all, delete-orphan")
    reviews = relationship("StoreReview", back_populates="product", cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------
class Order(Base):
    """Customer order with status workflow and payment tracking."""

    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(50), unique=True, index=True, nullable=False)
    customer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    store_id = Column(Integer, ForeignKey("shops.id"), nullable=False, index=True)

    subtotal = Column(Float, nullable=False)
    delivery_fee = Column(Float, default=0.0)
    discount = Column(Float, default=0.0)
    total_amount = Column(Float, nullable=False)

    # Status workflow: placed -> confirmed -> preparing -> ready -> out_for_delivery -> delivered
    #                 -> cancelled / rejected
    status = Column(String(50), default="placed", index=True)
    order_type = Column(String(50), default="delivery")  # delivery | pickup

    # Payment
    payment_method = Column(String(50), default="cash_on_delivery")  # Stage 2: cash_on_delivery only
    payment_status = Column(String(50), default="pending")  # pending | completed | failed
    payment_ref = Column(String(100), nullable=True)

    delivery_address = Column(Text, nullable=True)
    customer_notes = Column(Text, nullable=True)
    shopkeeper_notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=utcnow, index=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    customer = relationship("User", back_populates="orders")
    store = relationship("Store", back_populates="orders")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    complaints = relationship("Complaint", back_populates="order")


class OrderItem(Base):
    """A line item within an order."""

    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
        CheckConstraint("unit_price >= 0", name="ck_order_items_price_nonnegative"),
        CheckConstraint("total_price >= 0", name="ck_order_items_total_nonnegative"),
    )

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True, index=True)
    product_name = Column(String(255), nullable=False)
    unit_price = Column(Float, nullable=False)
    quantity = Column(Integer, nullable=False)
    total_price = Column(Float, nullable=False)
    unit = Column(String(50), default="item")

    order = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")


# ---------------------------------------------------------------------------
# Complaints
# ---------------------------------------------------------------------------
class Complaint(Base):
    """Customer grievance ticket with validated status lifecycle."""

    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True, index=True)
    store_id = Column(Integer, ForeignKey("shops.id"), nullable=True, index=True)

    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(100), default="general")  # delivery_delay | damaged_item | wrong_item | billing_issue | general
    status = Column(String(50), default="open", index=True)  # open | under_review | resolved | closed | rejected
    severity = Column(String(50), default="medium")  # low | medium | high | critical
    image_url = Column(Text, nullable=True)
    ai_suggested_resolution = Column(Text, nullable=True)
    escalated_to_admin = Column(Boolean, default=False)
    resolution_notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=utcnow, index=True)
    resolved_at = Column(DateTime, nullable=True)

    customer = relationship("User", back_populates="complaints")
    order = relationship("Order", back_populates="complaints")
    store = relationship("Store", back_populates="complaints")


# ---------------------------------------------------------------------------
# Suppliers
# ---------------------------------------------------------------------------
class Supplier(Base):
    """Vendor directory entry for a shopkeeper's store."""

    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)
    store_id = Column(Integer, ForeignKey("shops.id"), nullable=False, index=True)

    name = Column(String(255), nullable=False)
    contact_person = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    email = Column(String(255), nullable=True)
    address = Column(Text, nullable=True)
    products_supplied = Column(Text, nullable=True)

    created_at = Column(DateTime, default=utcnow)

    store = relationship("Store", back_populates="suppliers")


# ---------------------------------------------------------------------------
# Platform settings
# ---------------------------------------------------------------------------
class PlatformSetting(Base):
    """Platform-wide key/value settings."""

    __tablename__ = "platform_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), unique=True, nullable=False)
    value = Column(Text, nullable=False)
    description = Column(Text, nullable=True)


# ---------------------------------------------------------------------------
# Part 3: Offers, Reviews, Wishlist, Delivery tracking
# ---------------------------------------------------------------------------
class StoreOffer(Base):
    """Discount/offer entity for a store (store-wide or product-specific)."""

    __tablename__ = "store_offers"

    id = Column(Integer, primary_key=True, index=True)
    store_id = Column(Integer, ForeignKey("shops.id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    discount_percent = Column(Float, nullable=True)  # e.g. 15.0 for 15% off
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    valid_until = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)

    store = relationship("Store", back_populates="offers")
    product = relationship("Product")


class StoreReview(Base):
    """Unified store/product review. Class name is kept for Stage 1 compatibility."""

    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_reviews_rating_range"),
        CheckConstraint(
            "store_id IS NOT NULL OR product_id IS NOT NULL",
            name="ck_reviews_target_required",
        ),
        Index("ix_reviews_store_created", "store_id", "created_at"),
        Index("ix_reviews_product_created", "product_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    review_type = Column(String(20), default="store", nullable=False, index=True)  # store | product
    store_id = Column(Integer, ForeignKey("shops.id"), nullable=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True, index=True)
    customer_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    rating = Column(Float, nullable=False)
    comment = Column(Text, nullable=True)
    is_approved = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    store = relationship("Store", back_populates="reviews")
    product = relationship("Product", back_populates="reviews")
    customer = relationship("User", back_populates="reviews")


class CustomerWishlist(Base):
    """Customer's saved products for later purchase."""

    __tablename__ = "customer_wishlist"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    store_id = Column(Integer, ForeignKey("shops.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    created_at = Column(DateTime, default=utcnow)

    customer = relationship("User", back_populates="wishlist_entries")
    store = relationship("Store", back_populates="wishlists")
    product = relationship("Product", back_populates="wishlist_entries")


class DeliveryTracker(Base):
    """Real-time delivery tracking record linked to an order."""

    __tablename__ = "delivery_trackers"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, unique=True, index=True)
    customer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    store_id = Column(Integer, ForeignKey("shops.id"), nullable=False, index=True)

    # Snapshot of locations at tracking start
    store_latitude = Column(Float, nullable=True)
    store_longitude = Column(Float, nullable=True)
    customer_latitude = Column(Float, nullable=True)
    customer_longitude = Column(Float, nullable=True)
    store_address = Column(Text, nullable=True)
    customer_address = Column(Text, nullable=True)

    # Live partner location
    partner_latitude = Column(Float, nullable=True)
    partner_longitude = Column(Float, nullable=True)
    partner_name = Column(String(100), nullable=True)
    partner_phone = Column(String(50), nullable=True)

    status = Column(String(50), default="placed", index=True)  # placed | on_the_way | in_transit | arriving | delivered | cancelled
    estimated_arrival_at = Column(DateTime, nullable=True)
    eta_label = Column(String(50), nullable=True)
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    order = relationship("Order")
    customer = relationship("User")
    store = relationship("Store", back_populates="trackers")
    events = relationship("DeliveryEvent", back_populates="tracker", cascade="all, delete-orphan", order_by="DeliveryEvent.created_at")


class DeliveryEvent(Base):
    """Ordered delivery status/location history events."""

    __tablename__ = "delivery_events"

    id = Column(Integer, primary_key=True, index=True)
    tracker_id = Column(Integer, ForeignKey("delivery_trackers.id"), nullable=False, index=True)
    event_type = Column(String(50), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, index=True)

    tracker = relationship("DeliveryTracker", back_populates="events")


# ---------------------------------------------------------------------------
# Part 2: Customer preferences (personalization)
# ---------------------------------------------------------------------------
class CustomerPreference(Base):
    """Per-customer preferences: favorite categories, product favorites, avg spend."""

    __tablename__ = "customer_preferences"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True, index=True)
    favorite_store_id = Column(Integer, ForeignKey("shops.id"), nullable=True)

    category_weights = Column(Text, nullable=True)  # JSON: {"Dairy": 3, "Fresh Fruits": 1}
    product_favorites = Column(Text, nullable=True)  # JSON array of product ids
    avg_order_value = Column(Float, nullable=True)
    last_order_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    customer = relationship("User")
    store = relationship("Store")


# ---------------------------------------------------------------------------
# Part 4: My Lists (shopping lists)
# ---------------------------------------------------------------------------
class CustomerShoppingList(Base):
    """A customer's saved shopping list (works for every store category)."""

    __tablename__ = "customer_shopping_lists"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(255), nullable=False, index=True)
    category = Column(String(100), nullable=True)
    favorite = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    customer = relationship("User", back_populates="shopping_lists")
    items = relationship("CustomerShoppingListItem", back_populates="list", cascade="all, delete-orphan")


class CustomerShoppingListItem(Base):
    """One item inside a customer shopping list."""

    __tablename__ = "customer_shopping_list_items"

    id = Column(Integer, primary_key=True, index=True)
    list_id = Column(Integer, ForeignKey("customer_shopping_lists.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True, index=True)
    name = Column(String(255), nullable=False)
    quantity = Column(Integer, default=1, nullable=False)
    checked = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    list = relationship("CustomerShoppingList", back_populates="items")
    product = relationship("Product")


# ---------------------------------------------------------------------------
# Stage 2: product media, inventory, cart, addresses and notifications
# ---------------------------------------------------------------------------
class ProductImage(Base):
    """Additional catalogue image. The product's legacy `image_url` remains the
    primary image; this table stores ordered gallery images."""

    __tablename__ = "product_images"
    __table_args__ = (
        Index("ix_product_images_product_sort", "product_id", "sort_order"),
    )

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    image_url = Column(Text, nullable=False)
    alt_text = Column(String(255), nullable=True)
    sort_order = Column(Integer, default=0, nullable=False)
    is_primary = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    product = relationship("Product", back_populates="images")


class Inventory(Base):
    """Stock and replenishment record. Kept one-to-one with Product and kept in
    sync by the inventory service on every stock mutation."""

    __tablename__ = "inventory"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_inventory_quantity_nonnegative"),
        CheckConstraint("reserved_quantity >= 0", name="ck_inventory_reserved_nonnegative"),
    )

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, unique=True, index=True)
    quantity = Column(Integer, default=0, nullable=False)
    reserved_quantity = Column(Integer, default=0, nullable=False)
    low_stock_threshold = Column(Integer, default=5, nullable=False)
    reorder_level = Column(Integer, default=0, nullable=False)
    unit_cost = Column(Float, nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    product = relationship("Product", back_populates="inventory")


class Cart(Base):
    """One active cart per customer. Items may span shops; checkout is scoped
    to a single shop via `POST /api/cart/checkout`."""

    __tablename__ = "carts"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True, index=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    customer = relationship("User", back_populates="cart")
    items = relationship("CartItem", back_populates="cart", cascade="all, delete-orphan")


class CartItem(Base):
    """A line in a customer cart with a price snapshot."""

    __tablename__ = "cart_items"
    __table_args__ = (
        UniqueConstraint("cart_id", "product_id", name="uq_cart_items_cart_product"),
        CheckConstraint("quantity > 0", name="ck_cart_items_quantity_positive"),
    )

    id = Column(Integer, primary_key=True, index=True)
    cart_id = Column(Integer, ForeignKey("carts.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    quantity = Column(Integer, default=1, nullable=False)
    unit_price = Column(Float, nullable=False)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    cart = relationship("Cart", back_populates="items")
    product = relationship("Product", back_populates="cart_items")


class Address(Base):
    """Customer delivery address with a single default address per user."""

    __tablename__ = "addresses"
    __table_args__ = (
        Index("ix_addresses_user_default", "user_id", "is_default"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    label = Column(String(50), default="home", nullable=False)  # home | work | other
    line1 = Column(String(255), nullable=False)
    line2 = Column(String(255), nullable=True)
    city = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    pincode = Column(String(20), nullable=False)
    country = Column(String(100), default="India", nullable=False)
    phone = Column(String(50), nullable=True)
    is_default = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="addresses")


class Notification(Base):
    """Persistent, role-scoped in-app notification for a user."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read_created", "user_id", "is_read", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    type = Column(String(50), default="system", nullable=False, index=True)
    is_read = Column(Boolean, default=False, nullable=False)
    related_entity = Column(String(50), nullable=True)
    related_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow, index=True)

    user = relationship("User", back_populates="notifications")


# Public aliases: Stage 2 domain names with Stage 1 source compatibility.
Shop = Store
Review = StoreReview
