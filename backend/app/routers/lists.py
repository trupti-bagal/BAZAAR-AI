"""My Lists router: CRUD, items, AI suggestions, estimate, store discovery,
templates, duplicate, cross-store comparison, add-to-cart."""

from typing import List, Literal, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_role
from app.models.models import User
from app.schemas.schemas import (
    ShoppingListCreate,
    ShoppingListUpdate,
    ShoppingListOut,
    ShoppingListItemIn,
    ShoppingListItemUpdate,
    ShoppingListItemOut,
    ShoppingListEstimateOut,
    ShoppingListSuggestResponse,
    NearbyStoresForListResponse,
    ListTemplate,
    ListCompareResponse,
    GenerateShoppingListRequest,
    GenerateShoppingListImageRequest,
)
from app.services import lists_service as ls
from app.services.ai_service import ai_service

router = APIRouter(prefix="/lists", tags=["My Lists"])


@router.get("", response_model=List[ShoppingListOut])
def get_my_lists(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    return [ls._list_out(l) for l in ls.get_lists(db, user.id)]


@router.post("", response_model=ShoppingListOut, status_code=201)
def create_list(
    data: ShoppingListCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ls.create_list(db, user.id, data.name, data.category, data.favorite)


@router.get("/templates", response_model=List[ListTemplate])
def get_templates():
    """Starter list templates matched to real catalogue products at creation."""
    return ls.get_templates()


@router.post("/from-template", response_model=ShoppingListOut, status_code=201)
def create_from_template(
    template_key: str,
    name: Optional[str] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ls.create_from_template(db, user.id, template_key, name)


@router.get("/{list_id}", response_model=ShoppingListOut)
def get_list(
    list_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    return ls._list_out(ls.get_list(db, list_id, user.id))


@router.put("/{list_id}", response_model=ShoppingListOut)
def update_list(
    list_id: int,
    data: ShoppingListUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ls.update_list(db, list_id, user.id, **data.model_dump(exclude_none=True))


@router.delete("/{list_id}", status_code=204)
def delete_list(
    list_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    ls.delete_list(db, list_id, user.id)
    return None


@router.post("/{list_id}/items", response_model=ShoppingListItemOut, status_code=201)
def add_item(
    list_id: int,
    data: ShoppingListItemIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ls.get_list(db, list_id, user.id)
    return ls.add_item(db, list_id, user.id, data)


@router.put("/{list_id}/items/{item_id}", response_model=ShoppingListItemOut)
def update_item(
    list_id: int,
    item_id: int,
    data: ShoppingListItemUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ls.update_item(db, list_id, user.id, item_id, data)


@router.post("/{list_id}/items/{item_id}/toggle", response_model=ShoppingListItemOut)
def toggle_item(
    list_id: int,
    item_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ls.toggle_item(db, list_id, user.id, item_id)


@router.delete("/{list_id}/items/{item_id}", status_code=204)
def delete_item(
    list_id: int,
    item_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ls.delete_item(db, list_id, user.id, item_id)
    return None


@router.post("/{list_id}/duplicate", response_model=ShoppingListOut, status_code=201)
def duplicate_list(
    list_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    """Reuse a previous list for repeat shopping (items reset to unchecked)."""
    return ls.duplicate_list(db, list_id, user.id)


@router.get("/{list_id}/compare", response_model=ListCompareResponse)
def compare_prices(
    list_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    """Compare every list item's live price across approved stores."""
    return ls.compare_list_prices(db, list_id, user.id)


@router.get("/{list_id}/estimate", response_model=ShoppingListEstimateOut)
def estimate(
    list_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    ls.get_list(db, list_id, user.id)
    return ls.estimate_total(db, list_id, user.id)


@router.post("/ai/generate", response_model=ShoppingListSuggestResponse)
def generate_list_from_text(
    data: GenerateShoppingListRequest,
    budget: Optional[float] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Generate list items from natural language (e.g. 'monthly groceries under ₹2000')."""
    suggestions = ls.ai_suggestions(db, data.query)
    out = []
    for s in suggestions[:12]:
        if not s.get("name"):
            continue
        cmp = ai_service.get_price_comparison(db, s["name"], quantity=1)
        entry = {
            "name": s["name"],
            "quantity": s.get("quantity", 1),
            "unit": s.get("unit", "item"),
            "category": s.get("category"),
        }
        if cmp.get("best_option"):
            entry["price"] = cmp["best_option"]["total"]
            entry["store_name"] = cmp["best_option"]["store_name"]
        if budget is not None and entry.get("price") and entry["price"] > budget:
            continue
        out.append(entry)
    return ShoppingListSuggestResponse(
        suggestions=out,
        source="heuristic",
        note=f"Generated from catalogue prices. Budget: ₹{budget}." if budget else None,
    )


@router.post("/ai/from-image", response_model=ShoppingListSuggestResponse)
def create_list_from_image(
    req: GenerateShoppingListImageRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Create a list from a photo of products (Gemini when configured)."""
    result = ai_service.generate_shopping_list_from_image(db, req.image_base64)
    items = result.get("items", [])
    if req.name and items:
        ls.create_list_with_items(
            db,
            user.id,
            req.name,
            "General",
            [(i.get("name") or "Item", int(i.get("quantity", 1))) for i in items[:20]],
        )
    return ShoppingListSuggestResponse(
        suggestions=[
            {
                "name": i.get("name"),
                "quantity": i.get("quantity", 1),
                "unit": i.get("unit", "item"),
                "category": i.get("category"),
            }
            for i in items
        ],
        source=result.get("source", "heuristic"),
        note=result.get("note"),
    )


@router.get("/ai/suggestions", response_model=ShoppingListSuggestResponse)
def ai_suggestions(
    query: str = Query(min_length=1, max_length=500),
    db: Session = Depends(get_db),
):
    items = ls.ai_suggestions(db, query)
    return ShoppingListSuggestResponse(
        suggestions=items,
        source="heuristic" if items else "empty",
        note="AI-generated starter items (Gemini when configured). Empty if nothing matched.",
    )


@router.get("/{list_id}/stores", response_model=NearbyStoresForListResponse)
def list_nearby_stores(
    list_id: int,
    latitude: float = Query(..., description="Your latitude"),
    longitude: float = Query(..., description="Your longitude"),
    radius_km: float = Query(50.0, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ls.get_list(db, list_id, user.id)
    return ls.find_nearby_stores(db, latitude, longitude, radius_km)


@router.post("/{list_id}/add-to-cart")
def add_to_cart(
    list_id: int,
    store_id: int,
    order_type: Literal["delivery", "pickup"] = "pickup",
    payment_method: Literal["cash_on_delivery"] = "cash_on_delivery",
    db: Session = Depends(get_db),
    user: User = Depends(require_role(["customer", "admin"])),
):
    """Place a real order from the list's checked items."""
    ls.get_list(db, list_id, user.id)
    return ls.add_list_to_cart(db, user, list_id, store_id, order_type, payment_method)
