"""Store router: directory, onboarding, verification, details."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.core.logging_config import logger
from app.core.responses import (
    PaginatedResponse,
    PaginationMeta,
    PaginationParams,
    paginate,
    pagination_params,
)
from app.core.security import get_current_user, get_current_user_optional, require_role
from app.models.models import Store, Category, User, Product
from app.schemas.schemas import StoreCreate, StoreUpdate, StoreResponse, StoreVerifyRequest
from app.schemas.stage2 import AdminStoreResponse
from app.services.notification_service import create_notification

router = APIRouter(prefix="/stores", tags=["Stores"])


def owned_store(
    db: Session, current_user: User, store_id: Optional[int] = None
) -> Optional[Store]:
    """Return only a store owned by this shopkeeper, deterministically."""
    query = db.query(Store).filter(Store.shopkeeper_id == current_user.id)
    if store_id is not None:
        query = query.filter(Store.id == store_id)
    return query.order_by(Store.id.asc()).first()


def enrich_store_response(store: Store) -> dict:
    """Serialize a Store model to a StoreResponse-compatible dict."""
    return {
        "id": store.id,
        "shopkeeper_id": store.shopkeeper_id,
        "category_id": store.category_id,
        "name": store.name,
        "latitude": store.latitude,
        "longitude": store.longitude,
        "rating": store.rating,
        "average_rating": store.rating,
        "review_count": len(store.reviews) if store.reviews else 0,
        "description": store.description,
        "address": store.address,
        "city": store.city,
        "state": store.state,
        "pincode": store.pincode,
        "phone": store.phone,
        "email": store.email,
        "banner_url": store.banner_url,
        "logo_url": store.logo_url,
        "is_verified": store.is_verified,
        "verification_status": store.verification_status,
        "rejection_reason": store.rejection_reason,
        "opens_at": store.opens_at,
        "closes_at": store.closes_at,
        "delivery_enabled": store.delivery_enabled,
        "pickup_enabled": store.pickup_enabled,
        "min_order_amount": store.min_order_amount,
        "delivery_fee": store.delivery_fee,
        "created_at": store.created_at,
        "updated_at": store.updated_at,
        "category_name": store.category.name if store.category else None,
        "category_icon": store.category.icon if store.category else "Store",
        "distance_km": getattr(store, "_distance_km", None),
    }


@router.get("", response_model=PaginatedResponse[StoreResponse])
def list_stores(
    category_id: Optional[int] = None,
    search: Optional[str] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    radius_km: float = Query(50.0, ge=1, le=500),
    pagination: PaginationParams = Depends(pagination_params),
    db: Session = Depends(get_db),
):
    """Public store directory — only approved & verified stores.

    Optionally filters by category, search keyword, and/or haversine distance
    from a customer location.
    """
    query = db.query(Store).filter(
        Store.is_verified == True,
        Store.verification_status == "approved",
    )

    if category_id:
        query = query.filter(Store.category_id == category_id)

    if search:
        search_filter = f"%{search.strip()}%"
        query = query.filter(
            (Store.name.ilike(search_filter))
            | (Store.city.ilike(search_filter))
            | (Store.description.ilike(search_filter))
        )

    stores = query.order_by(Store.name.asc()).all()

    if latitude is not None and longitude is not None:
        import math

        lat1 = math.radians(latitude)
        lon1 = math.radians(longitude)

        for s in stores:
            if s.latitude is not None and s.longitude is not None:
                lat2 = math.radians(s.latitude)
                lon2 = math.radians(s.longitude)
                dlat = lat2 - lat1
                dlon = lon2 - lon1
                a = (
                    math.sin(dlat / 2) ** 2
                    + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
                )
                c = 2 * math.asin(math.sqrt(a))
                dist = 6371 * c  # Earth radius in km
                s._distance_km = round(dist, 2)
            else:
                s._distance_km = 999999

        # Radius is an explicit filter and must apply even when a category is selected.
        stores = [s for s in stores if s._distance_km <= radius_km]

        stores.sort(key=lambda s: s._distance_km)

    total = len(stores)
    total_pages = max(1, (total + pagination.page_size - 1) // pagination.page_size)
    start = (pagination.page - 1) * pagination.page_size
    page_stores = stores[start : start + pagination.page_size]
    meta = PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total=total,
        total_pages=total_pages,
        has_next=pagination.page < total_pages,
        has_prev=pagination.page > 1,
    )
    return {
        "success": True,
        "data": [enrich_store_response(s) for s in page_stores],
        "meta": meta,
    }


@router.get("/my-store", response_model=Optional[StoreResponse])
def get_my_store(
    store_id: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Retrieve the authenticated shopkeeper's store profile."""
    store = owned_store(db, current_user, store_id)
    if not store:
        return None
    return enrich_store_response(store)


