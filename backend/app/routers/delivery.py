"""Delivery tracking router: trackers, WebSocket live updates."""

import json
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.core.database import get_db, SessionLocal
from app.core.security import decode_access_token, require_role, websocket_bearer_token
from app.models.models import DeliveryEvent, DeliveryTracker, Order, Store, User
from app.schemas.schemas import DeliveryTrackerResponse, DeliveryTrackerUpdate

router = APIRouter(prefix="/delivery", tags=["Delivery"])

VALID_STATUSES = {"on_the_way", "in_transit", "arriving", "delivered", "cancelled"}


class DeliveryManager:
    """WebSocket broadcast hub keyed by tracker id."""

    def __init__(self):
        self.connections: Dict[int, Set[WebSocket]] = {}

    def connect(self, tracker_id: int, ws: WebSocket):
        self.connections.setdefault(tracker_id, set()).add(ws)

    def disconnect(self, tracker_id: int, ws: WebSocket):
        self.connections.get(tracker_id, set()).discard(ws)

    async def broadcast(self, tracker_id: int, payload: dict):
        dead = []
        for ws in list(self.connections.get(tracker_id, set())):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.connections.get(tracker_id, set()).discard(ws)


manager = DeliveryManager()


def _serialize_tracker(tracker: DeliveryTracker) -> DeliveryTrackerResponse:
    return DeliveryTrackerResponse(
        id=tracker.id,
        order_id=tracker.order_id,
        customer_id=tracker.customer_id,
        store_id=tracker.store_id,
        store_name=tracker.store.name if tracker.store else None,
        status=tracker.status,
        store_latitude=tracker.store_latitude,
        store_longitude=tracker.store_longitude,
        customer_latitude=tracker.customer_latitude,
        customer_longitude=tracker.customer_longitude,
        partner_latitude=tracker.partner_latitude,
        partner_longitude=tracker.partner_longitude,
        partner_name=tracker.partner_name,
        partner_phone=tracker.partner_phone,
        estimated_arrival_at=tracker.estimated_arrival_at,
        eta_label=tracker.eta_label,
        notes=tracker.notes,
        events=[
            {
                "id": e.id,
                "event_type": e.event_type,
                "latitude": e.latitude,
                "longitude": e.longitude,
                "note": e.note,
                "created_at": e.created_at,
            }
            for e in tracker.events
        ],
    )


async def _notify_customers(db: Session, tracker_id: int, tracker: DeliveryTracker):
    await manager.broadcast(
        tracker_id, {"type": "tracker_update", "tracker": _serialize_tracker(tracker).model_dump(mode="json")}
    )


async def _broadcast_tracker(tracker_id: int, tracker: DeliveryTracker):
    await manager.broadcast(
        tracker_id, {"type": "tracker_update", "tracker": _serialize_tracker(tracker).model_dump(mode="json")}
    )


def _require_own_store_or_admin(
    db: Session, user: User, store_id: Optional[int] = None
):
    if user.role == "admin":
        return (
            db.query(Store).filter(Store.id == store_id).first() if store_id else None
        )
    store = db.query(Store).filter(Store.shopkeeper_id == user.id).first()
    if store and (store_id is None or store.id == store_id):
        return store
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Unauthorized to view/manage this delivery tracker",
    )


def _require_order_access(db: Session, user: User, order: Order) -> None:
    """Customers see only their orders; shopkeepers only their store's orders."""
    if user.role == "customer":
        if order.customer_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Unauthorized to view this order",
            )
        return
    _require_own_store_or_admin(db, user, order.store_id)


def _valid_coordinates(latitude: Optional[float], longitude: Optional[float]) -> bool:
    return (
        latitude is not None
        and longitude is not None
        and -90 <= latitude <= 90
        and -180 <= longitude <= 180
    )


