"""Inventory synchronisation service.

`products.stock_quantity` is retained for backwards compatibility with the
approved Stage 1 API. The `inventory` table is the Stage 2 stock record; this
service keeps both in sync on every mutation.
"""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.models import Inventory, Product


def ensure_inventory(db: Session, product: Product) -> Inventory:
    """Create the inventory row for a product if it does not exist yet."""
    inventory = db.query(Inventory).filter(Inventory.product_id == product.id).first()
    if not inventory:
        inventory = Inventory(
            product_id=product.id,
            quantity=product.stock_quantity,
            low_stock_threshold=product.low_stock_threshold,
            reorder_level=0,
            unit_cost=product.cost_price,
        )
        db.add(inventory)
        db.flush()
    return inventory


def sync_product_to_inventory(db: Session, product: Product) -> Inventory:
    """Mirror product stock/pricing fields into its inventory record."""
    inventory = ensure_inventory(db, product)
    inventory.quantity = product.stock_quantity
    inventory.low_stock_threshold = product.low_stock_threshold
    if product.cost_price is not None:
        inventory.unit_cost = product.cost_price
    return inventory


def set_stock(db: Session, product: Product, quantity: int) -> Inventory:
    """Set absolute stock quantity with validation and synchronisation."""
    if quantity < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Stock quantity cannot be negative.",
        )
    product.stock_quantity = quantity
    product.is_available = quantity > 0
    return sync_product_to_inventory(db, product)


def reduce_stock(db: Session, product: Product, quantity: int) -> Inventory:
    """Reserve and deduct stock for an order line."""
    if quantity < 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Quantity must be at least 1.",
        )
    if product.stock_quantity < quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient stock for '{product.name}'. "
                f"Available: {product.stock_quantity}, Requested: {quantity}"
            ),
        )
    return set_stock(db, product, product.stock_quantity - quantity)


def restore_stock(db: Session, product: Product, quantity: int) -> Inventory:
    """Return stock after an order cancellation or rejection."""
    if quantity < 1:
        return ensure_inventory(db, product)
    product.stock_quantity += quantity
    product.is_available = True
    return sync_product_to_inventory(db, product)


def inventory_response_dict(inventory: Inventory) -> dict:
    return {
        "id": inventory.id,
        "product_id": inventory.product_id,
        "quantity": inventory.quantity,
        "reserved_quantity": inventory.reserved_quantity,
        "available_quantity": max(inventory.quantity - inventory.reserved_quantity, 0),
        "low_stock_threshold": inventory.low_stock_threshold,
        "reorder_level": inventory.reorder_level,
        "unit_cost": inventory.unit_cost,
        "updated_at": inventory.updated_at,
    }