@router.post("", response_model=StoreResponse, status_code=status.HTTP_201_CREATED)
def onboard_store(
    store_in: StoreCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Create the shopkeeper's store (onboarding). One store per shopkeeper."""
    existing_store = owned_store(db, current_user)
    if existing_store:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Shopkeeper already has a registered store. Update the existing store instead.",
        )

    category = db.query(Category).filter(Category.id == store_in.category_id).first()
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected category does not exist")

    store = Store(
        shopkeeper_id=current_user.id,
        is_verified=False,
        verification_status="pending",
        **store_in.model_dump(),
    )
    db.add(store)
    db.commit()
    db.refresh(store)
    return enrich_store_response(store)


@router.put("/my-store", response_model=StoreResponse)
def update_my_store(
    store_in: StoreUpdate,
    store_id: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Update the shopkeeper's own store configuration."""
    store = owned_store(db, current_user, store_id)
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found for this account")

    update_data = store_in.model_dump(exclude_unset=True)
    if "category_id" in update_data and update_data["category_id"] is not None:
        category = db.query(Category).filter(Category.id == update_data["category_id"]).first()
        if not category:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected category does not exist")

    for field, val in update_data.items():
        setattr(store, field, val)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Rejected invalid store profile update for user_id=%s: %s", current_user.id, exc)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Shop profile values conflict with the database. Check the required fields and amounts.",
        ) from exc
    db.refresh(store)
    return enrich_store_response(store)


def _admin_store_payload(store: Store) -> AdminStoreResponse:
    """Build an admin-facing store response including resolved owner details."""
    payload = enrich_store_response(store)
    payload["owner_full_name"] = store.shopkeeper.full_name if store.shopkeeper else None
    payload["owner_email"] = store.shopkeeper.email if store.shopkeeper else None
    payload["owner_phone"] = store.shopkeeper.phone if store.shopkeeper else None
    payload["owner_joined_at"] = store.shopkeeper.created_at if store.shopkeeper else None
    return AdminStoreResponse(**payload)


@router.get("/admin/all", response_model=PaginatedResponse[AdminStoreResponse])
def list_all_stores_admin(
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    pagination: PaginationParams = Depends(pagination_params),
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Admin view of all platform stores (pending, approved, rejected, suspended)."""
    query = db.query(Store).join(User, Store.shopkeeper_id == User.id)
    if status_filter:
        query = query.filter(Store.verification_status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Store.name.ilike(pattern),
                Store.city.ilike(pattern),
                Store.state.ilike(pattern),
                Store.address.ilike(pattern),
                User.full_name.ilike(pattern),
            )
        )
    stores, meta = paginate(query.order_by(Store.created_at.desc()), pagination)
    return {
        "success": True,
        "data": [_admin_store_payload(s) for s in stores],
        "meta": meta,
    }


@router.post("/admin/{store_id}/verify", response_model=AdminStoreResponse)
def verify_store_admin(
    store_id: int,
    decision: StoreVerifyRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Approve or reject a store registration (admin only)."""
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    if decision.status == "approved":
        store.is_verified = True
        store.verification_status = "approved"
        store.rejection_reason = None
        # Approve the shop's pending submissions, but never resurrect rejected products.
        pending_products = (
            db.query(Product)
            .filter(Product.store_id == store.id, Product.approval_status == "pending")
            .all()
        )
        for pending in pending_products:
            pending.approval_status = "approved"
            pending.approval_rejected_reason = None
    elif decision.status == "rejected":
        store.is_verified = False
        store.verification_status = "rejected"
        store.rejection_reason = decision.rejection_reason or "Registration criteria not met."
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification status. Must be 'approved' or 'rejected'.",
        )

    db.commit()
    create_notification(
        db,
        store.shopkeeper_id,
        f"Shop {decision.status}",
        (
            f"'{store.name}' is now {decision.status}."
            if decision.status == "approved"
            else f"'{store.name}' was rejected: {store.rejection_reason}"
        ),
        type="shop_verification",
        related_entity="shop",
        related_id=store.id,
    )
    db.commit()
    db.refresh(store)
    logger.info("Shop id=%s verification=%s by admin_id=%s", store.id, decision.status, admin.id)
    return _admin_store_payload(store)