@router.get("/order/{order_id}", response_model=DeliveryTrackerResponse)
def get_delivery_for_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer", "shopkeeper", "admin"])),
):
    """Delivery status of an order."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _require_order_access(db, current_user, order)
    tracker = db.query(DeliveryTracker).filter(DeliveryTracker.order_id == order_id).first()
    if not tracker:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery tracker not found")
    return _serialize_tracker(tracker)


@router.get("/order/{order_id}/events", response_model=List[dict])
def get_delivery_events(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["customer", "shopkeeper", "admin"])),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _require_order_access(db, current_user, order)
    tracker = db.query(DeliveryTracker).filter(DeliveryTracker.order_id == order_id).first()
    if not tracker:
        return []
    return [
        {
            "id": e.id,
            "event_type": e.event_type,
            "latitude": e.latitude,
            "longitude": e.longitude,
            "note": e.note,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in tracker.events
    ]


@router.get("/store/{store_id}", response_model=List[DeliveryTrackerResponse])
def get_delivery_for_store(
    store_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    """Shopkeeper view: all delivery trackers for their store."""
    _require_own_store_or_admin(db, current_user, store_id)
    trackers = (
        db.query(DeliveryTracker)
        .filter(DeliveryTracker.store_id == store_id)
        .order_by(DeliveryTracker.updated_at.desc())
        .all()
    )
    return [_serialize_tracker(t) for t in trackers]


@router.post("/order/{order_id}/create", response_model=DeliveryTrackerResponse)
async def create_tracker_for_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    """Create the delivery tracker for an order."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    _require_own_store_or_admin(db, current_user, order.store_id)

    tracker = db.query(DeliveryTracker).filter(DeliveryTracker.order_id == order_id).first()
    if tracker:
        return _serialize_tracker(tracker)

    store = db.query(Store).filter(Store.id == order.store_id).first()
    tracker = DeliveryTracker(
        order_id=order.id,
        customer_id=order.customer_id,
        store_id=order.store_id,
        store_latitude=store.latitude if store else None,
        store_longitude=store.longitude if store else None,
        customer_address=order.delivery_address,
        status="placed",
    )
    db.add(tracker)
    db.flush()  # Assign tracker.id before creating the first event.
    db.add(
        DeliveryEvent(
            tracker_id=tracker.id,
            event_type="placed",
            latitude=store.latitude if store else None,
            longitude=store.longitude if store else None,
            note="Order placed. Tracker created.",
            created_at=datetime.now(timezone.utc),
        )
    )
    db.commit()
    db.refresh(tracker)
    await _broadcast_tracker(tracker.id, tracker)
    return _serialize_tracker(tracker)


@router.post("/{tracker_id}/update", response_model=DeliveryTrackerResponse)
async def update_tracker(
    tracker_id: int,
    update: DeliveryTrackerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    """Partner/shopkeeper updates delivery tracker status and live location."""
    tracker = db.query(DeliveryTracker).filter(DeliveryTracker.id == tracker_id).first()
    if not tracker:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracker not found")
    _require_own_store_or_admin(db, current_user, tracker.store_id)

    if update.status:
        status_val = update.status.lower().strip()
        if status_val not in VALID_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status. Must be one of: {sorted(VALID_STATUSES)}",
            )
        tracker.status = status_val
        if status_val == "delivered":
            tracker.estimated_arrival_at = datetime.now(timezone.utc)
            tracker.eta_label = "Delivered"

    if update.partner_latitude is not None or update.partner_longitude is not None:
        if not _valid_coordinates(update.partner_latitude, update.partner_longitude):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Partner latitude and longitude must be valid coordinate pairs.",
            )
        tracker.partner_latitude = update.partner_latitude
        tracker.partner_longitude = update.partner_longitude
    if update.partner_name:
        tracker.partner_name = update.partner_name
    if update.partner_phone:
        tracker.partner_phone = update.partner_phone
    if update.eta_label:
        tracker.eta_label = update.eta_label
    if update.estimated_arrival_at:
        tracker.estimated_arrival_at = update.estimated_arrival_at

    db.add(
        DeliveryEvent(
            tracker_id=tracker_id,
            event_type=tracker.status,
            latitude=tracker.partner_latitude,
            longitude=tracker.partner_longitude,
            note=update.note,
            created_at=datetime.now(timezone.utc),
        )
    )
    db.commit()
    db.refresh(tracker)
    await _broadcast_tracker(tracker_id, tracker)
    return _serialize_tracker(tracker)


