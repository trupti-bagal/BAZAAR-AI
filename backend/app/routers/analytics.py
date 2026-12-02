"""Analytics router: shopkeeper and admin dashboards."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_role
from app.models.models import Store, Order, Product, User, Complaint, Category

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/shopkeeper")
def get_shopkeeper_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Shopkeeper dashboard analytics for their store."""
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        return {
            "has_store": False,
            "total_sales": 0.0,
            "today_sales": 0.0,
            "total_orders": 0,
            "active_orders": 0,
            "total_products": 0,
            "low_stock_count": 0,
            "recent_orders": [],
            "customers_count": 0,
        }

    # Order.created_at is stored as a naive local datetime; use a naive
    # boundary so SQLite and PostgreSQL comparisons cannot raise TypeError.
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    orders = db.query(Order).filter(Order.store_id == store.id).all()
    total_sales = sum(o.total_amount for o in orders if o.status not in ["cancelled", "rejected"])
    today_sales = sum(
        o.total_amount
        for o in orders
        if o.created_at >= today_start and o.status not in ["cancelled", "rejected"]
    )

    active_orders_count = sum(
        1 for o in orders if o.status in ["placed", "confirmed", "preparing", "ready", "out_for_delivery"]
    )

    products = db.query(Product).filter(Product.store_id == store.id).all()
    total_products = len(products)
    low_stock_count = sum(1 for p in products if p.stock_quantity <= p.low_stock_threshold)

    unique_customer_ids = set(o.customer_id for o in orders)

    recent_orders = (
        db.query(Order)
        .filter(Order.store_id == store.id)
        .order_by(Order.created_at.desc())
        .limit(5)
        .all()
    )

    recent_orders_data = [
        {
            "id": o.id,
            "order_number": o.order_number,
            "customer_name": o.customer.full_name if o.customer else "Customer",
            "total_amount": o.total_amount,
            "status": o.status,
            "order_type": o.order_type,
            "payment_status": o.payment_status,
            "created_at": o.created_at.isoformat(),
        }
        for o in recent_orders
    ]

    return {
        "has_store": True,
        "store_name": store.name,
        "store_verified": store.is_verified,
        "verification_status": store.verification_status,
        "total_sales": round(total_sales, 2),
        "today_sales": round(today_sales, 2),
        "total_orders": len(orders),
        "active_orders": active_orders_count,
        "total_products": total_products,
        "low_stock_count": low_stock_count,
        "customers_count": len(unique_customer_ids),
        "recent_orders": recent_orders_data,
    }


