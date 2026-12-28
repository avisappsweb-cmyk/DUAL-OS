import hashlib
import hmac

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import AuthContext, get_current_context, require_roles
from ..models import Business, Conversation, Customer, CustomerIdentity, Message, new_id
from ..rate_limit import limiter
from ..schemas import ConversationCreate, MessageCreate
from ..services.ai import execute_agent
from ..services.messaging import credentials_for, deliver_message, find_integration, receive_message
from ..utils import as_dict, audit, notify

router = APIRouter(prefix="/api", tags=["communications"])
writer = require_roles("owner", "admin")


def owned_conversation(db: Session, business_id: str, conversation_id: str) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if not conversation or conversation.business_id != business_id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@router.get("/conversations")
def list_conversations(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db), channel: str | None = None, status: str | None = None):
    query = select(Conversation).where(Conversation.business_id == context.business.id)
    if channel:
        query = query.where(Conversation.channel == channel)
    if status:
        query = query.where(Conversation.status == status)
    conversations = db.scalars(query.order_by(Conversation.updated_at.desc()).limit(200)).all()
    result = []
    for conversation in conversations:
        item = as_dict(conversation)
        customer = db.get(Customer, conversation.customer_id)
        item["customer_name"] = customer.name if customer else "Unknown"
        item["last_message"] = db.scalar(
            select(Message.body).where(Message.conversation_id == conversation.id).order_by(Message.created_at.desc()).limit(1)
        )
        result.append(item)
    return result


