"""My Lists service: CRUD, items, AI suggestions, price estimation, store
discovery, templates, duplicate, cross-store comparison, add-to-cart."""

import difflib
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.models import (
    CustomerShoppingList,
    CustomerShoppingListItem,
    Product,
    Store,
    User,
)
from app.schemas.schemas import (
    ShoppingListItemOut,
    ShoppingListOut,
    ShoppingListEstimateOut,
    NearbyStoresForListResponse,
)
from app.services.ai_service import ai_service

STARTER_CATEGORIES = [
    "Dairy", "Bakery", "Fruits & Vegetables", "Staples & Dry", "Snacks",
    "Beverages", "Household", "Pantry & Condiments",
    "Clothing", "Stationery", "Electronics", "Beauty & Cosmetics",
    "Health & Pharmacy", "Travel & Tours",
]


def _item_out(item: CustomerShoppingListItem, product: Optional[Product] = None) -> ShoppingListItemOut:
    product = product or item.product
    return ShoppingListItemOut(
        id=item.id,
        product_id=item.product_id,
        name=item.name,
        quantity=item.quantity,
        checked=item.checked,
        notes=item.notes,
        product_name=product.name if product else None,
        unit=product.unit if product else None,
        price=product.price if product else None,
        stock_quantity=product.stock_quantity if product else None,
        is_available=(product.is_available and product.stock_quantity > 0) if product else True,
    )


def get_lists(db: Session, customer_id: int) -> List[CustomerShoppingList]:
    return (
        db.query(CustomerShoppingList)
        .filter(CustomerShoppingList.customer_id == customer_id)
        .order_by(CustomerShoppingList.updated_at.desc(), CustomerShoppingList.id.desc())
        .all()
    )


def _list_out(lst: CustomerShoppingList) -> ShoppingListOut:
    return ShoppingListOut(
        id=lst.id,
        name=lst.name,
        category=lst.category,
        favorite=bool(lst.favorite),
        created_at=lst.created_at,
        updated_at=lst.updated_at,
        item_count=len(lst.items),
        items=[_item_out(i) for i in sorted(lst.items, key=lambda x: (x.checked, x.id))],
    )


def get_list(db: Session, list_id: int, customer_id: int) -> CustomerShoppingList:
    lst = db.query(CustomerShoppingList).filter(
        CustomerShoppingList.id == list_id,
        CustomerShoppingList.customer_id == customer_id,
    ).first()
    if not lst:
        raise HTTPException(status_code=404, detail="Shopping list not found")
    return lst


def create_list(db: Session, customer_id: int, name: str, category: Optional[str], favorite: bool) -> ShoppingListOut:
    if category is not None and category not in STARTER_CATEGORIES:
        category = category.strip() or None
    lst = CustomerShoppingList(
        customer_id=customer_id, name=name, category=category, favorite=favorite
    )
    db.add(lst)
    db.commit()
    db.refresh(lst)
    return _list_out(lst)


def update_list(db: Session, list_id: int, customer_id: int, **fields) -> ShoppingListOut:
    lst = get_list(db, list_id, customer_id)
    for k, v in fields.items():
        setattr(lst, k, v)
    db.commit()
    db.refresh(lst)
    return _list_out(lst)


def delete_list(db: Session, list_id: int, customer_id: int) -> None:
    lst = get_list(db, list_id, customer_id)
    db.delete(lst)
    db.commit()


def _find_product_by_name(db: Session, name: str) -> Optional[Product]:
    """Best fuzzy match of a product across approved stores' catalogues."""
    needle = (name or "").strip().lower()
    if not needle:
        return None
    candidates = db.query(Product).filter(Product.is_available == True).all()
    approved = {s.id for s in db.query(Store).filter(
        Store.is_verified == True, Store.verification_status == "approved"
    ).all()}
    best, best_score = None, 0.0
    for p in candidates:
        if p.store_id not in approved:
            continue
        score = difflib.SequenceMatcher(None, needle, p.name.lower()).ratio()
        if score > best_score:
            best, best_score = p, score
    if best and best_score >= 0.55:
        return best
    return None


