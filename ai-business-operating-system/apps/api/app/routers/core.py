from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import AuthContext, get_current_context, require_roles
from ..models import AnalyticsEvent, AuditLog, Call, ConsentRecord, Customer, CustomerIdentity, Conversation, FollowUp, Notification, Product, Quote
from ..schemas import BusinessUpdate, ConsentCreate, CustomerCreate, CustomerUpdate, FollowUpCreate, IdentityCreate, NotificationCreate, ProductCreate, QuoteCreate
from ..utils import as_dict, audit, track

router = APIRouter(prefix="/api", tags=["business"])
writer = require_roles("owner", "admin")
owner_writer = require_roles("owner")


@router.get("/business")
def get_business(context: AuthContext = Depends(get_current_context)):
    return as_dict(context.business)


@router.patch("/business")
def update_business(payload: BusinessUpdate, context: AuthContext = Depends(owner_writer), db: Session = Depends(get_db)):
    business = context.business
    if payload.name is not None:
        business.name = payload.name
    if payload.ai_mode is not None:
        if payload.ai_mode not in {"autonomous", "approval", "draft", "disabled"}:
            raise HTTPException(status_code=422, detail="Invalid AI mode")
        business.ai_mode = payload.ai_mode
    if payload.emergency_stopped is not None:
        business.emergency_stopped = payload.emergency_stopped
    if payload.settings is not None:
        business.settings = {**(business.settings or {}), **payload.settings}
    audit(db, business.id, context.user.id, "business.updated", "business", business.id, {"ai_mode": business.ai_mode, "emergency_stopped": business.emergency_stopped})
    db.commit()
    return as_dict(business)


@router.post("/business/emergency-stop")
def emergency_stop(context: AuthContext = Depends(owner_writer), db: Session = Depends(get_db)):
    context.business.emergency_stopped = True
    audit(db, context.business.id, context.user.id, "ai.emergency_stop", "business", context.business.id)
    db.commit()
    return {"status": "stopped", "emergency_stopped": True}


@router.post("/business/resume")
def resume_operations(context: AuthContext = Depends(owner_writer), db: Session = Depends(get_db)):
    context.business.emergency_stopped = False
    audit(db, context.business.id, context.user.id, "ai.resumed", "business", context.business.id)
    db.commit()
    return {"status": "running", "emergency_stopped": False}


@router.get("/customers")
def list_customers(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db), status: str | None = None, search: str | None = None):
    query = select(Customer).where(Customer.business_id == context.business.id)
    if status:
        query = query.where(Customer.status == status)
    if search:
        pattern = f"%{search}%"
        query = query.where(Customer.name.ilike(pattern) | Customer.email.ilike(pattern) | Customer.phone.ilike(pattern))
    customers = db.scalars(query.order_by(Customer.created_at.desc())).all()
    return [as_dict(customer) for customer in customers]