@router.post("/conversations", status_code=201)
def create_conversation(payload: ConversationCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    customer = db.get(Customer, payload.customer_id)
    if not customer or customer.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Customer not found")
    identity = db.scalar(
        select(CustomerIdentity).where(
            CustomerIdentity.business_id == context.business.id,
            CustomerIdentity.customer_id == customer.id,
            CustomerIdentity.channel == payload.channel,
            CustomerIdentity.verified.is_(True)
        )
    )
    conversation = Conversation(
        business_id=context.business.id,
        customer_id=customer.id,
        channel=payload.channel,
        external_id=identity.external_id if identity else new_id(),
        subject=payload.subject or f"{payload.channel.title()} conversation"
    )
    db.add(conversation)
    db.flush()
    audit(db, context.business.id, context.user.id, "conversation.created", "conversation", conversation.id, {"channel": conversation.channel})
    db.commit()
    return as_dict(conversation)


@router.get("/conversations/{conversation_id}/messages")
def list_messages(conversation_id: str, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    conversation = owned_conversation(db, context.business.id, conversation_id)
    messages = db.scalars(select(Message).where(Message.conversation_id == conversation.id).order_by(Message.created_at)).all()
    return [as_dict(message) for message in messages]


@router.post("/conversations/{conversation_id}/messages", status_code=201)
def create_message(conversation_id: str, payload: MessageCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    conversation = owned_conversation(db, context.business.id, conversation_id)
    message = Message(
        business_id=context.business.id,
        conversation_id=conversation.id,
        customer_id=conversation.customer_id,
        direction="outbound",
        channel=conversation.channel,
        body=payload.body,
        status="draft"
    )
    db.add(message)
    db.flush()
    audit(db, context.business.id, context.user.id, "message.drafted", "message", message.id)
    db.commit()
    return as_dict(message)


@router.post("/conversations/{conversation_id}/messages/{message_id}/approve")
def approve_message(conversation_id: str, message_id: str, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    conversation = owned_conversation(db, context.business.id, conversation_id)
    message = db.get(Message, message_id)
    if not message or message.conversation_id != conversation.id or message.direction != "outbound":
        raise HTTPException(status_code=404, detail="Outbound message not found")
    deliver_message(db, conversation, message)
    audit(db, context.business.id, context.user.id, "message.approved", "message", message.id, {"status": message.status})
    db.commit()
    if message.status == "failed":
        raise HTTPException(status_code=502, detail=message.error or "Message delivery failed")
    return as_dict(message)


@router.post("/conversations/{conversation_id}/ai-reply", status_code=201)
def ai_reply(conversation_id: str, payload: MessageCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    conversation = owned_conversation(db, context.business.id, conversation_id)
    inbound = db.scalar(
        select(Message).where(Message.conversation_id == conversation.id, Message.direction == "inbound").order_by(Message.created_at.desc())
    )
    source = payload.body or (inbound.body if inbound else "")
    if not source:
        raise HTTPException(status_code=400, detail="An inbound message or prompt is required")
    result = execute_agent(db, context, payload.agent_key, source, conversation.customer_id)
    message = Message(
        business_id=context.business.id,
        conversation_id=conversation.id,
        customer_id=conversation.customer_id,
        direction="outbound",
        channel=conversation.channel,
        body=result["draft"],
        status="draft"
    )
    db.add(message)
    db.flush()
    audit(db, context.business.id, context.user.id, "ai.reply_drafted", "message", message.id, {"agent": payload.agent_key})
    db.commit()
    return {**result, "message": as_dict(message)}


@router.post("/conversations/{conversation_id}/transfer")
def transfer_conversation(conversation_id: str, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    conversation = owned_conversation(db, context.business.id, conversation_id)
    conversation.status = "transferred"
    notify(db, context.business.id, "Human transfer requested", f"Conversation {conversation.id} requires a team member.", "escalation", context.user.id)
    audit(db, context.business.id, context.user.id, "conversation.transferred", "conversation", conversation.id)
    db.commit()
    return as_dict(conversation)


def verify_signature(body: bytes, signature: str | None, secret: str) -> bool:
    if not signature or not secret:
        return False
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def webhook_credentials(db: Session, business_id: str, key: str):
    integration = find_integration(db, business_id, key)
    if not integration or integration.status != "connected":
        raise HTTPException(status_code=503, detail=f"{key} integration is not connected")
    return integration, credentials_for(integration)


@router.get("/webhooks/whatsapp/{business_id}")
def verify_whatsapp_webhook(business_id: str, request: Request, db: Session = Depends(get_db)):
    integration, credentials = webhook_credentials(db, business_id, "whatsapp")
    expected = credentials.get("verify_token") or integration.config.get("verify_token")
    if request.query_params.get("hub.verify_token") != expected or request.query_params.get("hub.mode") != "subscribe":
        raise HTTPException(status_code=403, detail="Webhook verification failed")
    return int(request.query_params.get("hub.challenge", 0))


@router.post("/webhooks/whatsapp/{business_id}")
@limiter.limit("30/minute")
async def whatsapp_webhook(business_id: str, request: Request, db: Session = Depends(get_db)):
    body = await request.body()
    integration, credentials = webhook_credentials(db, business_id, "whatsapp")
    secret = credentials.get("app_secret") or integration.config.get("app_secret")
    if not verify_signature(body, request.headers.get("X-Hub-Signature-256"), secret):
        raise HTTPException(status_code=403, detail="Invalid webhook signature")
    payload = await request.json()
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            contacts = {contact.get("wa_id"): contact for contact in value.get("contacts", [])}
            for message in value.get("messages", []):
                if message.get("type") != "text":
                    continue
                sender = message.get("from", "")
                contact = contacts.get(sender, {})
                receive_message(
                    db,
                    business_id,
                    "whatsapp",
                    sender,
                    message.get("text", {}).get("body", ""),
                    external_message_id=message.get("id"),
                    customer_name=contact.get("profile", {}).get("name"),
                    verified_identity=True
                )
    return {"status": "ok"}


@router.get("/webhooks/meta/{business_id}/{channel}")
def verify_meta_webhook(business_id: str, channel: str, request: Request, db: Session = Depends(get_db)):
    if channel not in {"facebook", "instagram"}:
        raise HTTPException(status_code=404, detail="Unknown channel")
    integration, credentials = webhook_credentials(db, business_id, channel)
    expected = credentials.get("verify_token") or integration.config.get("verify_token")
    if request.query_params.get("hub.verify_token") != expected or request.query_params.get("hub.mode") != "subscribe":
        raise HTTPException(status_code=403, detail="Webhook verification failed")
    return int(request.query_params.get("hub.challenge", 0))


@router.post("/webhooks/meta/{business_id}/{channel}")
@limiter.limit("30/minute")
async def meta_webhook(business_id: str, channel: str, request: Request, db: Session = Depends(get_db)):
    if channel not in {"facebook", "instagram"}:
        raise HTTPException(status_code=404, detail="Unknown channel")
    body = await request.body()
    integration, credentials = webhook_credentials(db, business_id, channel)
    secret = credentials.get("app_secret") or integration.config.get("app_secret")
    if not verify_signature(body, request.headers.get("X-Hub-Signature-256"), secret):
        raise HTTPException(status_code=403, detail="Invalid webhook signature")
    payload = await request.json()
    for entry in payload.get("entry", []):
        for event in entry.get("messaging", []):
            message = event.get("message", {})
            if not message.get("text"):
                continue
            receive_message(
                db,
                business_id,
                channel,
                event.get("sender", {}).get("id", ""),
                message["text"],
                external_message_id=message.get("mid"),
                verified_identity=True
            )
    return {"status": "ok"}


@router.post("/webhooks/telegram/{business_id}")
@limiter.limit("30/minute")
async def telegram_webhook(business_id: str, request: Request, db: Session = Depends(get_db)):
    integration, credentials = webhook_credentials(db, business_id, "telegram")
    expected = credentials.get("webhook_secret") or integration.config.get("webhook_secret")
    if expected and request.headers.get("X-Telegram-Bot-Api-Secret-Token") != expected:
        raise HTTPException(status_code=403, detail="Invalid Telegram secret")
    payload = await request.json()
    message = payload.get("message") or payload.get("edited_message")
    if message and (message.get("text") or message.get("caption")):
        chat = message.get("chat", {})
        sender = message.get("from", {})
        receive_message(
            db,
            business_id,
            "telegram",
            str(chat.get("id", "")),
            message.get("text") or message.get("caption", ""),
            external_message_id=str(message.get("message_id", "")),
            customer_name=" ".join(filter(None, [sender.get("first_name"), sender.get("last_name")])),
            verified_identity=True
        )
    return {"status": "ok"}


@router.post("/webhooks/website/{business_id}", status_code=201)
@limiter.limit("30/minute")
async def website_webhook(business_id: str, request: Request, db: Session = Depends(get_db)):
    if not db.get(Business, business_id):
        raise HTTPException(status_code=404, detail="Business not found")
    payload = await request.json()
    sender = str(payload.get("external_sender_id") or "").strip()
    body = str(payload.get("body") or "").strip()
    if not sender or not body:
        raise HTTPException(status_code=422, detail="external_sender_id and body are required")
    conversation, message = receive_message(
        db,
        business_id,
        "website",
        sender,
        body,
        customer_name=payload.get("customer_name"),
        verified_identity=False
    )
    return {"conversation_id": conversation.id, "message_id": message.id, "status": "received"}
