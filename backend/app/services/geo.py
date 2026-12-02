"""Geo helpers: haversine distance + nearby-store queries using real coordinates."""

import math
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.models import Store


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two lat/lng points in km."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    a = min(1.0, a)
    return 2 * R * math.asin(math.sqrt(a))


def format_distance(km: float) -> str:
    return f"{km:.1f} km"


def is_store_open(store: Store) -> bool:
    """Compute store open status from opens_at/closes_at strings (HH:MM AM/PM)."""
    from datetime import datetime

    def parse(t: Optional[str]):
        if not t:
            return None
        try:
            return datetime.strptime(t.strip(), "%I:%M %p").time()
        except ValueError:
            try:
                return datetime.strptime(t.strip(), "%H:%M").time()
            except ValueError:
                return None

    opens, closes = parse(store.opens_at), parse(store.closes_at)
    if not opens or not closes:
        return True  # unknown hours -> assume open
    now = datetime.now().time()
    if opens <= closes:
        return opens <= now < closes
    return now >= opens or now < closes


def get_nearby_stores(
    db: Session,
    latitude: float,
    longitude: float,
    radius_km: float = 10.0,
    category_id: Optional[int] = None,
    sort_by: str = "distance",
    limit: int = 20,
) -> List[dict]:
    """Nearby approved+verified stores using REAL saved coordinates."""
    query = db.query(Store).filter(
        Store.is_verified == True,
        Store.verification_status == "approved",
        Store.latitude.isnot(None),
        Store.longitude.isnot(None),
    )
    if category_id:
        query = query.filter(Store.category_id == category_id)

    from app.models.models import StoreReview

    results = []
    for store in query.all():
        distance = haversine_distance_km(latitude, longitude, store.latitude, store.longitude)
        if distance > radius_km:
            continue
        review_rows = db.query(StoreReview).filter(StoreReview.store_id == store.id).all()
        average = round(sum(r.rating for r in review_rows) / len(review_rows), 1) if review_rows else store.rating
        results.append(
            {
                "store": store,
                "distance_km": round(distance, 1),
                "rating": store.rating,
                "average_rating": average,
                "is_open": is_store_open(store),
            }
        )

    if sort_by == "rating":
        results.sort(key=lambda r: (-(r["average_rating"] or r["rating"] or 0.0), r["distance_km"]))
    else:
        results.sort(key=lambda r: r["distance_km"])

    return results[:limit]
