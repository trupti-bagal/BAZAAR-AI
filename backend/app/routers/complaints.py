"""Complaint router: submit, history, status lifecycle, escalation."""

from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_role
from app.models.models import Complaint, Order, Store, User
from app.schemas.schemas import ComplaintCreate, ComplaintStatusUpdate, ComplaintResponse
from app.services.ai_service import ai_service
from app.services.file_storage import save_base64_image

router = APIRouter(prefix="/complaints", tags=["Complaints"])

VALID_COMPLAINT_STATUSES = {"open", "under_review", "resolved", "closed", "rejected"}
VALID_TRANSITIONS = {
    "open": {"open", "under_review", "resolved", "closed", "rejected"},
    "under_review": {"open", "under_review", "resolved", "closed", "rejected"},
    "resolved": {"open", "closed", "rejected"},
    "closed": {"open", "rejected"},
    "rejected": {"open"},
}


def enrich_complaint(c: Complaint) -> dict:
    return {
        "id": c.id,
        "customer_id": c.customer_id,
        "customer_name": c.customer.full_name if c.customer else "Customer",
        "customer_email": c.customer.email if c.customer else None,
        "order_id": c.order_id,
        "store_id": c.store_id,
        "store_name": c.store.name if c.store else None,
        "title": c.title,
        "description": c.description,
        "category": c.category,
        "status": c.status,
        "severity": getattr(c, "severity", "medium") or "medium",
        "image_url": getattr(c, "image_url", None),
        "ai_suggested_resolution": getattr(c, "ai_suggested_resolution", None),
        "escalated_to_admin": bool(getattr(c, "escalated_to_admin", False)),
        "resolution_notes": c.resolution_notes,
        "created_at": c.created_at,
        "resolved_at": c.resolved_at,
    }


def _check_own_store(db: Session, current_user: User) -> Store:
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found for this shopkeeper")
    return store


@router.post("", response_model=ComplaintResponse, status_code=status.HTTP_201_CREATED)
def submit_complaint(
    comp_in: ComplaintCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer", "admin"])),
):
    """Submit a complaint with text, optional voice transcription, and/or image evidence.

    An order reference may only be used by the customer who placed it (admins
    retain platform-wide access). The store linked to the order is used so a
    caller cannot claim an unrelated store.
    """
    store_id = comp_in.store_id
    if comp_in.order_id is not None:
        order = db.query(Order).filter(Order.id == comp_in.order_id).first()
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        if current_user.role == "customer" and order.customer_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only reference your own orders in a complaint",
            )
        if store_id is not None and store_id != order.store_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="store_id must match the referenced order's store",
            )
        store_id = order.store_id

    image_url = comp_in.image_url
    if not image_url and comp_in.image_base64:
        try:
            image_url = save_base64_image(comp_in.image_base64, "complaints")
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    ai_resolution = (
        ai_service.analyze_complaint(comp_in.title, comp_in.description, comp_in.category).get("suggested_resolution")
        or f"Automated recommendation: Review item '{comp_in.title}'. If damaged or delayed, offer store credit refund."
    )

    complaint = Complaint(
        customer_id=current_user.id,
        order_id=comp_in.order_id,
        store_id=store_id,
        title=comp_in.title,
        description=comp_in.description,
        category=comp_in.category,
        severity=comp_in.severity or "medium",
        image_url=image_url,
        ai_suggested_resolution=ai_resolution,
        escalated_to_admin=(comp_in.severity == "critical"),
        status="open",
    )
    db.add(complaint)
    db.commit()
    db.refresh(complaint)
    return enrich_complaint(complaint)


@router.get("/my", response_model=List[ComplaintResponse])
def get_my_complaints(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Customer's submitted complaints (newest first)."""
    complaints = (
        db.query(Complaint)
        .filter(Complaint.customer_id == current_user.id)
        .order_by(Complaint.created_at.desc())
        .all()
    )
    return [enrich_complaint(c) for c in complaints]


@router.get("/store", response_model=List[ComplaintResponse])
def get_store_complaints(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper"])),
):
    """Complaints related to the shopkeeper's store."""
    store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
    if not store:
        return []
    complaints = (
        db.query(Complaint)
        .filter(Complaint.store_id == store.id)
        .order_by(Complaint.created_at.desc())
        .all()
    )
    return [enrich_complaint(c) for c in complaints]


@router.get("/admin/all", response_model=List[ComplaintResponse])
def get_all_complaints_admin(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["admin"])),
):
    """All platform complaints (admin only)."""
    complaints = db.query(Complaint).order_by(Complaint.created_at.desc()).all()
    return [enrich_complaint(c) for c in complaints]


@router.put("/{complaint_id}/status", response_model=ComplaintResponse)
def update_complaint_status(
    complaint_id: int,
    status_data: ComplaintStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    """Update complaint status with validated lifecycle transitions."""
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    if current_user.role == "shopkeeper":
        store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
        if not store or complaint.store_id != store.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized to manage this complaint")

    target = (status_data.status or "").lower().strip()
    if target not in VALID_COMPLAINT_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status. Must be one of: {sorted(VALID_COMPLAINT_STATUSES)}",
        )

    current = complaint.status or "open"
    allowed = VALID_TRANSITIONS.get(current, set(VALID_COMPLAINT_STATUSES))

    if target != current and target not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid transition from '{current}' to '{target}'. Allowed: {sorted(allowed)}",
        )

    if target == "resolved":
        if current_user.role not in ("shopkeeper", "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only shopkeeper or admin may mark a complaint resolved.",
            )
        if not (status_data.resolution_notes or "").strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Resolving requires an authorized resolution with notes.",
            )
    if target == "closed" and current != "resolved" and current != "closed":
        if not (status_data.resolution_notes or "").strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Closing requires resolution notes.")

    complaint.status = target
    if status_data.resolution_notes:
        complaint.resolution_notes = status_data.resolution_notes
    if status_data.escalate_to_admin:
        complaint.escalated_to_admin = True
    if target in ("resolved", "closed"):
        complaint.resolved_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(complaint)
    return enrich_complaint(complaint)


@router.post("/{complaint_id}/escalate", response_model=ComplaintResponse)
def escalate_complaint(
    complaint_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    """Escalate a complaint to administrators."""
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    if current_user.role == "shopkeeper":
        store = db.query(Store).filter(Store.shopkeeper_id == current_user.id).first()
        if not store or complaint.store_id != store.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized to escalate this complaint")

    complaint.escalated_to_admin = True
    if current_user.role == "shopkeeper" and not (complaint.resolution_notes or "").strip():
        complaint.resolution_notes = "Escalated by shopkeeper to administrator: merchant support needed."

    db.commit()
    db.refresh(complaint)
    return enrich_complaint(complaint)
