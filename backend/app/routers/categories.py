"""Category router: list (public), create/update (admin)."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_role
from app.models.models import Category
from app.schemas.schemas import CategoryCreate, CategoryResponse

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get("", response_model=List[CategoryResponse])
def list_categories(db: Session = Depends(get_db)):
    """Public listing of active business categories."""
    return db.query(Category).filter(Category.is_active == True).all()


@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    cat_in: CategoryCreate,
    db: Session = Depends(get_db),
    admin=Depends(require_role(["admin"])),
):
    """Create a new business category (admin only)."""
    existing = db.query(Category).filter(
        (Category.slug == cat_in.slug) | (Category.name == cat_in.name)
    ).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category already exists")

    category = Category(**cat_in.model_dump())
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.put("/{cat_id}", response_model=CategoryResponse)
def update_category(
    cat_id: int,
    cat_in: CategoryCreate,
    db: Session = Depends(get_db),
    admin=Depends(require_role(["admin"])),
):
    """Update an existing category (admin only)."""
    category = db.query(Category).filter(Category.id == cat_id).first()
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    for key, value in cat_in.model_dump().items():
        setattr(category, key, value)

    db.commit()
    db.refresh(category)
    return category