@router.post("/customers", status_code=201)
def create_customer(payload: CustomerCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    customer = Customer(business_id=context.business.id, **payload.model_dump())
    db.add(customer)
    db.flush()
    audit(db, context.business.id, context.user.id, "customer.created", "customer", customer.id)
    track(db, context.business.id, "customer.created", {"customer_id": customer.id})
    db.commit()
    return as_dict(customer)


@router.get("/customers/{customer_id}")
def get_customer(customer_id: str, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if not customer or customer.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Customer not found")
    identities = db.scalars(select(CustomerIdentity).where(CustomerIdentity.customer_id == customer.id)).all()
    consents = db.scalars(select(ConsentRecord).where(ConsentRecord.customer_id == customer.id)).all()
    return {"customer": as_dict(customer), "identities": [as_dict(identity) for identity in identities], "consents": [as_dict(consent) for consent in consents]}


@router.patch("/customers/{customer_id}")
def update_customer(customer_id: str, payload: CustomerUpdate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if not customer or customer.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Customer not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)
    audit(db, context.business.id, context.user.id, "customer.updated", "customer", customer.id)
    db.commit()
    return as_dict(customer)


@router.delete("/customers/{customer_id}")
def delete_customer(customer_id: str, context: AuthContext = Depends(owner_writer), db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if not customer or customer.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Customer not found")
    audit(db, context.business.id, context.user.id, "customer.deleted", "customer", customer.id)
    db.delete(customer)
    db.commit()
    return {"status": "deleted"}


@router.post("/customers/{customer_id}/identities", status_code=201)
def add_identity(customer_id: str, payload: IdentityCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if not customer or customer.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Customer not found")
    identity = CustomerIdentity(business_id=context.business.id, customer_id=customer.id, **payload.model_dump())
    db.add(identity)
    db.flush()
    audit(db, context.business.id, context.user.id, "customer.identity_added", "customer", customer.id, {"channel": identity.channel})
    db.commit()
    return as_dict(identity)


@router.post("/customers/{customer_id}/consents", status_code=201)
def add_consent(customer_id: str, payload: ConsentCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if not customer or customer.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Customer not found")
    consent = ConsentRecord(business_id=context.business.id, customer_id=customer.id, **payload.model_dump())
    db.add(consent)
    customer.consent = {**(customer.consent or {}), payload.purpose: payload.granted, payload.channel: payload.granted}
    db.flush()
    audit(db, context.business.id, context.user.id, "consent.recorded", "customer", customer.id, {"channel": consent.channel, "purpose": consent.purpose, "granted": consent.granted})
    db.commit()
    return as_dict(consent)


@router.get("/products")
def list_products(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return [as_dict(product) for product in db.scalars(select(Product).where(Product.business_id == context.business.id).order_by(Product.name)).all()]


@router.post("/products", status_code=201)
def create_product(payload: ProductCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    product = Product(business_id=context.business.id, **payload.model_dump())
    db.add(product)
    db.flush()
    audit(db, context.business.id, context.user.id, "product.created", "product", product.id)
    db.commit()
    return as_dict(product)


@router.patch("/products/{product_id}")
def update_product(product_id: str, payload: ProductCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product or product.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Product not found")
    for field, value in payload.model_dump().items():
        setattr(product, field, value)
    db.commit()
    return as_dict(product)


@router.delete("/products/{product_id}")
def delete_product(product_id: str, context: AuthContext = Depends(owner_writer), db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product or product.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Product not found")
    product.active = False
    db.commit()
    return {"status": "deactivated"}


@router.get("/notifications")
def list_notifications(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    notifications = db.scalars(select(Notification).where(Notification.business_id == context.business.id).order_by(Notification.created_at.desc()).limit(100)).all()
    return [as_dict(notification) for notification in notifications]


@router.post("/notifications", status_code=201)
def create_notification(payload: NotificationCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    notification = Notification(business_id=context.business.id, user_id=context.user.id, **payload.model_dump())
    db.add(notification)
    db.commit()
    return as_dict(notification)


@router.post("/notifications/{notification_id}/read")
def read_notification(notification_id: str, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    notification = db.get(Notification, notification_id)
    if not notification or notification.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Notification not found")
    notification.read = True
    db.commit()
    return as_dict(notification)


@router.post("/notifications/read-all")
def read_all_notifications(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    notifications = db.scalars(select(Notification).where(Notification.business_id == context.business.id, Notification.read.is_(False))).all()
    for notification in notifications:
        notification.read = True
    db.commit()
    return {"status": "read", "count": len(notifications)}


@router.get("/audit-logs")
def list_audit_logs(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    if context.membership.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Audit log permission required")
    logs = db.scalars(select(AuditLog).where(AuditLog.business_id == context.business.id).order_by(AuditLog.created_at.desc()).limit(200)).all()
    return [as_dict(log) for log in logs]


@router.get("/analytics/overview")
def analytics_overview(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    business_id = context.business.id
    since = datetime.now(timezone.utc) - timedelta(days=7)
    events = db.scalars(select(AnalyticsEvent).where(AnalyticsEvent.business_id == business_id, AnalyticsEvent.created_at >= since)).all()
    daily = {}
    for event in events:
        day = event.created_at.date().isoformat()
        daily.setdefault(day, {"date": day, "events": 0})
        daily[day]["events"] += 1
    channel_rows = db.execute(
        select(Conversation.channel, func.count(Conversation.id))
        .where(Conversation.business_id == business_id)
        .group_by(Conversation.channel)
    ).all()
    quotes = db.scalars(select(Quote).where(Quote.business_id == business_id)).all()
    return {
        "customers": db.scalar(select(func.count(Customer.id)).where(Customer.business_id == business_id)),
        "conversations": db.scalar(select(func.count(Conversation.id)).where(Conversation.business_id == business_id)),
        "calls": db.scalar(select(func.count(Call.id)).where(Call.business_id == business_id)),
        "quotes_value": sum(quote.total_cents for quote in quotes),
        "currency": quotes[0].currency if quotes else "USD",
        "daily_events": list(daily.values()),
        "channels": [{"channel": row[0], "count": row[1]} for row in channel_rows],
        "emergency_stopped": context.business.emergency_stopped,
        "ai_mode": context.business.ai_mode
    }


@router.get("/quotes")
def list_quotes(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return [as_dict(quote) for quote in db.scalars(select(Quote).where(Quote.business_id == context.business.id).order_by(Quote.created_at.desc())).all()]


@router.post("/quotes", status_code=201)
def create_quote(payload: QuoteCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    from ..services.automations import create_quote as build_quote

    quote = build_quote(db, context.business.id, payload.customer_id, [item.model_dump() for item in payload.items])
    audit(db, context.business.id, context.user.id, "quotation.created", "quote", quote.id)
    db.commit()
    return as_dict(quote)


@router.get("/follow-ups")
def list_follow_ups(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return [as_dict(item) for item in db.scalars(select(FollowUp).where(FollowUp.business_id == context.business.id).order_by(FollowUp.scheduled_for)).all()]


@router.post("/follow-ups", status_code=201)
def create_follow_up(payload: FollowUpCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    from ..services.automations import has_consent, parse_datetime

    customer = db.get(Customer, payload.customer_id)
    if not customer or customer.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Customer not found")
    if not has_consent(db, customer, payload.channel, "follow_up"):
        raise HTTPException(status_code=403, detail="Follow-up consent is required")
    item = FollowUp(business_id=context.business.id, customer_id=customer.id, channel=payload.channel, scheduled_for=parse_datetime(payload.scheduled_for.isoformat()), notes=payload.notes)
    db.add(item)
    db.commit()
    return as_dict(item)
