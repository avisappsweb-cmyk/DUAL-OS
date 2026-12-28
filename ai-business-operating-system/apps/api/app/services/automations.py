from datetime import datetime, timezone
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import (
    AgentConfig,
    Automation,
    Business,
    ConsentRecord,
    Customer,
    DoNotCall,
    FollowUp,
    Message,
    Conversation,
    Product,
    Quote,
    WorkflowRun,
    new_id
)
from ..utils import audit, notify, track
from .ai import classify_text, execute_agent
from .messaging import deliver_message


def parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def has_consent(db: Session, customer: Customer, channel: str, purpose: str) -> bool:
    record = db.scalar(
        select(ConsentRecord).where(
            ConsentRecord.business_id == customer.business_id,
            ConsentRecord.customer_id == customer.id,
            ConsentRecord.channel == channel,
            ConsentRecord.purpose == purpose,
            ConsentRecord.granted.is_(True)
        )
    )
    if record:
        return True
    return bool((customer.consent or {}).get(channel) or (customer.consent or {}).get(purpose))


def create_quote(db: Session, business_id: str, customer_id: str, items: list[dict]) -> Quote:
    customer = db.get(Customer, customer_id)
    if not customer or customer.business_id != business_id:
        raise ValueError("Customer not found")
    quote_items = []
    total = 0
    currency = "USD"
    for item in items:
        product = db.get(Product, item["product_id"])
        if not product or product.business_id != business_id or not product.active:
            raise ValueError("A selected product is not active")
        quantity = max(1, int(item.get("quantity", 1)))
        line_total = product.price_cents * quantity
        total += line_total
        currency = product.currency
        quote_items.append({"product_id": product.id, "name": product.name, "quantity": quantity, "unit_price_cents": product.price_cents, "line_total_cents": line_total})
    quote = Quote(business_id=business_id, customer_id=customer_id, items=quote_items, total_cents=total, currency=currency, status="draft")
    db.add(quote)
    db.flush()
    track(db, business_id, "quotation.created", {"quote_id": quote.id, "customer_id": customer_id})
    return quote


def execute_action(db: Session, business: Business, automation: Automation, payload: dict) -> dict:
    action = automation.action_type
    config = automation.action_config or {}
    if action == "ai.reply":
        conversation = db.get(Conversation, payload.get("conversation_id") or config.get("conversation_id"))
        if not conversation or conversation.business_id != business.id:
            raise ValueError("Conversation not found")
        inbound = db.scalar(
            select(Message).where(Message.conversation_id == conversation.id, Message.direction == "inbound").order_by(Message.created_at.desc())
        )
        if not inbound:
            raise ValueError("No inbound message is available")
        agent_key = config.get("agent_key", "customer_support")
        result = execute_agent(db, SimpleNamespace(business=business), agent_key, inbound.body, conversation.customer_id)
        agent = db.scalar(select(AgentConfig).where(AgentConfig.business_id == business.id, AgentConfig.key == agent_key))
        autonomous = business.ai_mode == "autonomous" and (agent.mode if agent else business.ai_mode) == "autonomous"
        message = Message(
            id=new_id(),
            business_id=business.id,
            conversation_id=conversation.id,
            customer_id=conversation.customer_id,
            direction="outbound",
            channel=conversation.channel,
            body=result["draft"],
            status="draft"
        )
        db.add(message)
        db.flush()
        if autonomous and conversation.channel in {"website", "whatsapp", "telegram"}:
            deliver_message(db, conversation, message)
            if message.status == "failed":
                raise RuntimeError(message.error or "Autonomous message delivery failed")
        db.commit()
        return {"message_id": message.id, "draft": result["draft"], "status": message.status, "sources": result["sources"]}
    if action == "ai.classify":
        body = payload.get("body", "")
        classification = classify_text(body)
        conversation = db.get(Conversation, payload.get("conversation_id"))
        if conversation and conversation.business_id == business.id:
            conversation.subject = classification["category"]
        return classification
    if action == "crm.update":
        customer = db.get(Customer, payload.get("customer_id") or config.get("customer_id"))
        if not customer or customer.business_id != business.id:
            raise ValueError("Customer not found")
        updates = config.get("updates", {})
        for field in ("status", "tags", "notes", "preferences"):
            if field in updates:
                setattr(customer, field, updates[field])
        return {"customer_id": customer.id, "updates": updates}
    if action == "notification.send":
        notification = notify(db, business.id, config.get("title", "Automation notification"), config.get("body", ""), "automation")
        db.flush()
        return {"notification_id": notification.id}
    if action == "follow_up.schedule":
        customer = db.get(Customer, payload.get("customer_id") or config.get("customer_id"))
        if not customer or customer.business_id != business.id:
            raise ValueError("Customer not found")
        channel = config.get("channel", payload.get("channel", "whatsapp"))
        if not has_consent(db, customer, channel, "follow_up"):
            raise PermissionError("Follow-up consent is required")
        follow_up = FollowUp(
            business_id=business.id,
            customer_id=customer.id,
            channel=channel,
            scheduled_for=parse_datetime(config.get("scheduled_for") or payload["scheduled_for"]),
            notes=config.get("notes", "")
        )
        db.add(follow_up)
        db.flush()
        return {"follow_up_id": follow_up.id, "scheduled_for": follow_up.scheduled_for.isoformat()}
    if action == "transfer.human":
        conversation = db.get(Conversation, payload.get("conversation_id") or config.get("conversation_id"))
        if not conversation or conversation.business_id != business.id:
            raise ValueError("Conversation not found")
        conversation.status = "transferred"
        notify(db, business.id, "Human transfer requested", f"Conversation {conversation.id} requires a team member.", "escalation")
        db.flush()
        return {"conversation_id": conversation.id, "status": conversation.status}
    if action == "quotation.create":
        customer_id = payload.get("customer_id") or config.get("customer_id")
        items = config.get("items") or payload.get("items")
        if not items:
            raise ValueError("Quotation items are required")
        quote = create_quote(db, business.id, customer_id, items)
        db.flush()
        return {"quote_id": quote.id, "total_cents": quote.total_cents, "currency": quote.currency}
    raise ValueError(f"Unsupported action: {action}")