@router.post("/{tracker_id}/set-customer-location")
def set_customer_location(
    tracker_id: int,
    latitude: float,
    longitude: float,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["shopkeeper", "admin"])),
):
    """Set the customer destination for the tracking route."""
    tracker = db.query(DeliveryTracker).filter(DeliveryTracker.id == tracker_id).first()
    if not tracker:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracker not found")
    _require_own_store_or_admin(db, current_user, tracker.store_id)
    if not _valid_coordinates(latitude, longitude):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Latitude and longitude must be valid coordinate pairs.",
        )
    tracker.customer_latitude = latitude
    tracker.customer_longitude = longitude
    db.commit()
    db.refresh(tracker)
    return {"message": "Customer location set for tracking route.", "tracker_id": tracker_id}


@router.websocket("/ws/{tracker_id}")
async def delivery_ws(websocket: WebSocket, tracker_id: int):
    """WebSocket feed for live delivery updates.

    Authentication uses the handshake header
    ``Sec-WebSocket-Protocol: bearer, <jwt>``. Tokens in the query string are
    rejected so credentials are not leaked through URLs or proxy logs.
    """
    if "token" in websocket.query_params or "access_token" in websocket.query_params:
        await websocket.close(code=4401)
        return

    token = websocket_bearer_token(websocket.headers)
    payload = decode_access_token(token) if token else None
    if not payload:
        await websocket.close(code=4401)
        return

    db = SessionLocal()
    try:
        tracker = db.query(DeliveryTracker).filter(DeliveryTracker.id == tracker_id).first()
        if not tracker:
            await websocket.close(code=4404)
            return
        user = db.query(User).filter(User.email == payload.get("sub")).first()
        if (
            not user
            or not user.is_active
            or user.role not in ("customer", "shopkeeper", "admin")
        ):
            await websocket.close(code=4403)
            return
        if user.role == "customer" and tracker.customer_id != user.id:
            await websocket.close(code=4403)
            return
        if user.role in ("shopkeeper", "admin"):
            try:
                _require_own_store_or_admin(db, user, tracker.store_id)
            except HTTPException:
                await websocket.close(code=4403)
                return

        await websocket.accept()
        manager.connect(tracker_id, websocket)
        await websocket.send_json(
            {"type": "tracker_update", "tracker": _serialize_tracker(tracker).model_dump(mode="json")}
        )

        try:
            while True:
                data = await websocket.receive_text()
                if isinstance(data, str) and data.strip():
                    try:
                        msg = json.loads(data)
                        if msg.get("type") == "partner_location" and user.role in ("shopkeeper", "admin"):
                            tracker = (
                                db.query(DeliveryTracker)
                                .filter(DeliveryTracker.id == tracker_id)
                                .first()
                            )
                            if tracker and _valid_coordinates(
                                msg.get("latitude"), msg.get("longitude")
                            ):
                                tracker.partner_latitude = msg["latitude"]
                                tracker.partner_longitude = msg.get("longitude")
                                db.commit()
                                db.refresh(tracker)
                                await manager.broadcast(
                                    tracker_id,
                                    {
                                        "type": "tracker_update",
                                        "tracker": _serialize_tracker(tracker).model_dump(mode="json"),
                                    },
                                )
                    except Exception:
                        pass
        except WebSocketDisconnect:
            pass
        finally:
            manager.disconnect(tracker_id, websocket)
    finally:
        db.close()
