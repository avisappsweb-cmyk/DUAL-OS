from sqlalchemy import inspect
from sqlalchemy.orm import Session

from .models import AnalyticsEvent, AuditLog, Business, Notification


def as_dict(instance) -> dict:
    return {attribute.key: getattr(instance, attribute.key) for attribute in inspect(instance).mapper.column_attrs}


def audit(db: Session, business_id: str, user_id: str | None, action: str, entity_type: str, entity_id: str | None = None, meta: dict | None = None) -> AuditLog:
    entry = AuditLog(business_id=business_id, user_id=user_id, action=action, entity_type=entity_type, entity_id=entity_id, meta=meta or {})
    db.add(entry)
    return entry


def track(db: Session, business_id: str, event_type: str, meta: dict | None = None) -> AnalyticsEvent:
    event = AnalyticsEvent(business_id=business_id, event_type=event_type, meta=meta or {})
    db.add(event)
    return event


def notify(db: Session, business_id: str, title: str, body: str = "", type: str = "info", user_id: str | None = None) -> Notification:
    notification = Notification(business_id=business_id, user_id=user_id, title=title, body=body, type=type)
    db.add(notification)
    return notification


def unique_slug(db: Session, name: str) -> str:
    base = "".join(character.lower() if character.isalnum() else "-" for character in name).strip("-") or "business"
    slug = base
    suffix = 2
    while db.query(Business).filter(Business.slug == slug).first():
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug
