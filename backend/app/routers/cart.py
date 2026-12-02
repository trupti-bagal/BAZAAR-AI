"""Cart router: add/update/remove items and checkout a single shop."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.logging_config import logger
from app.core.security import require_role
from app.models.models import Address, Cart, User
from app.schemas.schemas import OrderCreate, OrderItemCreate, OrderResponse
from app.schemas.stage2 import (
    CartCheckoutRequest,
    CartItemAdd,
    CartItemResponse,
    CartItemUpdate,
    CartResponse,
)
from app.services.cart_service import (
    add_item,
    cart_items_for_shop,
    clear_cart,
    get_or_create_cart,
    remove_item,
    serialize_cart,
    update_item,
)
from app.routers.orders import place_order

router = APIRouter(prefix="/cart", tags=["Cart"])


@router.get("", response_model=CartResponse)
def get_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer"])),
):
    return serialize_cart(db, get_or_create_cart(db, current_user.id))


@router.post("/items", response_model=CartResponse)
def add_cart_item(
    item_in: CartItemAdd,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer"])),
):
    return add_item(db, current_user, item_in.product_id, item_in.quantity)


@router.put("/items/{product_id}", response_model=CartResponse)
def update_cart_item(
    product_id: int,
    item_in: CartItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer"])),
):
    return update_item(db, current_user, product_id, item_in.quantity)


@router.delete("/items/{product_id}", response_model=CartResponse)
def delete_cart_item(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer"])),
):
    return remove_item(db, current_user, product_id)


@router.delete("")
def clear_my_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer"])),
):
    cart = clear_cart(db, current_user)
    return {"success": True, "message": "Cart cleared", "data": cart}


@router.post("/checkout", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def checkout_cart(
    checkout: CartCheckoutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer"])),
):
    """Place a real order from the current cart for one shop, then clear those
    items. No payment is captured for the supported COD-only Stage 2 flow."""
    items = cart_items_for_shop(db, current_user, checkout.shop_id)

    delivery_address = checkout.delivery_address
    if checkout.address_id is not None:
        address = (
            db.query(Address)
            .filter(Address.id == checkout.address_id, Address.user_id == current_user.id)
            .first()
        )
        if not address:
            raise HTTPException(status_code=404, detail="Address not found for this customer")
        delivery_address = (
            f"{address.line1}"
            + (f", {address.line2}" if address.line2 else "")
            + f", {address.city}, {address.state} {address.pincode}, {address.country}"
        )

    if checkout.order_type == "delivery" and not (delivery_address or "").strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A delivery address is required for delivery orders.",
        )

    order_in = OrderCreate(
        store_id=checkout.shop_id,
        items=[
            OrderItemCreate(product_id=item.product_id, quantity=item.quantity)
            for item in items
        ],
        order_type=checkout.order_type,
        payment_method=checkout.payment_method,
        delivery_address=delivery_address,
        customer_notes=checkout.customer_notes,
    )
    order = place_order(order_in, db, current_user)

    # Remove only the successfully ordered shop's items from the cart.
    ordered_ids = {item.product_id for item in items}
    cart: Cart = get_or_create_cart(db, current_user.id)
    for cart_item in list(cart.items):
        if cart_item.product_id in ordered_ids:
            db.delete(cart_item)
    db.commit()
    logger.info(
        "Cart checkout completed: customer_id=%s shop_id=%s order_id=%s",
        current_user.id, checkout.shop_id, order["id"],
    )
    return order
