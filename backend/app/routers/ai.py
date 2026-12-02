"""AI router: configurable LLM services, all grounded in live database data.

The service falls back to a deterministic heuristic engine when no LLM key is
configured. No endpoint returns fictitious stores, products, prices or orders.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, get_current_user_optional, require_role
from app.models.models import CustomerShoppingList, Store, User
from app.schemas.schemas import (
    AIChatRequest,
    AIChatResponse,
    AIStatusResponse,
    AIPredictiveBIResponse,
    AIComplaintAnalysisResponse,
    BudgetBasketResponse,
    ComplaintAnalysisRequest,
    GenerateShoppingListRequest,
    GenerateShoppingListResponse,
    ListCompletionResponse,
    NearbyStoreItem,
    NearbyStoresResponse,
    PersonalizedRecommendationsResponse,
    PriceComparisonResponse,
    ShopkeeperNotificationsResponse,
    StoreReviewSummary,
    SupportedLanguage,
)
from app.services.ai_service import SUPPORTED_LANGUAGES, ai_service

router = APIRouter(prefix="/ai", tags=["AI Engine"])


def _approved_store(db: Session, store_id: int) -> Store:
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")
    if not store.is_verified or store.verification_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This store is not approved for customer-facing AI results.",
        )
    return store


def _managed_store(db: Session, user: User, store_id: int) -> Store:
    """Store a shopkeeper/admin is allowed to inspect for business analytics."""
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")
    if user.role == "admin":
        return store
    own_store = db.query(Store).filter(Store.shopkeeper_id == user.id).first()
    if not own_store or own_store.id != store.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only view analytics for your own store.",
        )
    return store


@router.get("/languages", response_model=List[SupportedLanguage])
def supported_languages():
    """Languages accepted by the shopping assistant (text and voice input)."""
    return [
        SupportedLanguage(code=code, name=name)
        for code, name in SUPPORTED_LANGUAGES.items()
    ]


@router.get("/status", response_model=AIStatusResponse)
def ai_status():
    """Publicly report whether the configurable LLM is active or in fallback mode."""
    return AIStatusResponse(**ai_service.get_llm_status())


@router.post("/chat", response_model=AIChatResponse)
def chat(
    request: AIChatRequest,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    """Text/multimodal shopping assistant. Matches only live catalogue items."""
    message = request.message

    if request.list_id is not None:
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to use shopping-list context.",
            )
        shopping_list = (
            db.query(CustomerShoppingList)
            .filter(
                CustomerShoppingList.id == request.list_id,
                CustomerShoppingList.customer_id == user.id,
            )
            .first()
        )
        if not shopping_list:
            raise HTTPException(status_code=404, detail="Shopping list not found")
        list_items = ", ".join(item.name for item in shopping_list.items[:15])
        if list_items:
            message = f"{message}. Also consider items from my list: {list_items}"

    result = ai_service.chat_shopping_assistant(
        db=db,
        message=message,
        store_id=request.store_id,
        language=request.language,
        budget_limit=request.budget_limit,
        image_base64=request.image_base64,
        user_id=user.id if user else None,
        conversation_history=request.conversation_history,
    )
    return AIChatResponse(**result)


@router.get("/recommendations", response_model=PersonalizedRecommendationsResponse)
def recommendations(
    store_id: Optional[int] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Personalized suggestions from this customer's real order history."""
    if store_id is not None:
        _approved_store(db, store_id)
    return PersonalizedRecommendationsResponse(
        **ai_service.get_personalized_recommendations(db, user.id, store_id)
    )


