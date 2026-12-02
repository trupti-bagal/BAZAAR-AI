"""Pydantic schemas for request/response validation and serialization.

Organized by domain: auth, categories, stores, products, orders, complaints,
suppliers, AI, analytics, offers, wishlist, delivery, lists.
"""

from datetime import datetime
from typing import List, Optional, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.security import validate_password_bytes


def validate_user_password(value: str) -> str:
    """Reject passwords that bcrypt would silently truncate."""
    return validate_password_bytes(value)


def validate_local_asset_url(value: Optional[str]) -> Optional[str]:
    """Accept only local library paths such as /images/products/amul-taaza.jpg."""
    if value is None:
        return None
    candidate = value.strip()
    if not candidate or not candidate.startswith("/") or candidate.startswith("//"):
        raise ValueError("Image URL must be a local path beginning with '/'.")
    return candidate


# ---------------------------------------------------------------------------
# User & Auth
# ---------------------------------------------------------------------------
class UserBase(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    full_name: str = Field(min_length=2, max_length=255)
    role: str = "customer"  # customer | shopkeeper | admin
    phone: Optional[str] = Field(None, max_length=50)


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)
    role: str = "customer"  # validated below; no silent coercion

    @field_validator("password")
    @classmethod
    def _safe_password(cls, value: str) -> str:
        return validate_user_password(value)

    @field_validator("role")
    @classmethod
    def _known_role(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"customer", "shopkeeper", "admin"}:
            raise ValueError("Role must be customer, shopkeeper or admin")
        return normalized


class UserLogin(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=1, max_length=128)

    @field_validator("password")
    @classmethod
    def _safe_password(cls, value: str) -> str:
        return validate_user_password(value)


class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------
class CategoryBase(BaseModel):
    name: str
    slug: str
    icon: str = "Store"
    description: Optional[str] = None
    is_active: bool = True


class CategoryCreate(CategoryBase):
    pass


class CategoryResponse(CategoryBase):
    id: int

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Stores
# ---------------------------------------------------------------------------
class StoreBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    category_id: int = Field(gt=0)
    description: Optional[str] = Field(None, max_length=2000)
    address: str = Field(min_length=1, max_length=255)
    city: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=1, max_length=100)
    pincode: str = Field(min_length=1, max_length=20)
    phone: str = Field(min_length=1, max_length=50)
    email: Optional[str] = Field(None, max_length=255)
    banner_url: Optional[str] = None
    logo_url: Optional[str] = None
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    opens_at: Optional[str] = "08:00 AM"
    closes_at: Optional[str] = "10:00 PM"
    delivery_enabled: bool = True
    pickup_enabled: bool = True
    min_order_amount: float = Field(0.0, ge=0)
    delivery_fee: float = Field(30.0, ge=0)


class StoreCreate(StoreBase):
    @field_validator("banner_url", "logo_url")
    @classmethod
    def _local_images(cls, value: Optional[str]) -> Optional[str]:
        return validate_local_asset_url(value)


