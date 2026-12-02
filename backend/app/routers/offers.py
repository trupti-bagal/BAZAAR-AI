"""Offers router: create, list, update, delete store offers."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, get_current_user_optional, require_role
from app.models.models import Store, StoreOffer, User
from app.schemas.schemas import StoreOfferCreate, StoreOfferResponse

router = APIRouter(prefix="/offers", tags=["Offers"])


def _visible_offer_query(db: Session, current_user: Optional[User]):
    """Public readers see only approved-store offers; owners/admins see more."""
    query = db.query(StoreOffer).join(Store, StoreOffer.store_id == Store.id)
    if current_user and current_user.role == "admin":
        return query
    if current_user and current_user.role == "shopkeeper":
        return query.filter(
            or_(
                and_(Store.is_verified.is_(True), Store.verification_status == "approved"),
                Store.shopkeeper_id == current_user.id,
            )
        )
    return query.filter(Store.is_verified.is_(True), Store.verification_status == "approved")


def enrich(offer: StoreOffer) -> dict:
    return {
        "id": offer.id,
        "store_id": offer.store_id,
        "store_name": offer.store.name if offer.store else None,
        "title": offer.title,
        "description": offer.description,
        "discount_percent": offer.discount_percent,
        "product_id": offer.product_id,
        "product_name": offer.product.name if offer.product else None,
        "valid_until": offer.valid_until,
        "is_active": offer.is_active,
        "created_at": offer.created_at,
    }


@router.get("", response_model=List[StoreOfferResponse])
def get_offers(
    store_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Active offers from approved stores (public). Optionally filter by store."""
    q = _visible_offer_query(db, current_user).filter(StoreOffer.is_active.is_(True))
    if store_id:
        q = q.filter(StoreOffer.store_id == store_id)
    return [enrich(o) for o in q.order_by(StoreOffer.created_at.desc()).all()]


@router.post("", response_model=StoreOfferResponse, status_code=status.HTTP_201_CREATED)
def create_offer(
    offer_in: StoreOfferCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    """Create an offer. Shopkeepers can only offer for their own store."""
    if current_user.role == "shopkeeper":
        store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
        if not store or store.id != offer_in.store_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only create offers for your own store.",
            )

    offer = StoreOffer(
        store_id=offer_in.store_id,
        title=offer_in.title,
        description=offer_in.description,
        discount_percent=offer_in.discount_percent,
        product_id=offer_in.product_id,
        valid_until=offer_in.valid_until,
        is_active=True,
    )
    db.add(offer)
    db.commit()
    db.refresh(offer)
    return enrich(offer)


@router.put("/{offer_id}", response_model=StoreOfferResponse)
def update_offer(
    offer_id: int,
    offer_in: StoreOfferCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    offer = db.query(StoreOffer).filter(StoreOffer.id == offer_id).first()
    if not offer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offer not found")
    if current_user.role == "shopkeeper":
        store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
        if not store or store.id != offer.store_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update your own store's offers.",
            )
    for field in ("title", "description", "discount_percent", "product_id", "valid_until"):
        if field in offer_in.model_fields_set:
            setattr(offer, field, getattr(offer_in, field))
    db.commit()
    db.refresh(offer)
    return enrich(offer)


@router.delete("/{offer_id}", status_code=status.HTTP_200_OK)
def delete_offer(
    offer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    offer = db.query(StoreOffer).filter(StoreOffer.id == offer_id).first()
    if not offer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offer not found")
    if current_user.role == "shopkeeper":
        store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
        if not store or store.id != offer.store_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete your own store's offers.",
            )
    db.delete(offer)
    db.commit()
    return {"message": "Offer deleted", "id": offer_id}
