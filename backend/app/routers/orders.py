"""Order router: place orders, order history, status updates."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.logging_config import logger
from app.core.responses import (
    PaginatedResponse,
    PaginationParams,
    paginate,
    pagination_params,
)
from app.core.security import get_current_user, require_role
from app.models.models import DeliveryTracker, Order, OrderItem, Product, Store, User
from app.services.inventory_service import reduce_stock, restore_stock
from app.services.notification_service import notify_shopkeepers, create_notification
from app.schemas.schemas import (
    AdminOrderResponse,
    OrderCreate,
    OrderResponse,
    OrderStatusUpdate,
    OrderItemResponse,
)

router = APIRouter(prefix="/orders", tags=["Orders"])

ALLOWED_ORDER_TRANSITIONS = {
    "placed": {"confirmed", "cancelled", "rejected"},
    "confirmed": {"preparing", "cancelled", "rejected"},
    "preparing": {"ready", "cancelled", "rejected"},
    "ready": {"out_for_delivery", "cancelled"},
    "out_for_delivery": {"delivered", "cancelled"},
    "delivered": set(),
    "cancelled": set(),
    "rejected": set(),
}
TERMINAL_ORDER_STATUSES = {"delivered", "cancelled", "rejected"}


def enrich_order_response(order: Order) -> dict:
    """Serialize an Order model with its items to a response dict."""
    return {
        "id": order.id,
        "order_number": order.order_number,
        "customer_id": order.customer_id,
        "customer_name": order.customer.full_name if order.customer else "Customer",
        "customer_phone": order.customer.phone if order.customer else None,
        "store_id": order.store_id,
        "store_name": order.store.name if order.store else "Store",
        "store_phone": order.store.phone if order.store else None,
        "store_address": (
            f"{order.store.address}, {order.store.city}" if order.store else None
        ),
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "discount": order.discount,
        "total_amount": order.total_amount,
        "status": order.status,
        "order_type": order.order_type,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "payment_ref": order.payment_ref,
        "delivery_address": order.delivery_address,
        "customer_notes": order.customer_notes,
        "shopkeeper_notes": order.shopkeeper_notes,
        "customer_email": order.customer.email if order.customer else None,
        "store_email": order.store.email if order.store else None,
        "created_at": order.created_at,
        "updated_at": order.updated_at,
        "items": [
            OrderItemResponse(
                id=item.id,
                product_id=item.product_id,
                product_name=item.product_name,
                unit_price=item.unit_price,
                quantity=item.quantity,
                total_price=item.total_price,
                unit=item.unit or "item",
            )
            for item in order.items
        ],
    }


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def place_order(
    order_in: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer", "admin"])),
):
    """Place a customer order. Validates store approval, stock, and minimums;
    decrements inventory; auto-creates a delivery tracker."""
    if current_user.role not in ("customer", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only customers and administrators can place orders.",
        )

    store = db.query(Store).filter(Store.id == order_in.store_id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    if not store.is_verified or store.verification_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This store is not approved to accept customer orders.",
        )

    if order_in.order_type == "delivery" and not store.delivery_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Store does not offer home delivery. Please select pickup.",
        )
    if order_in.order_type == "pickup" and not store.pickup_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Store does not offer store pickup. Please select home delivery.",
        )

    if not order_in.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Order cart cannot be empty")

    # Calculate subtotal, check stock, decrement inventory
    subtotal = 0.0
    items_to_create = []

    for item_in in order_in.items:
        product = (
            db.query(Product)
            .filter(Product.id == item_in.product_id, Product.store_id == store.id)
            .first()
        )
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product ID {item_in.product_id} not found in this store",
            )
        if not product.is_available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product '{product.name}' is currently unavailable",
            )

        item_total = round(product.price * item_in.quantity, 2)
        subtotal += item_total

        # Validates stock and keeps both products.stock_quantity and inventory in sync.
        reduce_stock(db, product, item_in.quantity)

        items_to_create.append(
            {
                "product_id": product.id,
                "product_name": product.name,
                "unit_price": product.price,
                "quantity": item_in.quantity,
                "total_price": item_total,
                "unit": product.unit or "item",
            }
        )

    # Minimum order check
    if subtotal < store.min_order_amount:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Minimum order amount for {store.name} is ₹{store.min_order_amount:.2f}",
        )

    delivery_fee = store.delivery_fee if order_in.order_type == "delivery" else 0.0
    total_amount = round(subtotal + delivery_fee, 2)

    # Payment: Stage 2 supports cash on delivery only. No gateway is contacted
    # and no synthetic payment reference is generated.
    payment_method = order_in.payment_method
    payment_status = "pending"
    payment_ref = None

    order_number = f"ORD-{datetime.now().strftime('%m%d')}-{uuid.uuid4().hex[:5].upper()}"

    order = Order(
        order_number=order_number,
        customer_id=current_user.id,
        store_id=store.id,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        discount=0.0,
        total_amount=total_amount,
        status="placed",
        order_type=order_in.order_type,
        payment_method=payment_method,
        payment_status=payment_status,
        payment_ref=payment_ref,
        delivery_address=order_in.delivery_address,
        customer_notes=order_in.customer_notes,
    )

    db.add(order)
    db.flush()

    for item_data in items_to_create:
        db.add(OrderItem(order_id=order.id, **item_data))

    db.commit()
    db.refresh(order)

    notify_shopkeepers(
        db,
        [store.shopkeeper_id],
        "New order received",
        f"Order {order.order_number} is awaiting confirmation.",
        type="order",
        related_entity="order",
        related_id=order.id,
    )
    create_notification(
        db,
        current_user.id,
        "Order placed",
        f"Order {order.order_number} was placed successfully.",
        type="order",
        related_entity="order",
        related_id=order.id,
    )
    db.commit()
    logger.info("Order placed id=%s number=%s customer_id=%s", order.id, order.order_number, current_user.id)

    # Serialize before the optional tracker step so a tracking failure cannot
    # invalidate the already-committed order or trigger lazy loads after rollback.
    response = enrich_order_response(order)

    # Auto-create delivery tracker
    try:
        tracker = DeliveryTracker(
            order_id=order.id,
            customer_id=current_user.id,
            store_id=store.id,
            store_latitude=store.latitude,
            store_longitude=store.longitude,
            status="placed",
        )
        db.add(tracker)
        db.commit()
    except Exception:  # pragma: no cover - tracking is non-fatal
        db.rollback()
        logger.exception("Delivery tracker init failed for order id=%s", order.id)

    return response


@router.get("/my-orders", response_model=PaginatedResponse[OrderResponse])
def get_customer_orders(
    pagination: PaginationParams = Depends(pagination_params),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Customer's paginated order history (newest first)."""
    query = (
        db.query(Order)
        .filter(Order.customer_id == current_user.id)
        .order_by(Order.created_at.desc())
    )
    orders, meta = paginate(query, pagination)
    return {
        "success": True,
        "data": [enrich_order_response(o) for o in orders],
        "meta": meta,
    }