class StoreUpdate(BaseModel):
    """Editable shop fields. Unknown keys are rejected instead of silently ignored."""

    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    category_id: Optional[int] = Field(None, gt=0)
    description: Optional[str] = Field(None, max_length=2000)
    address: Optional[str] = Field(None, min_length=1, max_length=255)
    city: Optional[str] = Field(None, min_length=1, max_length=100)
    state: Optional[str] = Field(None, min_length=1, max_length=100)
    pincode: Optional[str] = Field(None, min_length=1, max_length=20)
    phone: Optional[str] = Field(None, min_length=1, max_length=50)
    email: Optional[str] = Field(None, max_length=255)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    banner_url: Optional[str] = None
    logo_url: Optional[str] = None
    opens_at: Optional[str] = None
    closes_at: Optional[str] = None
    delivery_enabled: Optional[bool] = None
    pickup_enabled: Optional[bool] = None
    min_order_amount: Optional[float] = Field(None, ge=0)
    delivery_fee: Optional[float] = Field(None, ge=0)

    @model_validator(mode="before")
    @classmethod
    def _ignore_response_only_fields(cls, values):
        """Allow a saved GET response to be submitted without touching server fields."""
        if not isinstance(values, dict):
            return values
        server_managed = {
            "id",
            "shopkeeper_id",
            "rating",
            "average_rating",
            "review_count",
            "is_verified",
            "verification_status",
            "rejection_reason",
            "created_at",
            "updated_at",
            "category_name",
            "category_icon",
            "distance_km",
        }
        return {key: value for key, value in values.items() if key not in server_managed}

    @field_validator("name", "address", "city", "state", "pincode", "phone")
    @classmethod
    def _required_text_not_null(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            raise ValueError("Use a non-empty value; null is not allowed.")
        return value

    @field_validator("banner_url", "logo_url")
    @classmethod
    def _local_images(cls, value: Optional[str]) -> Optional[str]:
        return validate_local_asset_url(value)


class StoreVerifyRequest(BaseModel):
    status: Literal["approved", "rejected"]
    rejection_reason: Optional[str] = None


class StoreResponse(StoreBase):
    id: int
    shopkeeper_id: int
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    rating: Optional[float] = None
    average_rating: Optional[float] = None
    review_count: int = 0
    is_verified: bool
    verification_status: str
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    category_name: Optional[str] = None
    category_icon: Optional[str] = None
    distance_km: Optional[float] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------
class ProductBase(BaseModel):
    name: str
    description: Optional[str] = None
    sku: Optional[str] = None
    brand: Optional[str] = None
    category_name: Optional[str] = None
    price: float = Field(ge=0)
    compare_at_price: Optional[float] = None
    cost_price: Optional[float] = None
    stock_quantity: int = Field(default=0, ge=0)
    low_stock_threshold: int = Field(default=5, ge=0)
    is_available: bool = True
    image_url: Optional[str] = None
    unit: str = "item"


class ProductCreate(ProductBase):
    store_id: Optional[int] = None

    @field_validator("image_url")
    @classmethod
    def _local_image(cls, value: Optional[str]) -> Optional[str]:
        return validate_local_asset_url(value)


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    sku: Optional[str] = None
    category_name: Optional[str] = None
    price: Optional[float] = Field(None, ge=0)
    compare_at_price: Optional[float] = None
    cost_price: Optional[float] = None
    stock_quantity: Optional[int] = Field(None, ge=0)
    low_stock_threshold: Optional[int] = Field(None, ge=0)
    is_available: Optional[bool] = None
    image_url: Optional[str] = None
    unit: Optional[str] = None

    @field_validator("image_url")
    @classmethod
    def _local_image(cls, value: Optional[str]) -> Optional[str]:
        return validate_local_asset_url(value)


class ProductResponse(ProductBase):
    id: int
    store_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    approval_status: str = "pending"
    approval_rejected_reason: Optional[str] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------
class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(ge=1)


OrderType = Literal["delivery", "pickup"]
OrderStatus = Literal[
    "placed", "confirmed", "preparing", "ready", "out_for_delivery",
    "delivered", "cancelled", "rejected",
]


class OrderCreate(BaseModel):
    store_id: int
    items: List[OrderItemCreate] = Field(min_length=1)
    order_type: OrderType = "delivery"
    payment_method: Literal["cash_on_delivery"] = "cash_on_delivery"
    delivery_address: Optional[str] = None
    customer_notes: Optional[str] = None


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
    shopkeeper_notes: Optional[str] = None


class OrderItemResponse(BaseModel):
    id: int
    product_id: Optional[int] = None
    product_name: str
    unit_price: float
    quantity: int
    total_price: float
    unit: str

    class Config:
        from_attributes = True


class OrderResponse(BaseModel):
    id: int
    order_number: str
    customer_id: int
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    store_id: int
    store_name: Optional[str] = None
    store_phone: Optional[str] = None
    store_address: Optional[str] = None
    subtotal: float
    delivery_fee: float
    discount: float
    total_amount: float
    status: str
    order_type: str
    payment_method: str
    payment_status: str
    payment_ref: Optional[str] = None
    delivery_address: Optional[str] = None
    customer_notes: Optional[str] = None
    shopkeeper_notes: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    items: List[OrderItemResponse] = []

    class Config:
        from_attributes = True


class AdminOrderResponse(OrderResponse):
    """Order record enriched with customer and shop contact details for admins."""

    customer_email: Optional[str] = None
    store_email: Optional[str] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Complaints
# ---------------------------------------------------------------------------
class ComplaintCreate(BaseModel):
    order_id: Optional[int] = None
    store_id: Optional[int] = None
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=2000)
    category: str = "general"
    image_url: Optional[str] = None
    severity: Optional[str] = "medium"
    image_base64: Optional[str] = None