@router.post("/admin/{store_id}/suspend", response_model=AdminStoreResponse)
def suspend_store_admin(
    store_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Suspend an approved shop so it stops appearing in customer discovery."""
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    store.is_verified = False
    store.verification_status = "suspended"
    store.rejection_reason = "Suspended by platform administration."
    db.commit()
    create_notification(
        db,
        store.shopkeeper_id,
        "Shop suspended",
        f"'{store.name}' was suspended by platform administration.",
        type="shop_verification",
        related_entity="shop",
        related_id=store.id,
    )
    db.commit()
    db.refresh(store)
    logger.info("Shop id=%s suspended by admin_id=%s", store.id, admin.id)
    return _admin_store_payload(store)


@router.post("/admin/{store_id}/reactivate", response_model=AdminStoreResponse)
def reactivate_store_admin(
    store_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Reactivate a suspended shop back into the approved marketplace."""
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    store.is_verified = True
    store.verification_status = "approved"
    store.rejection_reason = None
    pending_products = (
        db.query(Product)
        .filter(Product.store_id == store.id, Product.approval_status == "pending")
        .all()
    )
    for pending in pending_products:
        pending.approval_status = "approved"
        pending.approval_rejected_reason = None
    db.commit()
    create_notification(
        db,
        store.shopkeeper_id,
        "Shop reactivated",
        f"'{store.name}' was reactivated by platform administration.",
        type="shop_verification",
        related_entity="shop",
        related_id=store.id,
    )
    db.commit()
    db.refresh(store)
    logger.info("Shop id=%s reactivated by admin_id=%s", store.id, admin.id)
    return _admin_store_payload(store)


@router.put("/admin/{store_id}", response_model=AdminStoreResponse)
def update_store_admin(
    store_id: int,
    store_in: StoreUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Admin correction of an existing shop profile (approval workflow data aside)."""
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    update_data = store_in.model_dump(exclude_unset=True)
    if "category_id" in update_data and update_data["category_id"] is not None:
        category = db.query(Category).filter(Category.id == update_data["category_id"]).first()
        if not category:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected category does not exist")

    for field, val in update_data.items():
        setattr(store, field, val)

    db.commit()
    db.refresh(store)
    logger.info("Admin id=%s updated shop id=%s fields=%s", admin.id, store.id, sorted(update_data))
    return _admin_store_payload(store)


@router.get("/{store_id}", response_model=StoreResponse)
def get_store_details(
    store_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_optional),
):
    """Public store details view; only approved stores are publicly visible."""
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    is_public = store.is_verified and store.verification_status == "approved"
    is_owner = (
        current_user is not None
        and current_user.role == "shopkeeper"
        and store.shopkeeper_id == current_user.id
    )
    is_admin = current_user is not None and current_user.role == "admin"
    if not is_public and not is_owner and not is_admin:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")
    return enrich_store_response(store)
