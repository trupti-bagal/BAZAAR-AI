"""Stage 2 API schemas: cart, inventory, addresses, reviews and admin."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.schemas import (
    ProductResponse,
    StoreResponse,
    UserResponse,
    validate_local_asset_url,
    validate_user_password,
)


class ORMModel(BaseModel):
    class Config:
        from_attributes = True


class RoleResponse(ORMModel):
    id: int
    name: str
    description: Optional[str] = None
    created_at: datetime


class MessageResponse(BaseModel):
    success: bool = True
    message: str


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)


# ---------------------------------------------------------------------------
# Product images and inventory
# ---------------------------------------------------------------------------
class ProductImageCreate(BaseModel):
    image_url: str = Field(min_length=1, max_length=1000)
    alt_text: Optional[str] = Field(None, max_length=255)
    sort_order: int = Field(default=0, ge=0, le=1000)
    is_primary: bool = False

    @field_validator("image_url")
    @classmethod
    def _local_image(cls, value: str) -> str:
        local = validate_local_asset_url(value)
        if local is None:
            raise ValueError("Image URL is required.")
        return local


class ProductImageResponse(ORMModel):
    id: int
    product_id: int
    image_url: str
    alt_text: Optional[str] = None
    sort_order: int
    is_primary: bool
    created_at: datetime


class InventoryResponse(ORMModel):
    id: int
    product_id: int
    quantity: int
    reserved_quantity: int
    available_quantity: int
    low_stock_threshold: int
    reorder_level: int
    unit_cost: Optional[float] = None
    updated_at: datetime


class InventoryUpdate(BaseModel):
    quantity: Optional[int] = Field(None, ge=0)
    low_stock_threshold: Optional[int] = Field(None, ge=0)
    reorder_level: Optional[int] = Field(None, ge=0)
    unit_cost: Optional[float] = Field(None, ge=0)


class PriceUpdate(BaseModel):
    price: float = Field(gt=0)
    compare_at_price: Optional[float] = Field(None, ge=0)
    cost_price: Optional[float] = Field(None, ge=0)


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------
class CartItemAdd(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=99)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1, le=99)


class CartItemResponse(BaseModel):
    id: int
    product_id: int
    product_name: str
    shop_id: int
    shop_name: str
    image_url: Optional[str] = None
    unit: str
    unit_price: float
    quantity: int
    line_total: float
    available_stock: int
    is_available: bool

    class Config:
        from_attributes = True


class CartResponse(BaseModel):
    id: int
    items: List[CartItemResponse]
    item_count: int
    shop_count: int
    subtotal: float
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CartCheckoutRequest(BaseModel):
    shop_id: int = Field(gt=0)
    order_type: Literal["delivery", "pickup"] = "delivery"
    payment_method: Literal["cash_on_delivery"] = "cash_on_delivery"
    address_id: Optional[int] = None
    delivery_address: Optional[str] = Field(None, max_length=500)
    customer_notes: Optional[str] = Field(None, max_length=500)


# ---------------------------------------------------------------------------
# Customer addresses
# ---------------------------------------------------------------------------
class AddressBase(BaseModel):
    label: Literal["home", "work", "other"] = "home"
    line1: str = Field(min_length=1, max_length=255)
    line2: Optional[str] = Field(None, max_length=255)
    city: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=1, max_length=100)
    pincode: str = Field(pattern=r"^\d{4,10}$")
    country: str = Field(default="India", max_length=100)
    phone: Optional[str] = Field(None, max_length=50)
    is_default: bool = False


class AddressCreate(AddressBase):
    pass


class AddressUpdate(BaseModel):
    label: Optional[Literal["home", "work", "other"]] = None
    line1: Optional[str] = Field(None, min_length=1, max_length=255)
    line2: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, min_length=1, max_length=100)
    state: Optional[str] = Field(None, min_length=1, max_length=100)
    pincode: Optional[str] = Field(None, pattern=r"^\d{4,10}$")
    country: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = Field(None, max_length=50)
    is_default: Optional[bool] = None


class AddressResponse(AddressBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Reviews and notifications
# ---------------------------------------------------------------------------
class ReviewCreate(BaseModel):
    target_type: Literal["store", "product"]
    target_id: int = Field(gt=0)
    rating: float = Field(ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=500)


class ReviewResponse(ORMModel):
    id: int
    review_type: str
    store_id: Optional[int] = None
    product_id: Optional[int] = None
    customer_id: Optional[int] = None
    customer_name: Optional[str] = None
    rating: float
    comment: Optional[str] = None
    is_approved: bool
    created_at: datetime


class NotificationResponse(ORMModel):
    id: int
    user_id: int
    title: str
    message: str
    type: str
    is_read: bool
    related_entity: Optional[str] = None
    related_id: Optional[int] = None
    created_at: datetime


class UnreadCountResponse(BaseModel):
    unread: int


# ---------------------------------------------------------------------------
# Admin management
# ---------------------------------------------------------------------------
class AdminUserCreate(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["customer", "shopkeeper", "admin"] = "shopkeeper"
    phone: Optional[str] = Field(None, max_length=50)

    @field_validator("password")
    @classmethod
    def _safe_password(cls, value: str) -> str:
        return validate_user_password(value)


class AdminUserUpdate(BaseModel):
    role: Optional[Literal["customer", "shopkeeper", "admin"]] = None
    is_active: Optional[bool] = None
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)


class AdminUserResponse(UserResponse):
    role_id: Optional[int] = None


class AdminOverviewResponse(BaseModel):
    total_users: int
    total_shops: int
    total_products: int
    total_orders: int
    total_reviews: int
    pending_shops: int
    unread_notifications: int


class AdminStoreResponse(StoreResponse):
    """Admin-facing shop record with owner contact details resolved."""

    owner_full_name: Optional[str] = None
    owner_email: Optional[str] = None
    owner_phone: Optional[str] = None
    owner_joined_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AdminProductResponse(ProductResponse):
    """Admin-facing product record with owner context and computed stock state."""

    store_name: Optional[str] = None
    stock_status: str = "in_stock"  # in_stock | low_stock | out_of_stock
    approval_status: str = "pending"
    approval_rejected_reason: Optional[str] = None

    class Config:
        from_attributes = True


class ProductApprovalDecision(BaseModel):
    """Admin decision on a single product listing submitted by a shopkeeper."""

    status: Literal["approved", "rejected"]
    rejection_reason: Optional[str] = Field(None, max_length=1000)


class AdminProductUpdate(BaseModel):
    """Admin-editable listing fields. Price and stock are intentionally excluded
    so moderation cannot silently change commercial or inventory values."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)
    sku: Optional[str] = Field(None, max_length=100)
    brand: Optional[str] = Field(None, max_length=100)
    category_name: Optional[str] = Field(None, max_length=100)
    unit: Optional[str] = Field(None, max_length=50)
    is_available: Optional[bool] = None
    image_url: Optional[str] = Field(None, max_length=1000)

    @field_validator("image_url")
    @classmethod
    def _local_image(cls, value: Optional[str]) -> Optional[str]:
        return validate_local_asset_url(value)


class ProductBrief(ORMModel):
    id: int
    name: str
    price: float
    stock_quantity: int
    store_id: int