class ComplaintStatusUpdate(BaseModel):
    status: str
    resolution_notes: Optional[str] = None
    escalate_to_admin: Optional[bool] = None


class ComplaintResponse(BaseModel):
    id: int
    customer_id: int
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    order_id: Optional[int] = None
    store_id: Optional[int] = None
    store_name: Optional[str] = None
    title: str
    description: str
    category: str
    status: str
    severity: Optional[str] = "medium"
    image_url: Optional[str] = None
    ai_suggested_resolution: Optional[str] = None
    escalated_to_admin: bool = False
    resolution_notes: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Suppliers
# ---------------------------------------------------------------------------
class SupplierBase(BaseModel):
    name: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    products_supplied: Optional[str] = None


class SupplierCreate(SupplierBase):
    pass


class SupplierResponse(SupplierBase):
    id: int
    store_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# AI Engine
# ---------------------------------------------------------------------------
class AIChatRequest(BaseModel):
    message: str = Field(max_length=1000)
    store_id: Optional[int] = None
    list_id: Optional[int] = None  # shopping-list context
    language: str = "en"  # en | hi | mr | gu | kn | pa | bn | te | ta
    image_base64: Optional[str] = Field(default=None, max_length=6_000_000)
    budget_limit: Optional[float] = Field(None, ge=0)
    conversation_history: Optional[List[dict]] = None


class AIItemMatch(BaseModel):
    product_id: int
    product_name: str
    price: float
    quantity: int = 1
    stock_quantity: int
    unit: str = "item"
    is_available: bool = True
    alternative_product_id: Optional[int] = None
    alternative_name: Optional[str] = None
    alternative_price: Optional[float] = None
    brand: Optional[str] = None
    image_url: Optional[str] = None
    store_name: Optional[str] = None


class AIChatResponse(BaseModel):
    response_text: str
    language: str
    items: List[AIItemMatch] = []
    total_subtotal: float = 0.0
    budget_limit: Optional[float] = None
    is_within_budget: bool = True
    budget_feedback: Optional[str] = None
    suggested_replies: List[str] = []
    personalization_context: Optional[str] = None
    source: str = "heuristic"  # ai (LLM) or heuristic fallback
    # Honest delivery state: ai | catalogue_assistant | ai_unavailable
    ai_status: str = "catalogue_assistant"
    notice: Optional[str] = None


class AIStatusResponse(BaseModel):
    configured: bool
    provider: str
    model: str
    mode: str  # llm | catalogue_fallback
    notice: str
    degraded: bool = False


class PersonalizedRecommendationItem(BaseModel):
    id: int
    name: str
    price: float
    unit: str
    category: Optional[str] = None
    reason: str
    stock_quantity: int


class PersonalizedRecommendationsResponse(BaseModel):
    store_id: Optional[int] = None
    store_name: Optional[str] = None
    customer_id: Optional[int] = None
    source: str = "personalized"
    avg_order_value: Optional[float] = None
    recommendations: List[PersonalizedRecommendationItem] = []
    complementary_products: List[PersonalizedRecommendationItem] = []
    past_orders_summary: List[dict] = []


class ShopkeeperNotificationItem(BaseModel):
    notification_type: str  # low_stock | predicted_stockout | delist_risk
    severity: str  # high | medium | low
    product_id: int
    product_name: str
    current_stock: int
    low_stock_threshold: int
    predicted_days_out: Optional[float] = None
    forecast_demand_7d: Optional[float] = None
    message: str


class ShopkeeperNotificationsResponse(BaseModel):
    store_id: int
    store_name: str
    total_low_stock: int
    total_predicted_stockouts: int
    notifications: List[ShopkeeperNotificationItem] = []