@router.get(
    "/predictive-bi/{store_id}", response_model=AIPredictiveBIResponse
)
def predictive_bi(
    store_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    """Sales trends, demand forecasts and restock guidance for one store."""
    _managed_store(db, user, store_id)
    data = ai_service.get_shopkeeper_predictive_bi(db, store_id)
    if not data:
        raise HTTPException(status_code=404, detail="Store analytics not available")
    return AIPredictiveBIResponse(**data)


@router.get(
    "/stock-alerts/{store_id}", response_model=ShopkeeperNotificationsResponse
)
def stock_alerts(
    store_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    """Low-stock and predicted-stockout alerts for one store."""
    _managed_store(db, user, store_id)
    return ShopkeeperNotificationsResponse(
        **ai_service.get_shopkeeper_stock_alerts(db, store_id)
    )


@router.post("/analyze-complaint", response_model=AIComplaintAnalysisResponse)
def analyze_complaint(request: ComplaintAnalysisRequest):
    """Classify urgency/sentiment and propose a fair resolution."""
    result = ai_service.analyze_complaint(
        title=request.title,
        description=request.description,
        category=request.category,
    )
    return AIComplaintAnalysisResponse(**result)


@router.get("/budget-basket", response_model=BudgetBasketResponse)
def budget_basket(
    store_id: int,
    target_budget: float = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    """Build a real in-stock basket within a customer's budget."""
    _approved_store(db, store_id)
    return BudgetBasketResponse(
        **ai_service.get_budget_basket(db, store_id, target_budget)
    )


@router.get("/nearby-stores", response_model=NearbyStoresResponse)
def nearby_stores(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(10.0, ge=1, le=500),
    category_id: Optional[int] = None,
    sort_by: str = Query("distance", pattern="^(distance|rating)$"),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Approved stores within a radius, using saved real coordinates."""
    rows = ai_service.get_nearby_stores(
        db, latitude, longitude, radius_km, category_id, sort_by, limit
    )
    stores: List[NearbyStoreItem] = []
    for row in rows:
        store: Store = row["store"]
        category = store.category
        stores.append(
            NearbyStoreItem(
                store_id=store.id,
                name=store.name,
                description=store.description,
                address=store.address,
                city=store.city,
                state=store.state,
                pincode=store.pincode,
                category_name=category.name if category else None,
                category_icon=category.icon if category else None,
                logo_url=store.logo_url,
                banner_url=store.banner_url,
                latitude=store.latitude,
                longitude=store.longitude,
                rating=store.rating,
                average_rating=row.get("average_rating"),
                review_count=len(store.reviews) if store.reviews else 0,
                delivery_fee=store.delivery_fee,
                min_order_amount=store.min_order_amount,
                opens_at=store.opens_at,
                closes_at=store.closes_at,
                delivery_enabled=bool(store.delivery_enabled),
                pickup_enabled=bool(store.pickup_enabled),
                is_verified=bool(store.is_verified),
                verification_status=store.verification_status,
                distance_km=row["distance_km"],
                is_open=bool(row["is_open"]),
            )
        )
    return NearbyStoresResponse(
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km,
        sort_by=sort_by,
        total=len(stores),
        stores=stores,
    )


@router.get("/price-comparison", response_model=PriceComparisonResponse)
def price_comparison(
    product_name: str = Query(..., min_length=1, max_length=255),
    quantity: int = Query(1, ge=1, le=99),
    db: Session = Depends(get_db),
):
    """Compare a named item across live catalogues of approved stores."""
    return PriceComparisonResponse(
        **ai_service.get_price_comparison(db, product_name, quantity)
    )


@router.post(
    "/generate-shopping-list", response_model=GenerateShoppingListResponse
)
def generate_shopping_list(
    request: GenerateShoppingListRequest,
    db: Session = Depends(get_db),
):
    """Generate item suggestions from natural language using the AI engine."""
    return GenerateShoppingListResponse(
        **ai_service.generate_shopping_list(db, request.query)
    )


@router.get(
    "/list-completions/{list_id}", response_model=ListCompletionResponse
)
def list_completions(
    list_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Suggest in-stock products that complement one of this customer's lists."""
    shopping_list = (
        db.query(CustomerShoppingList)
        .filter(
            CustomerShoppingList.id == list_id,
            CustomerShoppingList.customer_id == user.id,
        )
        .first()
    )
    if not shopping_list:
        raise HTTPException(status_code=404, detail="Shopping list not found")
    return ListCompletionResponse(
        list_id=list_id,
        completions=ai_service.get_list_completions(db, list_id, user.id),
    )


@router.get("/reviews/{store_id}", response_model=StoreReviewSummary)
def store_reviews(store_id: int, db: Session = Depends(get_db)):
    """Aggregate customer ratings and comments for a store."""
    _approved_store(db, store_id)
    return StoreReviewSummary(**ai_service.get_store_reviews(db, store_id))
