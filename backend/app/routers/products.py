"""Product router: catalogue listing, CRUD, low-stock."""

from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.logging_config import logger
from app.core.responses import (
    PaginatedResponse,
    PaginationParams,
    paginate,
    pagination_params,
)
from app.core.security import get_current_user_optional, require_role
from app.models.models import Product, ProductImage, Store, User
from app.schemas.schemas import ProductCreate, ProductUpdate, ProductResponse
from app.schemas.stage2 import (
    AdminProductResponse,
    AdminProductUpdate,
    InventoryResponse,
    InventoryUpdate,
    PriceUpdate,
    ProductApprovalDecision,
    ProductImageCreate,
    ProductImageResponse,
)
from app.services.inventory_service import (
    ensure_inventory,
    inventory_response_dict,
    sync_product_to_inventory,
)

router = APIRouter(prefix="/products", tags=["Products"])

STOCK_STATUS_VALUES = ("in_stock", "low_stock", "out_of_stock")


def _stock_status(product: Product) -> str:
    """Derive a simple stock state for moderation views."""
    if product.stock_quantity <= 0:
        return "out_of_stock"
    if product.stock_quantity <= product.low_stock_threshold:
        return "low_stock"
    return "in_stock"


def _admin_product_payload(product: Product) -> AdminProductResponse:
    response = AdminProductResponse(
        **{
            "id": product.id,
            "store_id": product.store_id,
            "name": product.name,
            "description": product.description,
            "sku": product.sku,
            "brand": product.brand,
            "category_name": product.category_name,
            "price": product.price,
            "compare_at_price": product.compare_at_price,
            "cost_price": product.cost_price,
            "stock_quantity": product.stock_quantity,
            "low_stock_threshold": product.low_stock_threshold,
            "is_available": product.is_available,
            "image_url": product.image_url,
            "unit": product.unit or "item",
            "created_at": product.created_at,
            "updated_at": product.updated_at,
        }
    )
    response.store_name = product.store.name if product.store else None
    response.stock_status = _stock_status(product)
    response.approval_status = product.approval_status or "pending"
    response.approval_rejected_reason = product.approval_rejected_reason
    return response


def _visible_product_query(db: Session, current_user: Optional[User]):
    """Public readers see only approved-store products; owners and admins see more."""
    query = db.query(Product).join(Store, Product.store_id == Store.id)
    if current_user and current_user.role == "admin":
        return query
    if current_user and current_user.role == "shopkeeper":
        return query.filter(
            or_(
                and_(
                    Store.is_verified.is_(True),
                    Store.verification_status == "approved",
                ),
                Store.shopkeeper_id == current_user.id,
            )
        )
    return query.filter(
        Store.is_verified.is_(True),
        Store.verification_status == "approved",
        Product.approval_status == "approved",
    )


