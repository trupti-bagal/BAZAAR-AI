"""Admin management APIs for users, roles and platform oversight."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.logging_config import logger
from app.core.security import get_password_hash, require_role
from app.core.responses import (
    PaginatedResponse,
    PaginationParams,
    paginate,
    pagination_params,
)
from app.models.models import (
    Category,
    Notification,
    Order,
    Product,
    Role,
    Store,
    StoreReview,
    User,
)
from app.routers.orders import enrich_order_response
from app.routers.stores import enrich_store_response
from app.schemas.stage2 import (
    AdminOverviewResponse,
    AdminUserCreate,
    AdminUserResponse,
    AdminUserUpdate,
    NotificationResponse,
    RoleResponse,
)
from app.schemas.schemas import OrderResponse, StoreResponse
from app.services.notification_service import create_notification

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/overview", response_model=AdminOverviewResponse)
def admin_overview(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    return {
        "total_users": db.query(User).count(),
        "total_shops": db.query(Store).count(),
        "total_products": db.query(Product).count(),
        "total_orders": db.query(Order).count(),
        "total_reviews": db.query(StoreReview).count(),
        "pending_shops": db.query(Store).filter(Store.verification_status == "pending").count(),
        "unread_notifications": db.query(Notification)
        .filter(Notification.is_read.is_(False))
        .count(),
    }


@router.get("/roles", response_model=list[RoleResponse])
def list_roles(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    return db.query(Role).order_by(Role.id.asc()).all()


@router.post(
    "/users",
    response_model=AdminUserResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user(
    user_in: AdminUserCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Create a staff/admin account. Password is hashed; never stored in plain text."""
    email = user_in.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="Email is already registered")

    role_row = db.query(Role).filter(Role.name == user_in.role).first()
    if not role_row:
        raise HTTPException(status_code=503, detail="Role reference data is unavailable")

    user = User(
        email=email,
        full_name=user_in.full_name.strip(),
        hashed_password=get_password_hash(user_in.password),
        role=user_in.role,
        role_id=role_row.id,
        phone=user_in.phone,
        is_active=True,
    )
    db.add(user)
    db.flush()
    create_notification(
        db,
        user.id,
        "Account created",
        f"An administrator created your {user_in.role} account.",
        type="account",
        related_entity="user",
        related_id=user.id,
    )
    db.commit()
    db.refresh(user)
    logger.info("Admin id=%s created user_id=%s role=%s", admin.id, user.id, user.role)
    return user


@router.get("/users", response_model=PaginatedResponse[AdminUserResponse])
def list_users(
    role: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    pagination: PaginationParams = Depends(pagination_params),
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    if is_active is not None:
        query = query.filter(User.is_active.is_(is_active))
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(User.email.ilike(pattern) | User.full_name.ilike(pattern))
    items, meta = paginate(query.order_by(User.created_at.desc()), pagination)
    return {"success": True, "data": items, "meta": meta}


@router.put("/users/{user_id}", response_model=AdminUserResponse)
def update_user(
    user_id: int,
    update_in: AdminUserUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    data = update_in.model_dump(exclude_unset=True)
    if user.role == "admin" and user.is_active and (
        (data.get("is_active") is False) or (data.get("role") is not None and data.get("role") != "admin")
    ):
        # Never allow an admin action that removes the last active administrator.
        active_admins = db.query(User).filter(User.role == "admin", User.is_active.is_(True)).count()
        if active_admins <= 1:
            raise HTTPException(status_code=400, detail="Cannot remove the last active administrator.")

    if "role" in data:
        role_row = db.query(Role).filter(Role.name == data["role"]).first()
        if not role_row:
            raise HTTPException(status_code=503, detail="Role reference data is unavailable")
        user.role = data["role"]
        user.role_id = role_row.id
    if "is_active" in data:
        if user.id == admin.id and not data["is_active"]:
            raise HTTPException(status_code=400, detail="Admins cannot deactivate themselves")
        user.is_active = data["is_active"]
    if "full_name" in data:
        user.full_name = data["full_name"]

    db.commit()
    db.refresh(user)
    logger.info("Admin id=%s updated user_id=%s fields=%s", admin.id, user_id, sorted(data))
    return user


@router.get("/users/{user_id}", response_model=AdminUserResponse)
def get_admin_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Fetch a single user profile by id (admin only)."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/users/{user_id}/shops", response_model=list[StoreResponse])
def get_admin_user_shops(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """List the shops owned by a user (admin only)."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    stores = db.query(Store).filter(Store.shopkeeper_id == user_id).all()
    return [enrich_store_response(store) for store in stores]


@router.get("/users/{user_id}/orders", response_model=PaginatedResponse[OrderResponse])
def get_admin_user_orders(
    user_id: int,
    pagination: PaginationParams = Depends(pagination_params),
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """List the orders placed by a customer (admin only)."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    query = db.query(Order).filter(Order.customer_id == user_id).order_by(Order.created_at.desc())
    orders, meta = paginate(query, pagination)
    return {
        "success": True,
        "data": [enrich_order_response(order) for order in orders],
        "meta": meta,
    }


@router.get("/notifications", response_model=PaginatedResponse[NotificationResponse])
def list_all_notifications(
    user_id: int | None = None,
    pagination: PaginationParams = Depends(pagination_params),
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    query = db.query(Notification)
    if user_id:
        query = query.filter(Notification.user_id == user_id)
    items, meta = paginate(query.order_by(Notification.created_at.desc()), pagination)
    return {"success": True, "data": items, "meta": meta}


@router.get("/categories")
def list_categories_admin(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    categories = db.query(Category).order_by(Category.id.asc()).all()
    data = []
    for category in categories:
        store_count = db.query(Store).filter(Store.category_id == category.id).count()
        product_count = (
            db.query(Product)
            .join(Store, Product.store_id == Store.id)
            .filter(Store.category_id == category.id)
            .count()
        )
        data.append(
            {
                "id": category.id,
                "name": category.name,
                "slug": category.slug,
                "icon": category.icon,
                "description": category.description,
                "is_active": category.is_active,
                "store_count": store_count,
                "product_count": product_count,
            }
        )
    return {
        "success": True,
        "data": data,
    }
