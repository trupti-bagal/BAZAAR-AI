"""Persistent in-app notification helpers."""

from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.models import Notification


def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    type: str = "system",
    related_entity: Optional[str] = None,
    related_id: Optional[int] = None,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        title=title,
        message=message,
        type=type,
        related_entity=related_entity,
        related_id=related_id,
    )
    db.add(notification)
    db.flush()
    return notification


def notify_shopkeepers(
    db: Session,
    shopkeeper_ids: List[int],
    title: str,
    message: str,
    type: str = "order",
    related_entity: Optional[str] = None,
    related_id: Optional[int] = None,
) -> None:
    for user_id in set(shopkeeper_ids):
        create_notification(
            db, user_id, title, message, type, related_entity, related_id
        )


def unread_count(db: Session, user_id: int) -> int:
    return (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
        .count()
    )