class AIPredictiveBIResponse(BaseModel):
    store_id: int
    store_name: str
    sales_velocity_score: str
    sales_trend: str = "steady"
    total_active_orders: int = 0
    daily_sales_series: List[dict] = []
    category_breakdown: List[dict] = []
    fast_moving_products: List[dict] = []
    slow_moving_products: List[dict] = []
    demand_forecast_7d: List[dict] = []
    restock_recommendations: List[dict] = []
    strategic_insights: List[str] = []
    forecast_note: Optional[str] = None


class AIComplaintAnalysisResponse(BaseModel):
    category: str
    urgency: str  # low | medium | high | critical
    sentiment: str  # frustrated | dissatisfied | neutral
    suggested_resolution: str
    should_escalate_to_admin: bool


# ---------------------------------------------------------------------------
# Part 3: Nearby stores, reviews, offers, wishlist, delivery
# ---------------------------------------------------------------------------
class NearbyStoreItem(BaseModel):
    store_id: int
    name: str
    description: Optional[str]
    address: str
    city: str
    state: str
    pincode: str
    category_name: Optional[str] = None
    category_icon: Optional[str] = None
    logo_url: Optional[str] = None
    banner_url: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    rating: Optional[float] = None
    average_rating: Optional[float] = None
    review_count: int = 0
    delivery_fee: float
    min_order_amount: float
    opens_at: Optional[str] = None
    closes_at: Optional[str] = None
    delivery_enabled: bool
    pickup_enabled: bool
    is_verified: bool
    verification_status: str
    distance_km: float
    is_open: bool


class NearbyStoresResponse(BaseModel):
    latitude: float
    longitude: float
    radius_km: float
    sort_by: str
    total: int
    stores: List[NearbyStoreItem]


class StoreReviewCreate(BaseModel):
    rating: float = Field(ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=500)


class StoreReviewResponse(BaseModel):
    id: int
    store_id: int
    customer_id: Optional[int]
    rating: float
    comment: Optional[str]
    customer_name: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class StoreReviewSummary(BaseModel):
    store_id: int
    average_rating: Optional[float]
    review_count: int
    reviews: List[StoreReviewResponse]


class StoreOfferResponse(BaseModel):
    id: int
    store_id: int
    store_name: Optional[str]
    title: str
    description: Optional[str]
    discount_percent: Optional[float]
    product_id: Optional[int]
    product_name: Optional[str]
    valid_until: Optional[datetime]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class StoreOfferCreate(BaseModel):
    store_id: int
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=2000)
    discount_percent: Optional[float] = Field(None, ge=0, le=100)
    product_id: Optional[int] = None
    valid_until: Optional[datetime] = None


class CustomerWishlistItem(BaseModel):
    id: int
    store_id: int
    product_id: int
    added_at: datetime
    product: ProductResponse

    class Config:
        from_attributes = True


class PriceComparisonStoreResult(BaseModel):
    product_id: int
    product_name: str
    unit: str
    store_id: int
    store_name: str
    city: Optional[str]
    price: float
    total: float
    stock_quantity: int
    is_available: bool


class PriceComparisonResponse(BaseModel):
    product: str
    quantity: int
    stores: List[PriceComparisonStoreResult]
    best_option: Optional[dict]
    note: Optional[str]


# ---------------------------------------------------------------------------
# Part 4: My Lists
# ---------------------------------------------------------------------------
class ShoppingListCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: Optional[str] = Field(None, max_length=100)
    favorite: bool = False


class ShoppingListUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    category: Optional[str] = None
    favorite: Optional[bool] = None


class ShoppingListItemIn(BaseModel):
    product_id: Optional[int] = None
    name: Optional[str] = Field(None, max_length=255)
    quantity: int = Field(default=1, ge=1)
    notes: Optional[str] = Field(None, max_length=500)
    checked: bool = False


class ShoppingListItemUpdate(BaseModel):
    quantity: Optional[int] = Field(None, ge=1)
    checked: Optional[bool] = None
    notes: Optional[str] = None


class ShoppingListItemOut(BaseModel):
    id: int
    product_id: Optional[int] = None
    name: str
    quantity: int
    checked: bool
    notes: Optional[str] = None
    product_name: Optional[str] = None
    unit: Optional[str] = None
    price: Optional[float] = None
    stock_quantity: Optional[int] = None
    is_available: bool = True