@router.get("", response_model=PaginatedResponse[ProductResponse])
def list_products(
    store_id: Optional[int] = None,
    category_name: Optional[str] = None,
    search: Optional[str] = None,
    available_only: bool = False,
    stock_status: Optional[str] = Query(None, description="Stock state filter: in_stock, low_stock or out_of_stock"),
    min_price: Optional[float] = Query(None, ge=0),
    max_price: Optional[float] = Query(None, ge=0),
    pagination: PaginationParams = Depends(pagination_params),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Search and filter the publicly visible catalogue with pagination."""
    if stock_status is not None and stock_status not in STOCK_STATUS_VALUES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="stock_status must be one of: in_stock, low_stock, out_of_stock")

    query = _visible_product_query(db, current_user)

    if store_id:
        query = query.filter(Product.store_id == store_id)
    if category_name:
        query = query.filter(Product.category_name.ilike(category_name))
    if available_only:
        query = query.filter(Product.is_available.is_(True), Product.stock_quantity > 0)
    if stock_status == "in_stock":
        query = query.filter(Product.stock_quantity > Product.low_stock_threshold)
    elif stock_status == "low_stock":
        query = query.filter(Product.stock_quantity > 0, Product.stock_quantity <= Product.low_stock_threshold)
    elif stock_status == "out_of_stock":
        query = query.filter(Product.stock_quantity <= 0)
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)
    if search:
        search_filter = f"%{search.strip()}%"
        query = query.filter(
            (Product.name.ilike(search_filter))
            | (Product.description.ilike(search_filter))
            | (Product.sku.ilike(search_filter))
            | (Product.brand.ilike(search_filter))
        )

    sort_columns = {
        "name": Product.name,
        "price": Product.price,
        "stock_quantity": Product.stock_quantity,
        "created_at": Product.created_at,
    }
    sort_column = sort_columns.get(pagination.sort_by or "name", Product.name)
    query = query.order_by(
        sort_column.desc() if pagination.sort_order == "desc" else sort_column.asc()
    )
    items, meta = paginate(query, pagination)
    return {"success": True, "data": items, "meta": meta}


@router.get("/store/low-stock", response_model=List[ProductResponse])
def get_low_stock_products(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Products at or below their low-stock threshold for the shopkeeper's store."""
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found for this shopkeeper")

    return (
        db.query(Product)
        .filter(Product.store_id == store.id, Product.stock_quantity <= Product.low_stock_threshold)
        .order_by(Product.stock_quantity.asc())
        .all()
    )


@router.get("/admin/low-stock", response_model=List[AdminProductResponse])
def get_admin_low_stock_products(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Platform-wide low-stock listings for the admin moderation queue."""
    return [
        _admin_product_payload(product)
        for product in (
            db.query(Product)
            .filter(Product.stock_quantity <= Product.low_stock_threshold)
            .order_by(Product.stock_quantity.asc())
            .all()
        )
    ]


@router.put("/admin/{product_id}", response_model=AdminProductResponse)
def update_product_admin(
    product_id: int,
    prod_in: AdminProductUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Admin correction of product listing details. Price and stock stay untouched."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    update_data = prod_in.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(product, field, val)

    db.commit()
    db.refresh(product)
    logger.info("Admin id=%s updated product id=%s fields=%s", admin.id, product_id, sorted(update_data))
    return _admin_product_payload(product)


@router.put("/admin/{product_id}/availability", response_model=AdminProductResponse)
def update_product_availability_admin(
    product_id: int,
    payload: AdminProductUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Activate or deactivate a product listing without touching price or stock."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    is_available = payload.is_available
    if is_available is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="is_available is required")
    product.is_available = is_available

    db.commit()
    db.refresh(product)
    logger.info("Admin id=%s availability=%s for product id=%s", admin.id, is_available, product_id)
    return _admin_product_payload(product)


@router.put("/admin/{product_id}/approval", response_model=AdminProductResponse)
def update_product_approval_admin(
    product_id: int,
    decision: ProductApprovalDecision,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Approve or reject an individual product listing (admin moderation)."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    if decision.status == "approved":
        product.approval_status = "approved"
        product.approval_rejected_reason = None
    else:
        product.approval_status = "rejected"
        product.approval_rejected_reason = decision.rejection_reason

    db.commit()
    db.refresh(product)
    logger.info("Admin id=%s approval=%s product_id=%s", admin.id, decision.status, product_id)
    return _admin_product_payload(product)


@router.delete("/admin/{product_id}", status_code=status.HTTP_200_OK)
def delete_product_admin(
    product_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """Remove an inappropriate or duplicate product listing (admin moderation)."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    db.delete(product)
    db.commit()
    logger.info("Admin id=%s deleted product id=%s", admin.id, product_id)
    return {"success": True, "message": "Product removed", "id": product_id}


@router.get("/{product_id}", response_model=ProductResponse)
def get_product_details(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Public product details, hidden unless the product's store is approved."""
    product = _visible_product_query(db, current_user).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    prod_in: ProductCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Add a product to the shopkeeper's store catalogue."""
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please complete store profile onboarding before adding products",
        )

    data = prod_in.model_dump()
    data["store_id"] = store.id

    product = Product(**data)
    product.approval_status = (
        "approved"
        if (store.is_verified and store.verification_status == "approved")
        else "pending"
    )
    product.approval_rejected_reason = None
    db.add(product)
    db.flush()
    sync_product_to_inventory(db, product)
    if product.image_url:
        db.add(
            ProductImage(
                product_id=product.id,
                image_url=product.image_url,
                alt_text=product.name,
                sort_order=0,
                is_primary=True,
            )
        )
    db.commit()
    db.refresh(product)
    logger.info("Product created id=%s shop_id=%s by user_id=%s", product.id, store.id, current_user.id)
    return product


@router.put("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    prod_in: ProductUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Update a product owned by the shopkeeper's store."""
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.store_id == store.id)
        .first()
    )
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or not owned by your store",
        )

    update_data = prod_in.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(product, field, val)

    sync_product_to_inventory(db, product)
    db.commit()
    db.refresh(product)
    return product