def add_item(db: Session, list_id: int, customer_id: int, item_in) -> ShoppingListItemOut:
    lst = get_list(db, list_id, customer_id)
    product = None
    name = (item_in.name or "").strip()
    if item_in.product_id:
        product = db.query(Product).filter(Product.id == item_in.product_id).first()
        if product is None:
            raise HTTPException(status_code=404, detail="Product not found.")
        name = name or product.name
    elif name:
        product = _find_product_by_name(db, name)
        if product:
            name = product.name
    if not name:
        raise HTTPException(status_code=400, detail="Provide a product name or a valid product_id.")
    item = CustomerShoppingListItem(
        list_id=lst.id,
        product_id=product.id if product else None,
        name=name,
        quantity=item_in.quantity,
        checked=item_in.checked,
        notes=item_in.notes,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _item_out(item)


def update_item(db: Session, list_id: int, customer_id: int, item_id: int, update) -> ShoppingListItemOut:
    item = _get_item(db, list_id, customer_id, item_id)
    for k, v in update.model_dump(exclude_none=True).items():
        setattr(item, k, v)
    db.commit()
    db.refresh(item)
    return _item_out(item)


def delete_item(db: Session, list_id: int, customer_id: int, item_id: int) -> None:
    item = _get_item(db, list_id, customer_id, item_id)
    db.delete(item)
    db.commit()


def toggle_item(db: Session, list_id: int, customer_id: int, item_id: int) -> ShoppingListItemOut:
    item = _get_item(db, list_id, customer_id, item_id)
    item.checked = not item.checked
    db.commit()
    db.refresh(item)
    return _item_out(item)


def _get_item(db: Session, list_id: int, customer_id: int, item_id: int) -> CustomerShoppingListItem:
    lst = get_list(db, list_id, customer_id)
    item = db.query(CustomerShoppingListItem).filter(
        CustomerShoppingListItem.id == item_id,
        CustomerShoppingListItem.list_id == lst.id,
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item


def _price_info_for_product(db: Session, product: Optional[Product], fallback_name: Optional[str] = None):
    if product:
        return {
            "price": product.price,
            "stock_quantity": product.stock_quantity,
            "is_available": product.is_available and product.stock_quantity > 0,
            "store_name": None,
        }
    name = (fallback_name or "").strip()
    if not name:
        return {"price": 0.0, "stock_quantity": 0, "is_available": False, "store_name": None}
    cmp = ai_service.get_price_comparison(db, name, quantity=1)
    best = cmp.get("best_option")
    if best:
        return {
            "price": best["price"],
            "stock_quantity": best["stock_quantity"],
            "is_available": best["is_available"],
            "store_name": best["store_name"],
        }
    return {"price": 0.0, "stock_quantity": 0, "is_available": False, "store_name": None}


def estimate_total(db: Session, list_id: int, customer_id: int) -> ShoppingListEstimateOut:
    lst = get_list(db, list_id, customer_id)
    items_out, total = [], 0.0
    checked_total = 0.0
    for item in sorted(lst.items, key=lambda x: (x.checked, x.id)):
        info = _price_info_for_product(db, item.product, fallback_name=item.name)
        line = float(info["price"] or 0) * int(item.quantity or 1)
        items_out.append(
            {
                "id": item.id,
                "name": item.name,
                "product_id": item.product_id,
                "quantity": item.quantity,
                "checked": item.checked,
                "price": round(info["price"] or 0.0, 2),
                "estimated_total": round(line, 2),
                "in_stock": bool(info["is_available"]),
                "stock_quantity": info["stock_quantity"],
                "store_name": info["store_name"],
            }
        )
        total += line
        if item.checked:
            checked_total += line
    return ShoppingListEstimateOut(
        list_id=lst.id, total=round(total, 2), checked_total=round(checked_total, 2),
        all_total=round(total, 2), items=items_out,
    )


def ai_suggestions(db: Session, query_text: str):
    result = ai_service.generate_shopping_list(db, query_text)
    suggestions = []
    for s in result.get("items", []):
        suggestions.append(
            {
                "name": s.get("name"),
                "quantity": s.get("quantity", 1),
                "unit": s.get("unit", "item"),
                "category": s.get("category"),
            }
        )
    return suggestions


def find_nearby_stores(db: Session, latitude: float, longitude: float,
                       radius_km: float = 50.0) -> NearbyStoresForListResponse:
    stores = ai_service.get_nearby_stores(db, latitude, longitude, radius_km=radius_km, sort_by="distance")
    items = []
    for entry in stores:
        s = entry["store"]
        items.append(
            {
                "store_id": s.id,
                "name": s.name,
                "city": s.city,
                "address": s.address,
                "distance_km": round(entry["distance_km"], 2),
                "is_open": entry["is_open"],
                "min_order_amount": s.min_order_amount,
                "delivery_enabled": s.delivery_enabled,
                "pickup_enabled": s.pickup_enabled,
                "average_rating": s.rating,
            }
        )
    return NearbyStoresForListResponse(
        latitude=latitude, longitude=longitude, radius_km=radius_km,
        total=len(items), stores=items,
    )


def add_list_to_cart(db: Session, user: User, list_id: int, store_id: int,
                     order_type: str = "pickup",
                     payment_method: str = "cash_on_delivery"):
    """Checkout: place a real order from checked items that belong to one store."""
    from app.routers.orders import place_order
    from app.schemas.schemas import OrderCreate, OrderItemCreate

    lst = get_list(db, list_id, user.id)
    selected = [
        i for i in lst.items
        if i.checked and i.product_id and i.product and i.product.store_id == store_id
    ]
    if not selected:
        raise HTTPException(
            status_code=400,
            detail="No checked items from this store. Check at least one item linked to the selected store.",
        )

    order_in = OrderCreate(
        store_id=store_id,
        items=[OrderItemCreate(product_id=i.product_id, quantity=i.quantity) for i in selected],
        order_type=order_type,
        payment_method=payment_method,
    )
    order = place_order(order_in=order_in, db=db, current_user=user)
    if isinstance(order, dict):
        return {"order_id": order.get("id"), "order_number": order.get("order_number"),
                "total": order.get("total_amount"), "status": order.get("status"),
                "message": "Order placed successfully."}
    return {"order_id": order.id, "order_number": order.order_number,
            "total": order.total_amount, "status": order.status,
            "message": "Order placed successfully."}


# ---------------- Templates, duplicate, compare ----------------

LIST_TEMPLATES = [
    {
        "key": "monthly_grocery", "name": "Monthly Grocery", "category": "Staples & Dry",
        "description": "A month of staples — rice, atta, dal, oil, sugar, salt, tea and milk.",
        "items": [
            ("Basmati Rice 5kg", 1, "Staples & Grains"),
            ("Whole Wheat Atta 10kg", 1, "Staples & Grains"),
            ("Toor Dal 1kg", 2, "Staples & Grains"),
            ("Sunflower Oil 1L", 2, "Oils & Ghee"),
            ("Pure Sugar 1kg", 2, "Sugar & Salt"),
            ("Iodised Salt 1kg", 1, "Sugar & Salt"),
            ("Tea 500g", 1, "Tea & Coffee"),
            ("Toned Milk 1L", 4, "Dairy"),
            ("Biscuits 800g", 1, "Bakery"),
            ("Detergent 1kg", 1, "Household"),
        ],
    },
    {
        "key": "weekly_essentials", "name": "Weekly Essentials", "category": "Dairy",
        "description": "Fresh weekly top-up: milk, curd, bread, produce and snacks.",
        "items": [
            ("Toned Milk 1L", 3, "Dairy"),
            ("Curd 400g", 2, "Dairy"),
            ("Brown Bread 400g", 2, "Bakery"),
            ("Tomatoes 1kg", 1, "Fresh Produce"),
            ("Onion 1kg", 1, "Fresh Produce"),
            ("Potato 1kg", 1, "Fresh Produce"),
            ("Banana 6pcs", 1, "Fresh Produce"),
            ("Snacks 200g", 1, "Snacks & Namkeen"),
        ],
    },
    {
        "key": "festival_shopping", "name": "Festival Shopping", "category": "Pantry & Condiments",
        "description": "Sweets, ghee and treats for festive occasions.",
        "items": [
            ("Pure Ghee 1L", 1, "Oils & Ghee"),
            ("Pure Sugar 1kg", 2, "Sugar & Salt"),
            ("Jaggery Block 1kg", 1, "Sugar & Salt"),
            ("Sweets 250g", 2, "Snacks & Namkeen"),
            ("Cheese Slices 200g", 1, "Dairy"),
            ("Fruit Juice 1L", 2, "Beverages"),
            ("Cookies 75g", 3, "Bakery"),
        ],
    },
    {
        "key": "household_supplies", "name": "Household Supplies", "category": "Household",
        "description": "Cleaning and home-care essentials for the month.",
        "items": [
            ("Laundry Detergent 2kg", 1, "Household"),
            ("Dishwash Bar 200g", 3, "Household"),
            ("Floor Cleaner 1L", 1, "Household"),
            ("Toilet Cleaner 1L", 1, "Household"),
            ("Scrub Pad", 2, "Household"),
            ("Mosquito Refill 45ml", 2, "Household"),
            ("Glass Cleaner 500ml", 1, "Household"),
        ],
    },
    {
        "key": "personal_care", "name": "Personal Care", "category": "Personal Care",
        "description": "Bath, hair and daily grooming essentials.",
        "items": [
            ("Bathing Soap 125g", 3, "Personal Care"),
            ("Shampoo 650ml", 1, "Personal Care"),
            ("Toothpaste 200g", 1, "Personal Care"),
            ("Face Wash 150ml", 1, "Personal Care"),
            ("Body Lotion 400ml", 1, "Personal Care"),
            ("Razor", 1, "Personal Care"),
        ],
    },
]


def get_templates() -> List[dict]:
    return [
        {
            "key": t["key"], "name": t["name"], "description": t["description"],
            "category": t["category"],
            "items": [{"name": n, "quantity": q, "category": _c} for (n, q, _c) in t["items"]],
        }
        for t in LIST_TEMPLATES
    ]


def create_list_with_items(db: Session, customer_id: int, name: str, category: Optional[str],
                           items: List[tuple]) -> CustomerShoppingList:
    """Create a list + add items matched to real catalogue products (name-based)."""
    lst = CustomerShoppingList(customer_id=customer_id, name=name, category=category)
    db.add(lst)
    db.commit()
    db.refresh(lst)
    for (pname, qty) in items:
        product = _find_product_by_name(db, pname)
        db.add(CustomerShoppingListItem(
            list_id=lst.id, product_id=product.id if product else None,
            name=product.name if product else pname, quantity=qty,
        ))
    db.commit()
    db.refresh(lst)
    return lst


def create_from_template(db: Session, customer_id: int, template_key: str,
                         custom_name: Optional[str] = None) -> ShoppingListOut:
    tpl = next((t for t in LIST_TEMPLATES if t["key"] == template_key), None)
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    lst = create_list_with_items(db, customer_id, custom_name or tpl["name"], tpl["category"],
                                 [(n, q) for (n, q, _c) in tpl["items"]])
    db.refresh(lst)
    return _list_out(lst)


def duplicate_list(db: Session, list_id: int, customer_id: int) -> ShoppingListOut:
    src = get_list(db, list_id, customer_id)
    copy = CustomerShoppingList(
        customer_id=customer_id,
        name=f"{src.name} (copy)",
        category=src.category,
        favorite=False,
    )
    db.add(copy)
    db.commit()
    db.refresh(copy)
    for item in src.items:
        db.add(CustomerShoppingListItem(
            list_id=copy.id, product_id=item.product_id, name=item.name,
            quantity=item.quantity, checked=False, notes=item.notes,
        ))
    db.commit()
    db.refresh(copy)
    return _list_out(copy)


def compare_list_prices(db: Session, list_id: int, customer_id: int) -> dict:
    """Compare every list item across approved stores using live prices."""
    lst = get_list(db, list_id, customer_id)
    items_out = []
    store_totals: dict = {}
    for item in lst.items:
        cmp = ai_service.get_price_comparison(db, item.name, quantity=item.quantity)
        options = cmp.get("stores", [])[:5]
        items_out.append(
            {
                "id": item.id, "name": item.name, "quantity": item.quantity,
                "checked": item.checked,
                "options": [
                    {"store_id": o["store_id"], "store_name": o["store_name"],
                     "price": o["price"], "total": o["total"],
                     "stock_quantity": o["stock_quantity"]}
                    for o in options
                ],
                "best_option": cmp.get("best_option"),
            }
        )
        for o in options:
            agg = store_totals.setdefault(o["store_id"], {
                "store_name": o["store_name"], "total": 0.0, "covered": 0})
            agg["total"] += o["total"]
            agg["covered"] += 1
    ranked = sorted(store_totals.items(), key=lambda kv: (-kv[1]["covered"], kv[1]["total"]))
    best_id, best = (ranked[0] if ranked else (None, None))
    return {
        "list_id": lst.id,
        "items": items_out,
        "best_store_id": best_id,
        "best_store_name": best["store_name"] if best else None,
        "best_total": round(best["total"], 2) if best else None,
        "note": "Prices from live catalogues of approved stores.",
    }
