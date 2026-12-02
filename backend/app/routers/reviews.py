"""Unified store and product reviews with rating aggregates."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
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
from app.models.models import Product, Store, StoreReview, User
from app.schemas.stage2 import ReviewCreate, ReviewResponse

router = APIRouter(prefix="/reviews", tags=["Reviews"])


def _refresh_store_rating(db: Session, store_id: int) -> None:
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        return
    average = (
        db.query(func.avg(StoreReview.rating))
        .filter(
            StoreReview.store_id == store_id,
            StoreReview.is_approved.is_(True),
        )
        .scalar()
    )
    store.rating = round(float(average), 2) if average is not None else None
    db.add(store)


def _serialize_review(review: StoreReview) -> dict:
    return {
        "id": review.id,
        "review_type": review.review_type,
        "store_id": review.store_id,
        "product_id": review.product_id,
        "customer_id": review.customer_id,
        "customer_name": review.customer.full_name if review.customer else None,
        "rating": review.rating,
        "comment": review.comment,
        "is_approved": review.is_approved,
        "created_at": review.created_at,
    }


@router.get("", response_model=PaginatedResponse[ReviewResponse])
def list_reviews(
    target_type: str | None = None,
    target_id: int | None = None,
    pagination: PaginationParams = Depends(pagination_params),
    db: Session = Depends(get_db),
):
    query = db.query(StoreReview).filter(StoreReview.is_approved.is_(True))
    if target_type in {"store", "product"}:
        query = query.filter(StoreReview.review_type == target_type)
    if target_id:
        if target_type == "product":
            query = query.filter(StoreReview.product_id == target_id)
        else:
            query = query.filter(StoreReview.store_id == target_id)
    items, meta = paginate(query.order_by(StoreReview.created_at.desc()), pagination)
    return {
        "success": True,
        "data": [_serialize_review(review) for review in items],
        "meta": meta,
    }


@router.post("", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
def create_review(
    review_in: ReviewCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer", "admin"])),
):
    store_id = None
    product_id = None
    if review_in.target_type == "store":
        store = db.query(Store).filter(Store.id == review_in.target_id).first()
        if not store:
            raise HTTPException(status_code=404, detail="Store not found")
        store_id = store.id
    else:
        product = db.query(Product).filter(Product.id == review_in.target_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        product_id = product.id
        store_id = product.store_id

    duplicate = db.query(StoreReview).filter(
        StoreReview.customer_id == current_user.id,
        StoreReview.review_type == review_in.target_type,
        StoreReview.store_id == store_id if review_in.target_type == "store" else StoreReview.product_id == product_id,
    ).first()
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already reviewed this item.",
        )

    review = StoreReview(
        review_type=review_in.target_type,
        store_id=store_id,
        product_id=product_id,
        customer_id=current_user.id,
        rating=review_in.rating,
        comment=review_in.comment,
        is_approved=True,
    )
    db.add(review)
    db.flush()
    if review_in.target_type == "store":
        _refresh_store_rating(db, store_id)
    db.commit()
    db.refresh(review)
    logger.info("Review created id=%s type=%s by user_id=%s", review.id, review.review_type, current_user.id)
    return _serialize_review(review)


@router.post("/{review_id}/approval", response_model=ReviewResponse)
def set_review_approval(
    review_id: int,
    approved: bool,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    review = db.query(StoreReview).filter(StoreReview.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    review.is_approved = approved
    if review.store_id:
        _refresh_store_rating(db, review.store_id)
    db.commit()
    db.refresh(review)
    return _serialize_review(review)


@router.delete("/{review_id}")
def delete_review(
    review_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    review = db.query(StoreReview).filter(StoreReview.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    if current_user.role != "admin" and review.customer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Unauthorized to delete this review")

    store_id = review.store_id
    db.delete(review)
    if store_id:
        _refresh_store_rating(db, store_id)
    db.commit()
    return {"success": True, "message": "Review deleted", "id": review_id}