class ShoppingListOut(BaseModel):
    id: int
    name: str
    category: Optional[str] = None
    favorite: bool = False
    created_at: datetime
    updated_at: datetime
    item_count: int = 0
    items: List[ShoppingListItemOut] = []


class ShoppingListEstimateOut(BaseModel):
    list_id: int
    total: float
    checked_total: float
    all_total: float
    items: List[dict] = []


class ShoppingListSuggestResponse(BaseModel):
    suggestions: List[dict] = []
    source: str = "heuristic"
    note: Optional[str] = None


class NearbyStoresForListResponse(BaseModel):
    latitude: float
    longitude: float
    radius_km: float
    total: int
    stores: List[dict] = []


class ListTemplateItem(BaseModel):
    name: str
    quantity: int = 1
    category: Optional[str] = None


class ListTemplate(BaseModel):
    key: str
    name: str
    description: str
    category: Optional[str] = None
    items: List[ListTemplateItem] = []


class ListCompareResponse(BaseModel):
    list_id: int
    items: List[dict] = []
    best_store_id: Optional[int] = None
    best_store_name: Optional[str] = None
    best_total: Optional[float] = None
    note: str = "Prices from live catalogues of approved stores."


# ---------------------------------------------------------------------------
# Part 3: Delivery tracking
# ---------------------------------------------------------------------------
class DeliveryTrackerEventResponse(BaseModel):
    id: int
    event_type: str
    latitude: Optional[float]
    longitude: Optional[float]
    note: Optional[str]
    created_at: datetime


class DeliveryTrackerResponse(BaseModel):
    id: int
    order_id: int
    customer_id: int
    store_id: int
    store_name: Optional[str]
    status: str
    store_latitude: Optional[float]
    store_longitude: Optional[float]
    customer_latitude: Optional[float]
    customer_longitude: Optional[float]
    partner_latitude: Optional[float]
    partner_longitude: Optional[float]
    partner_name: Optional[str]
    partner_phone: Optional[str]
    estimated_arrival_at: Optional[datetime]
    eta_label: Optional[str]
    notes: Optional[str]
    events: List[DeliveryTrackerEventResponse] = []

    class Config:
        from_attributes = True


class DeliveryTrackerUpdate(BaseModel):
    status: Optional[str] = None  # on_the_way | in_transit | arriving | delivered | cancelled
    partner_latitude: Optional[float] = None
    partner_longitude: Optional[float] = None
    partner_name: Optional[str] = None
    partner_phone: Optional[str] = None
    eta_label: Optional[str] = None
    estimated_arrival_at: Optional[datetime] = None
    note: Optional[str] = None


# ---------------------------------------------------------------------------
# Shopping list generation (AI)
# ---------------------------------------------------------------------------
class GenerateShoppingListRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)


class GenerateShoppingListResponse(BaseModel):
    items: List[dict]
    source: str  # ai | heuristic
    note: Optional[str] = None


class GenerateShoppingListImageRequest(BaseModel):
    image_base64: str
    name: Optional[str] = None


# ---------------------------------------------------------------------------
# AI budget basket & list completions
# ---------------------------------------------------------------------------
class BudgetBasketItem(BaseModel):
    product_id: int
    name: str
    price: float
    unit: str
    category: Optional[str] = None
    image_url: Optional[str] = None
    stock_quantity: int


class BudgetBasketResponse(BaseModel):
    target_budget: float
    total_spent: float
    remaining_balance: float
    basket_items: List[BudgetBasketItem] = []


class ListCompletionItem(BaseModel):
    product_id: int
    name: str
    brand: Optional[str] = None
    price: float
    unit: str
    stock_quantity: int
    image_url: Optional[str] = None
    store_id: int
    store_name: Optional[str] = None
    is_available: bool = True
    reason: str


class ListCompletionResponse(BaseModel):
    list_id: int
    completions: List[ListCompletionItem] = []


class SupportedLanguage(BaseModel):
    code: str
    name: str


class ComplaintAnalysisRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=2000)
    category: str = "general"