@router.get("/shopkeeper/customers")
def get_shopkeeper_customers(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Customer purchase statistics for the shopkeeper's store."""
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        return []

    orders = db.query(Order).filter(Order.store_id == store.id).all()
    customer_stats = {}
    for o in orders:
        c_id = o.customer_id
        if c_id not in customer_stats:
            customer_stats[c_id] = {
                "id": c_id,
                "name": o.customer.full_name if o.customer else "Customer",
                "email": o.customer.email if o.customer else "",
                "phone": o.customer.phone if o.customer else "",
                "orders_count": 0,
                "total_spent": 0.0,
                "last_order_date": o.created_at.isoformat(),
            }
        customer_stats[c_id]["orders_count"] += 1
        if o.status not in ["cancelled", "rejected"]:
            customer_stats[c_id]["total_spent"] += o.total_amount

    for item in customer_stats.values():
        item["total_spent"] = round(item["total_spent"], 2)

    return list(customer_stats.values())


@router.get("/admin")
def get_admin_analytics(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Platform-wide admin analytics."""
    total_stores = db.query(Store).count()
    approved_stores = db.query(Store).filter(Store.verification_status == "approved").count()
    pending_stores = db.query(Store).filter(Store.verification_status == "pending").count()
    rejected_stores = db.query(Store).filter(Store.verification_status == "rejected").count()

    total_customers = db.query(User).filter(User.role == "customer").count()
    total_shopkeepers = db.query(User).filter(User.role == "shopkeeper").count()

    total_products = db.query(Product).count()
    active_products = db.query(Product).filter(Product.is_available == True).count()  # noqa: E712
    inactive_products = max(0, total_products - int(active_products))
    low_stock_products = db.query(Product).filter(Product.stock_quantity <= Product.low_stock_threshold).count()

    orders = db.query(Order).all()
    valid_orders = [o for o in orders if o.status not in ["cancelled", "rejected"]]
    total_orders = len(orders)
    total_gmv = sum(o.total_amount for o in valid_orders)

    orders_by_status_map: dict[str, dict] = {}
    for o in valid_orders:
        bucket = orders_by_status_map.setdefault(o.status, {"status": o.status, "order_count": 0, "revenue": 0.0})
        bucket["order_count"] += 1
        bucket["revenue"] = round(bucket["revenue"] + o.total_amount, 2)
    orders_by_status = [orders_by_status_map[status] for status in sorted(orders_by_status_map)]

    cod_order_value = round(
        sum(o.total_amount for o in valid_orders if o.payment_method == "cash_on_delivery"),
        2,
    )

    top_categories_map: dict[str, dict] = {}
    for o in valid_orders:
        for item in o.items:
            if not item.product_id:
                continue
            product = db.query(Product).filter(Product.id == item.product_id).first()
            category_name = product.category_name if product else None
            key = category_name or "Uncategorised"
            bucket = top_categories_map.setdefault(key, {"category_name": key, "units_sold": 0, "revenue": 0.0})
            bucket["units_sold"] += item.quantity
            bucket["revenue"] = round(bucket["revenue"] + item.total_price, 2)
    most_popular_categories = sorted(top_categories_map.values(), key=lambda item: item["units_sold"], reverse=True)[:5]

    shop_sales_map: dict[int, dict] = {}
    for o in valid_orders:
        bucket = shop_sales_map.setdefault(
            o.store_id,
            {
                "store_id": o.store_id,
                "store_name": o.store.name if o.store else "Store",
                "total_sales": 0.0,
                "order_count": 0,
            },
        )
        bucket["total_sales"] = round(bucket["total_sales"] + o.total_amount, 2)
        bucket["order_count"] += 1
    top_performing_shops = sorted(shop_sales_map.values(), key=lambda item: item["total_sales"], reverse=True)[:5]

    recent_registrations = (
        db.query(User)
        .order_by(User.created_at.desc())
        .limit(6)
        .all()
    )

    open_complaints = db.query(Complaint).filter(Complaint.status.in_(["open", "under_review"])).count()

    categories = db.query(Category).all()
    cat_distribution = []
    for cat in categories:
        store_count = db.query(Store).filter(Store.category_id == cat.id).count()
        cat_distribution.append(
            {
                "category_id": cat.id,
                "name": cat.name,
                "icon": cat.icon,
                "store_count": store_count,
            }
        )

    recent_orders = db.query(Order).order_by(Order.created_at.desc()).limit(6).all()
    recent_orders_data = [
        {
            "id": o.id,
            "order_number": o.order_number,
            "customer_name": o.customer.full_name if o.customer else "Customer",
            "store_name": o.store.name if o.store else "Store",
            "total_amount": o.total_amount,
            "status": o.status,
            "created_at": o.created_at.isoformat(),
        }
        for o in recent_orders
    ]

    return {
        "total_stores": total_stores,
        "approved_stores": approved_stores,
        "pending_stores": pending_stores,
        "rejected_stores": rejected_stores,
        "suspended_stores": db.query(Store).filter(Store.verification_status == "suspended").count(),
        "total_customers": total_customers,
        "total_shopkeepers": total_shopkeepers,
        "total_products": total_products,
        "active_products": int(active_products),
        "inactive_products": inactive_products,
        "low_stock_products": low_stock_products,
        "total_orders": total_orders,
        "total_gmv": round(total_gmv, 2),
        "cod_order_value": cod_order_value,
        "orders_by_status": orders_by_status,
        "most_popular_categories": most_popular_categories,
        "top_performing_shops": top_performing_shops,
        "open_complaints": open_complaints,
        "category_distribution": cat_distribution,
        "recent_orders": recent_orders_data,
        "recent_registrations": [
            {
                "id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in recent_registrations
        ],
    }
