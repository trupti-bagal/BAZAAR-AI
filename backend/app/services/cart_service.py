"""Cart business logic shared by cart and checkout endpoints."""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.logging_config import logger
from app.models.models import Cart, CartItem, Product, Store, User
from app.services.inventory_service import ensure_inventory


def available_stock(inventory) -> int:
    """Stock that can actually be reserved for a customer cart line."""
    return max(int(inventory.quantity) - int(inventory.reserved_quantity or 0), 0)


def get_or_create_cart(db: Session, customer_id: int) -> Cart:
    cart = db.query(Cart).filter(Cart.customer_id == customer_id).first()
    if not cart:
        cart = Cart(customer_id=customer_id)
        db.add(cart)
        db.flush()
        logger.info("Created cart for customer_id=%s", customer_id)
    return cart


def serialize_cart(db: Session, cart: Cart) -> dict:
    items = []
    subtotal = 0.0
    shop_ids = set()

    for item in cart.items:
        product = item.product
        if not product:
            continue
        shop = db.query(Store).filter(Store.id == product.store_id).first()
        inventory = ensure_inventory(db, product)
        available = available_stock(inventory)
        line_total = round(item.unit_price * item.quantity, 2)
        subtotal += line_total
        shop_ids.add(product.store_id)
        items.append(
            {
                "id": item.id,
                "product_id": product.id,
                "product_name": product.name,
                "shop_id": product.store_id,
                "shop_name": shop.name if shop else "Unknown shop",
                "image_url": product.image_url,
                "unit": product.unit or "item",
                "unit_price": item.unit_price,
                "quantity": item.quantity,
                "line_total": line_total,
                "available_stock": available,
                "is_available": bool(product.is_available and available >= item.quantity),
            }
        )

    return {
        "id": cart.id,
        "items": items,
        "item_count": sum(item["quantity"] for item in items),
        "shop_count": len(shop_ids),
        "subtotal": round(subtotal, 2),
        "created_at": cart.created_at,
        "updated_at": cart.updated_at,
    }


def add_item(db: Session, user: User, product_id: int, quantity: int) -> dict:
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if not product.is_available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Product '{product.name}' is currently unavailable.",
        )

    inventory = ensure_inventory(db, product)
    cart = get_or_create_cart(db, user.id)
    item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.product_id == product.id)
        .first()
    )
    requested = quantity + (item.quantity if item else 0)
    available = available_stock(inventory)
    if requested > available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient stock for '{product.name}'. "
                f"Available: {available}, Requested: {requested}"
            ),
        )

    if item:
        item.quantity = requested
        item.unit_price = product.price
    else:
        item = CartItem(
            cart_id=cart.id,
            product_id=product.id,
            quantity=requested,
            unit_price=product.price,
        )
        db.add(item)

    db.commit()
    db.refresh(cart)
    logger.info("Cart updated: customer_id=%s product_id=%s quantity=%s", user.id, product_id, requested)
    return serialize_cart(db, cart)


def update_item(db: Session, user: User, product_id: int, quantity: int) -> dict:
    cart = get_or_create_cart(db, user.id)
    item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.product_id == product_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    product = item.product
    if not product.is_available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Product '{product.name}' is currently unavailable.",
        )
    inventory = ensure_inventory(db, product)
    available = available_stock(inventory)
    if quantity > available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient stock for '{product.name}'. "
                f"Available: {available}, Requested: {quantity}"
            ),
        )

    item.quantity = quantity
    item.unit_price = product.price
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart)


def remove_item(db: Session, user: User, product_id: int) -> dict:
    cart = get_or_create_cart(db, user.id)
    item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.product_id == product_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    db.delete(item)
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart)


def clear_cart(db: Session, user: User) -> dict:
    cart = get_or_create_cart(db, user.id)
    for item in list(cart.items):
        db.delete(item)
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart)


def cart_items_for_shop(db: Session, user: User, shop_id: int) -> list[CartItem]:
    cart = get_or_create_cart(db, user.id)
    items = [
        item
        for item in cart.items
        if item.product and item.product.store_id == shop_id
    ]
    if not items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your cart has no items from this shop.",
        )
    return items
