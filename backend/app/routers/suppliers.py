"""Supplier router: vendor directory for shopkeepers."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_role
from app.models.models import Supplier, Store, User
from app.schemas.schemas import SupplierCreate, SupplierResponse

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


@router.get("", response_model=List[SupplierResponse])
def get_suppliers(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """List suppliers for the logged-in shopkeeper's store."""
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        return []
    return db.query(Supplier).filter(Supplier.store_id == store.id).all()


@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
def create_supplier(
    supp_in: SupplierCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Add a supplier to the shopkeeper's store."""
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Create a store before adding suppliers")

    supplier = Supplier(store_id=store.id, **supp_in.model_dump())
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


@router.delete("/{supplier_id}", status_code=status.HTTP_200_OK)
def delete_supplier(
    supplier_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Delete a supplier from the shopkeeper's store."""
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")

    supplier = (
        db.query(Supplier)
        .filter(Supplier.id == supplier_id, Supplier.store_id == store.id)
        .first()
    )
    if not supplier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")

    db.delete(supplier)
    db.commit()
    return {"message": "Supplier record removed", "id": supplier_id}
