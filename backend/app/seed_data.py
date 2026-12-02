"""Idempotent database seeding for Bazaar AI.

Creates demo users (admin, shopkeepers, customers), the 8 business categories,
approved stores across all categories, sample products, orders, and reviews.
Safe to run on every startup — skips if already seeded.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal, Base, engine
from app.core.security import get_password_hash
from app.seed_stage4 import seed_stage4_pune_demo
from app.models.models import (
    User, Role, Category, Store, Product, ProductImage, Inventory, Address,
    Order, OrderItem, Supplier, Complaint, PlatformSetting, StoreOffer,
    StoreReview, CustomerWishlist,
)


ROLE_NAMES = ("customer", "shopkeeper", "admin")


def _ensure_roles(db: Session) -> dict:
    """Create the role lookup rows and return {name: id}."""
    role_map = {}
    for name in ROLE_NAMES:
        role = db.query(Role).filter(Role.name == name).first()
        if not role:
            role = Role(
                name=name,
                description={
                    "customer": "Discovers stores, shops and tracks orders",
                    "shopkeeper": "Manages one shop, catalogue and orders",
                    "admin": "Verifies shops and administers the platform",
                }[name],
            )
            db.add(role)
            db.flush()
        role_map[name] = role.id
    db.commit()
    return role_map


def _backfill_user_roles(db: Session, role_map: dict) -> None:
    """Link legacy Stage 1 users to their role row without changing behaviour."""
    changed = False
    for user in db.query(User).filter(User.role_id.is_(None)).all():
        if user.role in role_map:
            user.role_id = role_map[user.role]
            changed = True
    if changed:
        db.commit()


CATEGORY_DATA = (
    ("Kirana / Grocery", "grocery", "ShoppingBag", "Fresh produce, daily essentials, farm organics, packaged pantry goods."),
    ("Clothing", "clothing", "Shirt", "Trendy apparel, formal wear, ethnic outfits, and seasonal fashion collections."),
    ("Stationery & Books", "stationery", "BookOpen", "Office supplies, art materials, notebooks, journals, and fine stationery."),
    ("Medical Store", "medical", "HeartPulse", "Prescription medicines, wellness essentials, first aid, and diagnostic kits."),
    ("Electronics", "electronics", "Cpu", "Smart gadgets, audio gear, cables, computer peripherals, and accessories."),
    ("Hardware", "hardware", "Wrench", "Home improvement tools, electricals, plumbing supplies, and durable hardware."),
    ("Beauty & Cosmetics", "beauty", "Sparkles", "Skincare, haircare, organic cosmetics, fragrances, and personal grooming."),
    ("Restaurants & Cafes", "restaurants", "Utensils", "Gourmet dishes, espresso blends, artisan bakes, and freshly prepared meals."),
)


def _ensure_categories(db: Session) -> dict:
    """Create the eight marketplace categories and return {slug: id}.

    Reference data is seeded even when demo users/products are disabled so a
    freshly registered shopkeeper can onboard a shop immediately.
    """
    cat_map = {}
    changed = False
    for name, slug, icon, description in CATEGORY_DATA:
        category = db.query(Category).filter(
            (Category.slug == slug) | (Category.name == name)
        ).first()
        if not category:
            category = Category(
                name=name,
                slug=slug,
                icon=icon,
                description=description,
                is_active=True,
            )
            db.add(category)
            db.flush()
            changed = True
        cat_map[slug] = category.id
    if changed:
        db.commit()
    return cat_map


def _ensure_product_support(db: Session) -> None:
    """Create inventory and primary gallery records for every catalogue item."""
    changed = False
    for product in db.query(Product).all():
        inventory = db.query(Inventory).filter(Inventory.product_id == product.id).first()
        if not inventory:
            db.add(
                Inventory(
                    product_id=product.id,
                    quantity=product.stock_quantity,
                    low_stock_threshold=product.low_stock_threshold,
                    reorder_level=0,
                    unit_cost=product.cost_price,
                )
            )
            changed = True
        if product.image_url and not product.images:
            db.add(
                ProductImage(
                    product_id=product.id,
                    image_url=product.image_url,
                    alt_text=product.name,
                    sort_order=0,
                    is_primary=True,
                )
            )
            changed = True
    if changed:
        db.commit()


# Stage 4: every mapped asset is a local file under frontend/public/images.
# A missing mapping intentionally leaves the catalogue entry image-less so the
# UI displays "Image unavailable" instead of a hotlink or a guessed photo.
STAGE4_LOCAL_PRODUCT_IMAGES = {
    "Oxford Crisp White Shirt": "/images/products/oxford-shirt.jpg",
    "Selvedge Relaxed Indigo Jeans": "/images/products/denim-jeans.jpg",
    "Supima Crewneck T-Shirt - Sage Green": "/images/products/supima-tshirt.jpg",
    "Merino Wool Knitted Cardigan": "/images/products/merino-cardigan.jpg",
    "Farm Fresh Organic Avocado (Pack of 2)": "/images/products/organic-avocado.jpg",
    "Desi A2 Cow Milk (1 Litre Glass Bottle)": "/images/products/desi-a2-milk.jpg",
    "Organic Cold-Pressed Mustard Oil (1L)": "/images/products/mustard-oil.jpg",
    "Himalayan Pink Rock Salt (1kg Pouch)": "/images/products/pink-salt.jpg",
    "Infrared Digital Non-Contact Thermometer": "/images/products/digital-thermometer.jpg",
    "Vitamin C + Zinc Effervescent Immunity Tablets (20 tabs)": "/images/products/vitamin-tablets.jpg",
    "Surgical First Aid Kit (45 Essential Pieces)": "/images/products/first-aid-kit.jpg",
    "Caramel Cold Brew Float": "/images/products/cold-brew.jpg",
    "Sourdough Avocado & Poached Egg Toast": "/images/products/avocado-toast.jpg",
    "Almond Croissant & Dark Chocolate Swirl": "/images/products/almond-croissant.jpg",
}

STAGE4_LOCAL_STORE_BANNERS = {
    "Apex Threads & Co.": "/images/shops/clothing-shop.jpg",
    "FreshRoot Organics": "/images/shops/grocery-shop.jpg",
    "Curie Health & Pharmacy": "/images/shops/medical-shop.jpg",
    "Café Artisan & Bistro": "/images/shops/cafe-shop.jpg",
    "QuickBite Express": "/images/shops/restaurant-shop.jpg",
}


def _ensure_stage4_catalogue(db: Session, role_map: dict, cat_map: dict) -> None:
    """Idempotently add Stage 4 catalogue rows and localise all demo imagery."""
    changed = False

    # Repoint existing rows and clear any remaining remote hotlinks.
    for store in db.query(Store).all():
        wanted = STAGE4_LOCAL_STORE_BANNERS.get(store.name)
        if wanted and store.banner_url != wanted:
            store.banner_url = wanted
            changed = True
        elif not wanted and store.banner_url and store.banner_url.lower().startswith(("http://", "https://")):
            store.banner_url = None
            changed = True
        if store.logo_url and store.logo_url.lower().startswith(("http://", "https://")):
            store.logo_url = None
            changed = True

    for product in db.query(Product).all():
        wanted = STAGE4_LOCAL_PRODUCT_IMAGES.get(product.name)
        if wanted and product.image_url != wanted:
            product.image_url = wanted
            changed = True
        elif not wanted and product.image_url and product.image_url.lower().startswith(("http://", "https://")):
            product.image_url = None
            changed = True

    for image in db.query(ProductImage).all():
        product = db.query(Product).filter(Product.id == image.product_id).first()
        wanted = product.image_url if product else None
        if image.image_url != wanted:
            image.image_url = wanted
            changed = True

    def ensure_user(email: str, full_name: str, phone: str) -> User:
        nonlocal changed
        user = db.query(User).filter(User.email == email).first()
        if user:
            return user
        user = User(
            email=email, full_name=full_name,
            hashed_password=get_password_hash(settings.DEMO_SHOPKEEPER_PASSWORD),
            role="shopkeeper", role_id=role_map["shopkeeper"],
            phone=phone, is_active=True,
        )
        db.add(user)
        db.flush()
        changed = True
        return user

    stationery_owner = ensure_user("stationery@bazaar.ai", "Nisha Rao", "+91 98765 00007")
    electronics_owner = ensure_user("electronics@bazaar.ai", "Arjun Iyer", "+91 98765 00008")
    hardware_owner = ensure_user("hardware@bazaar.ai", "Manjunath Gowda", "+91 98765 00009")
    beauty_owner = ensure_user("beauty@bazaar.ai", "Riya Kapoor", "+91 98765 00010")

    def ensure_store(name: str, owner: User, category_slug: str, description: str,
                     address: str, pincode: str, phone: str, banner: str) -> Store:
        nonlocal changed
        store = db.query(Store).filter(Store.name == name).first()
        if not store:
            store = Store(
                shopkeeper_id=owner.id, category_id=cat_map[category_slug],
                name=name, description=description, address=address,
                city="Bengaluru", state="Karnataka", pincode=pincode, phone=phone,
                banner_url=banner, logo_url=None,
                is_verified=True, verification_status="approved",
                opens_at="09:00 AM", closes_at="09:00 PM",
                delivery_enabled=True, pickup_enabled=True,
                min_order_amount=100.0, delivery_fee=25.0,
            )
            db.add(store)
            db.flush()
            changed = True
        elif store.banner_url != banner or store.logo_url is not None:
            store.banner_url = banner
            store.logo_url = None
            changed = True
        return store

    stationery_store = ensure_store(
        "Campus Stationery Hub", stationery_owner, "stationery",
        "Exam essentials, fine stationery, notebooks and writing instruments for students and offices.",
        "18 University Road, Jayanagar", "560011", "+91 98765 00007",
        "/images/shops/stationery-shop.jpg",
    )
    electronics_store = ensure_store(
        "Signal Electronics", electronics_owner, "electronics",
        "Audio gear, charging accessories and practical everyday electronics.",
        "24 Residency Road, Ashok Nagar", "560025", "+91 98765 00008",
        "/images/shops/electronics-shop.jpg",
    )
    hardware_store = ensure_store(
        "Iron grip Hardware", hardware_owner, "hardware",
        "Hand tools, measuring equipment and home improvement essentials.",
        "9 Industrial Estate, Peenya", "560058", "+91 98765 00009",
        "/images/shops/hardware-shop.jpg",
    )
    beauty_store = ensure_store(
        "Glow & Grace Cosmetics", beauty_owner, "beauty",
        "Skincare, colour cosmetics and grooming products from established brands.",
        "31 Church Street, Indiranagar", "560001", "+91 98765 00010",
        "/images/shops/beauty-shop.jpg",
    )
    grocery_store = db.query(Store).filter(Store.name == "FreshRoot Organics").first()

    def ensure_product(store: Store, name: str, description: str, sku: str,
                       category_name: str, price: float, stock: int,
                       unit: str, image_url: Optional[str] = None,
                       brand: Optional[str] = None) -> Product:
        nonlocal changed
        product = db.query(Product).filter(
            Product.store_id == store.id, Product.name == name
        ).first()
        if not product:
            product = Product(
                store_id=store.id, name=name, description=description, sku=sku,
                brand=brand, category_name=category_name, price=price,
                compare_at_price=round(price * 1.15, 2), cost_price=round(price * 0.6, 2),
                stock_quantity=stock, low_stock_threshold=5, is_available=True,
                unit=unit, image_url=image_url,
            )
            db.add(product)
            db.flush()
            changed = True
        elif product.image_url != image_url or product.brand != brand:
            product.image_url = image_url
            product.brand = brand
            changed = True
        return product

    if grocery_store:
        ensure_product(
            grocery_store, "Amul Taaza Toned Milk 1L",
            "Amul Taaza homogenised toned milk in a 1 litre pack.",
            "AMUL-TAAZA-1L", "Dairy", 68.0, 40, "pack",
            "/images/products/amul-taaza-1l.jpg", "Amul",
        )
        ensure_product(
            grocery_store, "Amul Gold Full Cream Milk 1L Pouch",
            "Amul Gold full cream milk in a 1 litre pouch.",
            "AMUL-GOLD-1L", "Dairy", 76.0, 32, "pack",
            "/images/products/amul-gold-1l.jpg", "Amul",
        )
        ensure_product(
            grocery_store, "India Gate Super Basmati Rice 1kg",
            "India Gate Super basmati rice, 1 kilogram pack.",
            "IG-BASMATI-1KG", "Rice & Grains", 165.0, 28, "pack",
            "/images/products/basmati-rice-1kg.jpg", "India Gate",
        )
        ensure_product(
            grocery_store, "Aashirvaad Shudh Chakki Atta 5kg",
            "Aashirvaad Shudh whole wheat chakki atta, 5 kilogram pack.",
            "AASH-ATTA-5KG", "Flour & Atta", 245.0, 22, "pack",
            "/images/products/aashirvaad-atta-5kg.jpg", "Aashirvaad",
        )

    ensure_product(
        stationery_store, "Parker Jotter Originals Ballpoint Pen (Pack of 4)",
        "Parker Jotter Originals ballpoint pens, pack of four, item 2084405.",
        "PK-JOTTER-4", "Pens", 320.0, 30, "pack",
        "/images/products/parker-jotter-pens.jpg", "Parker",
    )
    ensure_product(
        electronics_store, "boAt Airdopes 141",
        "boAt Airdopes 141 true wireless earbuds with ENx technology.",
        "BOAT-AD141", "Audio", 1299.0, 18, "pcs",
        "/images/products/boat-airdopes-141.jpg", "boAt",
    )
    ensure_product(
        electronics_store, "Electric Kettle 1.5L",
        "Compact 1.5 litre electric kettle for home and office use.",
        "EL-KETTLE-15", "Appliances", 899.0, 14, "pcs",
        "/images/products/electric-kettle.jpg", None,
    )
    ensure_product(
        hardware_store, "STANLEY PowerLock Tape Rule 5m/16ft",
        "STANLEY PowerLock tape rule, 5 m / 16 ft, item STA-33-158.",
        "STA-33-158", "Measuring Tools", 425.0, 25, "pcs",
        "/images/products/stanley-tape-measure.jpg", "STANLEY",
    )
    ensure_product(
        beauty_store, "Lakmé Absolute Luminous Skin Tint - C100 Cool Ivory",
        "Lakmé Absolute Luminous Skin Tint foundation, C100 Cool Ivory.",
        "LAK-LUM-C100", "Foundation", 725.0, 16, "bottle",
        "/images/products/lakme-skin-tint.jpg", "Lakmé",
    )

    if changed:
        db.commit()
    _ensure_product_support(db)


def seed_database():
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()

    try:
        role_map = _ensure_roles(db)
        _backfill_user_roles(db, role_map)
        cat_map = _ensure_categories(db)
        _ensure_product_support(db)

        if not settings.SEED_DEMO_DATA:
            print("Demo seed disabled (SEED_DEMO_DATA is not true). Reference data ready.")
            return

        required = {
            "DEMO_ADMIN_PASSWORD": settings.DEMO_ADMIN_PASSWORD,
            "DEMO_SHOPKEEPER_PASSWORD": settings.DEMO_SHOPKEEPER_PASSWORD,
            "DEMO_CUSTOMER_PASSWORD": settings.DEMO_CUSTOMER_PASSWORD,
            "DEMO_STAGE4_PASSWORD": settings.DEMO_STAGE4_PASSWORD,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            print(f"Demo seed skipped; missing environment values: {', '.join(missing)}")
            return

        # Idempotency check
        if db.query(User).filter(User.email == "admin@bazaar.ai").first():
            print("Database already seeded. Stage 4 reference data refreshed; skipping demo rows.")
            _ensure_stage4_catalogue(db, role_map, cat_map)
            seed_stage4_pune_demo(db, role_map=role_map, category_map=cat_map)
            return

        print("Seeding Bazaar AI demo data...")

        # --- 1. Platform settings ---
        settings_data = [
            ("platform_name", "Bazaar AI", "Platform commercial name"),
            ("tagline", "One Marketplace. Every Local Business.", "Platform official tagline"),
            ("currency_symbol", "₹", "Default platform currency symbol"),
            ("payment_mode", "cash_on_delivery", "Stage 2 supports cash on delivery only; no payment gateway"),
        ]
        for key, val, desc in settings_data:
            db.add(PlatformSetting(key=key, value=val, description=desc))

        # --- 2. Users ---
        admin = User(
            email="admin@bazaar.ai",
            full_name="Platform Administrator",
            hashed_password=get_password_hash(settings.DEMO_ADMIN_PASSWORD),
            role="admin", role_id=role_map["admin"],
            phone="+91 98765 00001",
            is_active=True,
        )
        db.add(admin)

        shopkeeper_default = User(
            email="shopkeeper@bazaar.ai",
            full_name="Rajesh Sharma",
            hashed_password=get_password_hash(settings.DEMO_SHOPKEEPER_PASSWORD),
            role="shopkeeper", role_id=role_map["shopkeeper"],
            phone="+91 98765 00002",
            is_active=True,
        )
        db.add(shopkeeper_default)

        shopkeeper_grocery = User(
            email="grocery@bazaar.ai",
            full_name="Ananya Verma",
            hashed_password=get_password_hash(settings.DEMO_SHOPKEEPER_PASSWORD),
            role="shopkeeper", role_id=role_map["shopkeeper"],
            phone="+91 98765 00003",
            is_active=True,
        )
        db.add(shopkeeper_grocery)

        shopkeeper_medical = User(
            email="pharmacy@bazaar.ai",
            full_name="Dr. Vikram Patel",
            hashed_password=get_password_hash(settings.DEMO_SHOPKEEPER_PASSWORD),
            role="shopkeeper", role_id=role_map["shopkeeper"],
            phone="+91 98765 00004",
            is_active=True,
        )
        db.add(shopkeeper_medical)

        shopkeeper_cafe = User(
            email="cafe@bazaar.ai",
            full_name="Meera Sen",
            hashed_password=get_password_hash(settings.DEMO_SHOPKEEPER_PASSWORD),
            role="shopkeeper", role_id=role_map["shopkeeper"],
            phone="+91 98765 00005",
            is_active=True,
        )
        db.add(shopkeeper_cafe)

        shopkeeper_pending = User(
            email="pending.store@bazaar.ai",
            full_name="Karan Malhotra",
            hashed_password=get_password_hash(settings.DEMO_SHOPKEEPER_PASSWORD),
            role="shopkeeper", role_id=role_map["shopkeeper"],
            phone="+91 98765 00006",
            is_active=True,
        )
        db.add(shopkeeper_pending)

        customer = User(
            email="customer@bazaar.ai",
            full_name="Aarav Mehta",
            hashed_password=get_password_hash(settings.DEMO_CUSTOMER_PASSWORD),
            role="customer", role_id=role_map["customer"],
            phone="+91 98765 11111",
            is_active=True,
        )
        db.add(customer)

        customer2 = User(
            email="priya@example.com",
            full_name="Priya Nair",
            hashed_password=get_password_hash(settings.DEMO_CUSTOMER_PASSWORD),
            role="customer", role_id=role_map["customer"],
            phone="+91 98765 22222",
            is_active=True,
        )
        db.add(customer2)

        customer3 = User(
            email="abhinav@bazaar.ai",
            full_name="Abhinav Sharma",
            hashed_password=get_password_hash(settings.DEMO_CUSTOMER_PASSWORD),
            role="customer", role_id=role_map["customer"],
            phone="+91 98765 33333",
            is_active=True,
        )
        db.add(customer3)

        customer4 = User(
            email="neha@example.com",
            full_name="Neha Singh",
            hashed_password=get_password_hash(settings.DEMO_CUSTOMER_PASSWORD),
            role="customer", role_id=role_map["customer"],
            phone="+91 98765 44444",
            is_active=True,
        )
        db.add(customer4)

        db.commit()

        db.add(
            Address(
                user_id=customer.id,
                label="home",
                line1="Flat 402, Sunset Heights",
                line2="12th Main Road, Indiranagar",
                city="Bengaluru",
                state="Karnataka",
                pincode="560038",
                country="India",
                phone=customer.phone,
                is_default=True,
            )
        )
        db.commit()

        # --- 3. Eight business categories (reference data seeded above) ---
        cat_map = _ensure_categories(db)

        # --- 4. Stores across categories ---
        store_clothing = Store(
            latitude=12.9716, longitude=77.5946, rating=4.7,
            shopkeeper_id=shopkeeper_default.id, category_id=cat_map["clothing"],
            name="Apex Threads & Co.",
            description="Contemporary urban fashion, premium cotton shirts, relaxed denim, and bespoke casual wear.",
            address="42 Commercial Boulevard, Indiranagar", city="Bengaluru", state="Karnataka",
            pincode="560038", phone="+91 98765 00002", email="contact@apexthreads.com",
            banner_url="/images/shops/clothing-shop.jpg",
            logo_url=None,
            is_verified=True, verification_status="approved",
            opens_at="10:00 AM", closes_at="09:30 PM",
            delivery_enabled=True, pickup_enabled=True,
            min_order_amount=299.0, delivery_fee=40.0,
        )
        db.add(store_clothing)

        store_grocery = Store(
            latitude=12.9760, longitude=77.5927, rating=4.8,
            shopkeeper_id=shopkeeper_grocery.id, category_id=cat_map["grocery"],
            name="FreshRoot Organics",
            description="Locally harvested crisp vegetables, hand-picked fruits, organic grains, and dairy farm goodness.",
            address="15 Green Valley Road, Koramangala", city="Bengaluru", state="Karnataka",
            pincode="560034", phone="+91 98765 00003", email="care@freshroot.in",
            banner_url="/images/shops/grocery-shop.jpg",
            logo_url=None,
            is_verified=True, verification_status="approved",
            opens_at="07:00 AM", closes_at="10:00 PM",
            delivery_enabled=True, pickup_enabled=True,
            min_order_amount=150.0, delivery_fee=25.0,
        )
        db.add(store_grocery)

        store_medical = Store(
            latitude=12.9711, longitude=77.6325, rating=4.9,
            shopkeeper_id=shopkeeper_medical.id, category_id=cat_map["medical"],
            name="Curie Health & Pharmacy",
            description="Licensed 24/7 community pharmacy, essential OTC healthcare, baby products, and diagnostic supplies.",
            address="88 Metro Station Road, Jayanagar", city="Bengaluru", state="Karnataka",
            pincode="560041", phone="+91 98765 00004", email="help@curiehealth.com",
            banner_url="/images/shops/medical-shop.jpg",
            logo_url=None,
            is_verified=True, verification_status="approved",
            opens_at="08:00 AM", closes_at="11:00 PM",
            delivery_enabled=True, pickup_enabled=True,
            min_order_amount=100.0, delivery_fee=20.0,
        )
        db.add(store_medical)

        store_cafe = Store(
            latitude=12.9716, longitude=77.6601, rating=4.6,
            shopkeeper_id=shopkeeper_cafe.id, category_id=cat_map["restaurants"],
            name="Café Artisan & Bistro",
            description="Specialty pour-overs, sourdough tartines, flaky French croissants, and artisanal brunch favorites.",
            address="102 Lakeview Promenade, HSR Layout", city="Bengaluru", state="Karnataka",
            pincode="560102", phone="+91 98765 00005", email="hello@artisanbistro.com",
            banner_url="/images/shops/cafe-shop.jpg",
            logo_url=None,
            is_verified=True, verification_status="approved",
            opens_at="08:30 AM", closes_at="10:30 PM",
            delivery_enabled=True, pickup_enabled=True,
            min_order_amount=200.0, delivery_fee=35.0,
        )
        db.add(store_cafe)

        store_pending = Store(
            shopkeeper_id=shopkeeper_pending.id, category_id=cat_map["restaurants"],
            name="QuickBite Express",
            description="Woodfired fast-casual pizzas, loaded burgers, craft sodas, and spicy wings.",
            address="77 Tech Park Road, Whitefield", city="Bengaluru", state="Karnataka",
            pincode="560066", phone="+91 98765 00006", email="orders@quickbite.in",
            banner_url="/images/shops/restaurant-shop.jpg",
            logo_url=None,
            is_verified=False, verification_status="pending",
            opens_at="11:00 AM", closes_at="11:00 PM",
            delivery_enabled=True, pickup_enabled=True,
            min_order_amount=150.0, delivery_fee=30.0,
        )
        db.add(store_pending)

        db.commit()

        # --- 5. Products for each approved store ---
        clothing_products = [
            Product(
                store_id=store_clothing.id, name="Oxford Crisp White Shirt",
                description="100% combed breathable cotton with subtle pearl buttons. Modern tailored fit.",
                sku="APX-SH-01", category_name="Shirts", price=1299.0,
                compare_at_price=1699.0, cost_price=650.0, stock_quantity=24,
                low_stock_threshold=5, is_available=True, unit="pcs",
                image_url="/images/products/oxford-shirt.jpg",
            ),
            Product(
                store_id=store_clothing.id, name="Selvedge Relaxed Indigo Jeans",
                description="Heavyweight 13oz comfort-stretch denim with classic copper rivets.",
                sku="APX-JN-02", category_name="Denim", price=2199.0,
                compare_at_price=2799.0, cost_price=1100.0, stock_quantity=18,
                low_stock_threshold=6, is_available=True, unit="pcs",
                image_url="/images/products/denim-jeans.jpg",
            ),
            Product(
                store_id=store_clothing.id, name="Supima Crewneck T-Shirt - Sage Green",
                description="Feather-soft Peruvian Supima cotton with ribbed collar and reinforced seams.",
                sku="APX-TS-03", category_name="T-Shirts", price=699.0,
                compare_at_price=899.0, cost_price=300.0, stock_quantity=3,
                low_stock_threshold=5, is_available=True, unit="pcs",
                image_url="/images/products/supima-tshirt.jpg",
            ),
            Product(
                store_id=store_clothing.id, name="Merino Wool Knitted Cardigan",
                description="Ultra-fine Italian Merino knitwear for year-round effortless layering.",
                sku="APX-CD-04", category_name="Knitwear", price=3499.0,
                compare_at_price=4299.0, cost_price=1800.0, stock_quantity=2,
                low_stock_threshold=4, is_available=True, unit="pcs",
                image_url="/images/products/merino-cardigan.jpg",
            ),
        ]
        db.add_all(clothing_products)

        grocery_products = [
            Product(
                store_id=store_grocery.id, name="Farm Fresh Organic Avocado (Pack of 2)",
                description="Creamy Hass avocados ripened naturally on local certified organic orchards.",
                sku="FRO-AV-01", category_name="Fresh Fruits", price=180.0,
                compare_at_price=220.0, cost_price=110.0, stock_quantity=45,
                low_stock_threshold=10, is_available=True, unit="pack",
                image_url="/images/products/organic-avocado.jpg",
            ),
            Product(
                store_id=store_grocery.id, name="Desi A2 Cow Milk (1 Litre Glass Bottle)",
                description="Pure unpasteurized, non-homogenized A2 whole milk sourced every morning.",
                sku="FRO-MK-02", category_name="Dairy", price=85.0,
                compare_at_price=95.0, cost_price=60.0, stock_quantity=30,
                low_stock_threshold=8, is_available=True, unit="bottle",
                image_url="/images/products/desi-a2-milk.jpg",
            ),
            Product(
                store_id=store_grocery.id, name="Organic Cold-Pressed Mustard Oil (1L)",
                description="Traditional wooden kolhu pressed kachi ghani mustard oil for authentic flavor.",
                sku="FRO-OL-03", category_name="Pantry Oils", price=240.0,
                compare_at_price=280.0, cost_price=170.0, stock_quantity=4,
                low_stock_threshold=5, is_available=True, unit="bottle",
                image_url="/images/products/mustard-oil.jpg",
            ),
            Product(
                store_id=store_grocery.id, name="Himalayan Pink Rock Salt (1kg Pouch)",
                description="Hand-mined unrefined mineral-rich crystals packed with essential electrolytes.",
                sku="FRO-ST-04", category_name="Spices & Seasoning", price=95.0,
                compare_at_price=120.0, cost_price=50.0, stock_quantity=50,
                low_stock_threshold=10, is_available=True, unit="pack",
                image_url="/images/products/pink-salt.jpg",
            ),
        ]
        db.add_all(grocery_products)

        medical_products = [
            Product(
                store_id=store_medical.id, name="Infrared Digital Non-Contact Thermometer",
                description="Clinical accuracy 1-second temperature readout with backlit fever alert display.",
                sku="CUR-TH-01", category_name="Medical Devices", price=899.0,
                compare_at_price=1199.0, cost_price=550.0, stock_quantity=15,
                low_stock_threshold=4, is_available=True, unit="pcs",
                image_url="/images/products/digital-thermometer.jpg",
            ),
            Product(
                store_id=store_medical.id, name="Vitamin C + Zinc Effervescent Immunity Tablets (20 tabs)",
                description="Refreshing orange effervescent tablets providing 1000mg natural Vitamin C.",
                sku="CUR-VT-02", category_name="Supplements", price=275.0,
                compare_at_price=350.0, cost_price=160.0, stock_quantity=2,
                low_stock_threshold=5, is_available=True, unit="tube",
                image_url="/images/products/vitamin-tablets.jpg",
            ),
            Product(
                store_id=store_medical.id, name="Surgical First Aid Kit (45 Essential Pieces)",
                description="Comprehensive travel & home first aid box with antiseptic swabs, bandages, and burn cream.",
                sku="CUR-FA-03", category_name="First Aid", price=450.0,
                compare_at_price=550.0, cost_price=280.0, stock_quantity=12,
                low_stock_threshold=3, is_available=True, unit="box",
                image_url="/images/products/first-aid-kit.jpg",
            ),
        ]
        db.add_all(medical_products)

        cafe_products = [
            Product(
                store_id=store_cafe.id, name="Caramel Cold Brew Float",
                description="18-hour steeped single-origin Arabica cold brew topped with Madagascar vanilla gelato.",
                sku="ART-CB-01", category_name="Cold Beverages", price=240.0,
                compare_at_price=260.0, cost_price=90.0, stock_quantity=40,
                low_stock_threshold=10, is_available=True, unit="cup",
                image_url="/images/products/cold-brew.jpg",
            ),
            Product(
                store_id=store_cafe.id, name="Sourdough Avocado & Poached Egg Toast",
                description="Toasted country sourdough topped with spiced guacamole, free-range poached egg, and pumpkin seeds.",
                sku="ART-TO-02", category_name="Brunch Dishes", price=320.0,
                compare_at_price=350.0, cost_price=120.0, stock_quantity=25,
                low_stock_threshold=5, is_available=True, unit="plate",
                image_url="/images/products/avocado-toast.jpg",
            ),
            Product(
                store_id=store_cafe.id, name="Almond Croissant & Dark Chocolate Swirl",
                description="Double-baked buttery French pastry filled with frangipane cream and toasted almond flakes.",
                sku="ART-CR-03", category_name="Pastries", price=190.0,
                compare_at_price=210.0, cost_price=75.0, stock_quantity=18,
                low_stock_threshold=5, is_available=True, unit="pcs",
                image_url="/images/products/almond-croissant.jpg",
            ),
        ]
        db.add_all(cafe_products)

        db.commit()
        _ensure_stage4_catalogue(db, role_map, cat_map)

        # --- 5b. Sample grocery-store order history (BI & demand-forecast demo) ---
        def _grocery_order(order_number, cust, status, subtotal, items, created_at):
            order = Order(
                order_number=order_number, customer_id=cust.id, store_id=store_grocery.id,
                subtotal=subtotal, delivery_fee=0.0, total_amount=subtotal,
                status=status, order_type="pickup",
                payment_method="cash_on_delivery", payment_status="pending",
                created_at=created_at,
            )
            db.add(order)
            db.flush()
            for prod, qty in items:
                db.add(OrderItem(
                    order_id=order.id, product_id=prod.id, product_name=prod.name,
                    unit_price=prod.price, quantity=qty,
                    total_price=round(prod.price * qty, 2), unit=prod.unit or "item",
                ))
            return order

        _grocery_order(
            "ORD-1110-D11", customer3, "delivered", 360.0,
            [(grocery_products[0], 2), (grocery_products[1], 2)],
            datetime(2026, 11, 14, 10, 30),
        )
        _grocery_order(
            "ORD-1113-D22", customer2, "delivered", 370.0,
            [(grocery_products[0], 1), (grocery_products[3], 2)],
            datetime(2026, 11, 16, 9, 45),
        )
        _grocery_order(
            "ORD-1118-D33", customer, "delivered", 410.0,
            [(grocery_products[1], 2), (grocery_products[2], 1)],
            datetime(2026, 11, 17, 11, 15),
        )
        _grocery_order(
            "ORD-1119-D44", customer3, "placed", 185.0,
            [(grocery_products[0], 1), (grocery_products[1], 1)],
            datetime(2026, 11, 18, 7, 0),
        )
        db.commit()

        # --- 6. Sample orders ---
        sample_order1 = Order(
            order_number="ORD-1120-A109", customer_id=customer.id, store_id=store_clothing.id,
            subtotal=1998.0, delivery_fee=40.0, discount=0.0, total_amount=2038.0,
            status="delivered", order_type="delivery",
            payment_method="cash_on_delivery", payment_status="completed",
            payment_ref=None,
            delivery_address="Flat 402, Sunset Heights, 12th Main Road, Indiranagar, Bengaluru - 560038",
            customer_notes="Please ring bell twice upon arrival.",
            shopkeeper_notes="Dispatched with thermal seal packaging.",
        )
        db.add(sample_order1)
        db.flush()
        db.add(OrderItem(
            order_id=sample_order1.id, product_id=clothing_products[0].id,
            product_name=clothing_products[0].name, unit_price=clothing_products[0].price,
            quantity=1, total_price=clothing_products[0].price, unit="pcs",
        ))
        db.add(OrderItem(
            order_id=sample_order1.id, product_id=clothing_products[2].id,
            product_name=clothing_products[2].name, unit_price=clothing_products[2].price,
            quantity=1, total_price=clothing_products[2].price, unit="pcs",
        ))

        sample_order2 = Order(
            order_number="ORD-1121-B441", customer_id=customer2.id, store_id=store_clothing.id,
            subtotal=2199.0, delivery_fee=0.0, discount=0.0, total_amount=2199.0,
            status="preparing", order_type="pickup",
            payment_method="cash_on_delivery", payment_status="pending",
            delivery_address="Store Pickup Counter",
            customer_notes="Will pick up around 6 PM.",
            shopkeeper_notes="Item ironed and packed in garment bag.",
        )
        db.add(sample_order2)
        db.flush()
        db.add(OrderItem(
            order_id=sample_order2.id, product_id=clothing_products[1].id,
            product_name=clothing_products[1].name, unit_price=clothing_products[1].price,
            quantity=1, total_price=clothing_products[1].price, unit="pcs",
        ))

        # --- 7. Suppliers ---
        db.add_all([
            Supplier(
                store_id=store_clothing.id, name="Vardhman Cotton Mills Ltd",
                contact_person="Ramesh Singhania", phone="+91 98111 23456",
                email="sales@vardhmanmills.com",
                address="Ludhiana Industrial Area Phase 2, Punjab",
                products_supplied="100% Giza & Supima cotton fabrics, shirt canvas, yarn",
            ),
            Supplier(
                store_id=store_clothing.id, name="Indigo Craft Denims",
                contact_person="Alok Tandon", phone="+91 98222 34567",
                email="orders@indigocraft.in",
                address="Ahmedabad Textile Hub, Gujarat",
                products_supplied="12oz and 14oz ring-spun raw denim rolls",
            ),
        ])

        # --- 8. Sample complaint ---
        db.add(Complaint(
            customer_id=customer.id, order_id=sample_order1.id, store_id=store_clothing.id,
            title="Slight delay in delivery arrival time",
            description="The delivery executive was delayed by 25 minutes due to heavy rain. Please provide updated tracking for bad weather.",
            category="delivery_delay", status="resolved",
            resolution_notes="Contacted customer, refunded the ₹40 delivery fee as store credit, and updated weather advisory notice.",
        ))

        # --- 9. Store offers ---
        db.add_all([
            StoreOffer(
                store_id=store_clothing.id, title="Premium Cotton Days",
                description="20% off selected cotton shirts and tees this weekend.",
                discount_percent=20.0, product_id=None, is_active=True,
            ),
            StoreOffer(
                store_id=store_grocery.id, title="Morning Produce Basket",
                description="Grab a basket of fresh fruits & veggies and save 15%.",
                discount_percent=15.0, product_id=grocery_products[0].id, is_active=True,
            ),
            StoreOffer(
                store_id=store_cafe.id, title="Brunch Happy Hour",
                description="10% off brunch plates on weekends.",
                discount_percent=10.0, product_id=None, is_active=True,
            ),
        ])

        # --- 10. Store reviews ---
        for store, ratings in [
            (store_clothing, [(4.8, "Great shirts, fast delivery.", customer.id),
                              (5.0, "Love the new cotton collection!", customer2.id),
                              (4.5, "Good service overall.", None)]),
            (store_grocery, [(4.9, "Fresh produce, friendly staff.", customer3.id),
                             (4.7, "Reliable daily deliveries.", customer2.id),
                             (4.6, "Good prices, friendly shopkeepers.", None)]),
            (store_medical, [(5.0, "Honest recommendations, licensed staff.", customer.id),
                             (4.8, "Quick pickup service.", None),
                             (4.9, "Emergency items always in stock.", customer2.id)]),
            (store_cafe, [(4.7, "Amazing coffee, friendly baristas.", customer.id),
                          (4.6, "Cozy place, good brunch menu.", customer3.id),
                          (4.8, "Management is responsive and helpful.", None)]),
        ]:
            for rating, comment, cust_id in ratings:
                db.add(StoreReview(store_id=store.id, customer_id=cust_id, rating=rating, comment=comment))

        db.commit()
        _ensure_product_support(db)
        seed_stage4_pune_demo(db, role_map=role_map, category_map=cat_map)
        print("Bazaar AI demo data seeded: users, shops, products, inventory, images, addresses, orders and reviews.")

    except Exception as exc:
        db.rollback()
        print(f"Error seeding database: {exc}")
        raise exc
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
