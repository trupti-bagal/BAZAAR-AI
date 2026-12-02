"""Wishlist router: save products, remove, one-tap reorder."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_role
from app.models.models import CustomerWishlist, Product, User
from app.schemas.schemas import CustomerWishlistItem
from app.schemas.stage2 import CartResponse
from app.services.cart_service import add_item

router = APIRouter(prefix="/wishlist", tags=["Wishlist"])


def _enrich(entry: CustomerWishlist) -> dict:
    return {
        "id": entry.id,
        "store_id": entry.store_id,
        "product_id": entry.product_id,
        "product": entry.product,
        "added_at": entry.created_at,
    }


@router.get("", response_model=List[CustomerWishlistItem])
def get_my_wishlist(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer"])),
):
    """Customer's saved products (newest first)."""
    entries = (
        db.query(CustomerWishlist)
        .filter(CustomerWishlist.customer_id == current_user.id)
        .order_by(CustomerWishlist.created_at.desc())
        .all()
    )
    return [_enrich(e) for e in entries]


@router.post("", response_model=CustomerWishlistItem, status_code=status.HTTP_201_CREATED)
def add_to_wishlist(
    product_id: int,
    store_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer"])),
):
    """Add a product to the customer's wishlist."""
    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.store_id == store_id)
        .first()
    )
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    existing = (
        db.query(CustomerWishlist)
        .filter(
            CustomerWishlist.customer_id == current_user.id,
            CustomerWishlist.product_id == product_id,
        )
        .first()
    )
    if existing:
        return _enrich(existing)

    entry = CustomerWishlist(
        customer_id=current_user.id, store_id=store_id, product_id=product_id
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _enrich(entry)


@router.delete("/{entry_id}", status_code=status.HTTP_200_OK)
def remove_from_wishlist(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer"])),
):
    """Remove an entry from the customer's wishlist."""
    entry = (
        db.query(CustomerWishlist)
        .filter(
            CustomerWishlist.id == entry_id,
            CustomerWishlist.customer_id == current_user.id,
        )
        .first()
    )
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Wishlist entry not found")
    db.delete(entry)
    db.commit()
    return {"message": "Removed from wishlist", "id": entry_id}


@router.post("/{entry_id}/reorder", response_model=CartResponse)
def reorder_wishlist_item(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer"])),
):
    """Add a saved product back to the cart without removing the wishlist item.

    Stock and product availability are checked by the shared cart service, so
    unavailable suggestions are rejected with a clear API error.
    """
    entry = (
        db.query(CustomerWishlist)
        .filter(
            CustomerWishlist.id == entry_id,
            CustomerWishlist.customer_id == current_user.id,
        )
        .first()
    )
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Wishlist entry not found")

    product = entry.product
    if not product:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Wishlist entry is incomplete")

    return add_item(db, current_user, product.id, 1)