@router.delete("/{product_id}", status_code=status.HTTP_200_OK)
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Remove a product from the shopkeeper's catalogue."""
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.store_id == store.id)
        .first()
    )
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or not owned by your store",
        )

    db.delete(product)
    db.commit()
    logger.info("Product deleted id=%s by user_id=%s", product_id, current_user.id)
    return {"success": True, "message": "Product removed successfully", "id": product_id}


# ---------------------------------------------------------------------------
# Product images, inventory and price management
# ---------------------------------------------------------------------------
def _owned_product(db: Session, product_id: int, user: User) -> Product:
    store = db.query(Store).filter(Store.shopkeeper_id == user.id).first()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found for this shopkeeper")
    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.store_id == store.id)
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="Product not found or not owned by your store")
    return product


@router.get("/{product_id}/images", response_model=List[ProductImageResponse])
def list_product_images(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Gallery of a publicly visible product; owners/admins may view their own."""
    product = _visible_product_query(db, current_user).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product.images


@router.post(
    "/{product_id}/images",
    response_model=ProductImageResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_product_image(
    product_id: int,
    image_in: ProductImageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    product = _owned_product(db, product_id, current_user)
    if image_in.is_primary:
        for existing in product.images:
            existing.is_primary = False
    image = ProductImage(product_id=product.id, **image_in.model_dump())
    db.add(image)
    db.commit()
    db.refresh(image)
    return image


@router.delete("/{product_id}/images/{image_id}")
def delete_product_image(
    product_id: int,
    image_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    product = _owned_product(db, product_id, current_user)
    image = (
        db.query(ProductImage)
        .filter(ProductImage.id == image_id, ProductImage.product_id == product.id)
        .first()
    )
    if not image:
        raise HTTPException(status_code=404, detail="Product image not found")
    db.delete(image)
    db.commit()
    return {"success": True, "message": "Product image removed", "id": image_id}


@router.get("/{product_id}/inventory", response_model=InventoryResponse)
def get_inventory(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    inventory = ensure_inventory(db, product)
    db.commit()
    db.refresh(inventory)
    return inventory_response_dict(inventory)


@router.put("/{product_id}/inventory", response_model=InventoryResponse)
def update_inventory(
    product_id: int,
    inventory_in: InventoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    product = _owned_product(db, product_id, current_user)
    inventory = ensure_inventory(db, product)

    data = inventory_in.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(inventory, field, value)

    if "quantity" in data:
        product.stock_quantity = inventory.quantity
        product.is_available = inventory.quantity > 0
    if "low_stock_threshold" in data:
        product.low_stock_threshold = inventory.low_stock_threshold
    if "unit_cost" in data and inventory.unit_cost is not None:
        product.cost_price = inventory.unit_cost

    db.commit()
    db.refresh(inventory)
    return inventory_response_dict(inventory)


@router.put("/{product_id}/price", response_model=ProductResponse)
def update_product_price(
    product_id: int,
    price_in: PriceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    product = _owned_product(db, product_id, current_user)
    if (
        price_in.compare_at_price is not None
        and price_in.compare_at_price < price_in.price
    ):
        raise HTTPException(
            status_code=400,
            detail="compare_at_price cannot be lower than the selling price.",
        )
    product.price = price_in.price
    product.compare_at_price = price_in.compare_at_price
    product.cost_price = price_in.cost_price
    db.commit()
    db.refresh(product)
    logger.info("Price updated product_id=%s price=%s", product_id, price_in.price)
    return product