def run_workflow(run_id: str) -> None:
    db = SessionLocal()
    try:
        run = db.get(WorkflowRun, run_id)
        if not run:
            return
        automation = db.get(Automation, run.automation_id)
        business = db.get(Business, run.business_id)
        if not automation or not business:
            run.status = "failed"
            run.error = "Automation or business no longer exists"
            db.commit()
            return
        if business.emergency_stopped:
            run.status = "skipped"
            run.result = {"reason": "Emergency stop is active"}
            db.commit()
            return
        run.status = "running"
        db.commit()
        for attempt in range(3):
            run.attempts += 1
            db.commit()
            try:
                result = execute_action(db, business, automation, run.trigger_payload or {})
                run.status = "succeeded"
                run.result = result
                run.error = None
                audit(db, business.id, None, "workflow.succeeded", "workflow_run", run.id, {"automation_id": automation.id, "attempts": run.attempts})
                db.commit()
                return
            except Exception as error:
                db.rollback()
                run = db.get(WorkflowRun, run_id)
                if attempt == 2:
                    run.status = "failed"
                    run.error = str(error)[:1000]
                    audit(db, business.id, None, "workflow.failed", "workflow_run", run.id, {"error": run.error})
                    db.commit()
                    return
        db.commit()
    finally:
        db.close()


def trigger_automations(db: Session, business_id: str, trigger_type: str, payload: dict) -> list[WorkflowRun]:
    automations = db.scalars(
        select(Automation).where(Automation.business_id == business_id, Automation.trigger_type == trigger_type, Automation.enabled.is_(True))
    ).all()
    runs = []
    for automation in automations:
        filters = automation.trigger_config or {}
        if filters.get("channel") and filters["channel"] != payload.get("channel"):
            continue
        if filters.get("customer_id") and filters["customer_id"] != payload.get("customer_id"):
            continue
        run = WorkflowRun(business_id=business_id, automation_id=automation.id, trigger_payload=payload)
        db.add(run)
        db.flush()
        runs.append(run)
    db.commit()
    from ..tasks import enqueue_workflow

    for run in runs:
        enqueue_workflow(run.id)
    return runs