@router.get("/store-orders", response_model=PaginatedResponse[OrderResponse])
def get_storekeeper_orders(
    status_filter: Optional[str] = None,
    pagination: PaginationParams = Depends(pagination_params),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Shopkeeper's received orders with optional status filter."""
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found for this shopkeeper")

    query = db.query(Order).filter(Order.store_id == store.id)
    if status_filter and status_filter != "all":
        query = query.filter(Order.status == status_filter)

    orders, meta = paginate(query.order_by(Order.created_at.desc()), pagination)
    return {
        "success": True,
        "data": [enrich_order_response(o) for o in orders],
        "meta": meta,
    }


@router.get("/admin/all", response_model=PaginatedResponse[AdminOrderResponse])
def get_admin_orders(
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    store_id: Optional[int] = None,
    pagination: PaginationParams = Depends(pagination_params),
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Admin view of all platform orders with optional status, shop and search filters."""
    query = db.query(Order)
    if status_filter and status_filter != "all":
        query = query.filter(Order.status == status_filter)
    if store_id is not None:
        query = query.filter(Order.store_id == store_id)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            (Order.order_number.ilike(pattern))
            | (Order.customer.has(User.full_name.ilike(pattern)))
            | (Order.store.has(Store.name.ilike(pattern)))
        )
    orders, meta = paginate(query.order_by(Order.created_at.desc()), pagination)
    return {
        "success": True,
        "data": [AdminOrderResponse(**enrich_order_response(o)) for o in orders],
        "meta": meta,
    }


@router.get("/{order_id}", response_model=AdminOrderResponse)
def get_order_by_id(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Order detail for customer (own orders), shopkeeper (own store), or admin."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if current_user.role == "customer" and order.customer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized to view this order")
    elif current_user.role == "shopkeeper":
        store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
        if not store or order.store_id != store.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized to view this order")

    return enrich_order_response(order)


@router.put("/{order_id}/status", response_model=OrderResponse)
def update_order_status(
    order_id: int,
    status_data: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    """Update order status (shopkeeper or admin). Restocks on rejection/cancellation."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if current_user.role == "shopkeeper":
        store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
        if not store or order.store_id != store.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized to manage this order")

    target_status = status_data.status
    previous_status = order.status
    if target_status != previous_status:
        if previous_status in TERMINAL_ORDER_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"An order already '{previous_status}' cannot be changed.",
            )
        if target_status not in ALLOWED_ORDER_TRANSITIONS.get(previous_status, set()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot change order status from '{previous_status}' to '{target_status}'.",
            )

    # Restock only on the first transition into a terminal cancelled/rejected state.
    if (
        target_status in ("rejected", "cancelled")
        and previous_status not in TERMINAL_ORDER_STATUSES
    ):
        for item in order.items:
            if item.product_id:
                product = db.query(Product).filter(Product.id == item.product_id).first()
                if product:
                    restore_stock(db, product, item.quantity)

    # Mark COD payment completed on delivery
    if target_status == "delivered" and order.payment_method == "cash_on_delivery":
        order.payment_status = "completed"

    order.status = target_status
    # An empty string explicitly clears a note; None means "leave unchanged".
    if status_data.shopkeeper_notes is not None:
        order.shopkeeper_notes = status_data.shopkeeper_notes

    if previous_status != order.status:
        create_notification(
            db,
            order.customer_id,
            "Order status updated",
            f"Order {order.order_number} is now '{order.status}'.",
            type="order",
            related_entity="order",
            related_id=order.id,
        )
        logger.info(
            "Order id=%s status changed %s -> %s by user_id=%s",
            order.id, previous_status, order.status, current_user.id,
        )

    db.commit()
    db.refresh(order)
    return enrich_order_response(order)


@router.get("/{order_id}/track")
def track_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Read the latest real status and delivery events for one order."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if current_user.role == "customer" and order.customer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Unauthorized to track this order")
    if current_user.role == "shopkeeper":
        store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
        if not store or order.store_id != store.id:
            raise HTTPException(status_code=403, detail="Unauthorized to track this order")

    tracker = db.query(DeliveryTracker).filter(DeliveryTracker.order_id == order.id).first()
    return {
        "success": True,
        "data": {
            "order_id": order.id,
            "order_number": order.order_number,
            "order_status": order.status,
            "tracker_status": tracker.status if tracker else None,
            "eta_label": tracker.eta_label if tracker else None,
            "estimated_arrival_at": tracker.estimated_arrival_at if tracker else None,
            "events": [
                {
                    "id": event.id,
                    "event_type": event.event_type,
                    "note": event.note,
                    "latitude": event.latitude,
                    "longitude": event.longitude,
                    "created_at": event.created_at,
                }
                for event in (tracker.events if tracker else [])
            ],
        },
    }
