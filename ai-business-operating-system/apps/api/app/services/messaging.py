import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Conversation, Customer, CustomerIdentity, Integration, Message, new_id
from ..security import SecureBox
from ..utils import audit, track

CHANNEL_INTEGRATIONS = {
    "whatsapp": "whatsapp",
    "instagram": "instagram",
    "facebook": "facebook",
    "telegram": "telegram",
    "website": "website_chat",
    "chatwoot": "chatwoot",
    "evolution": "evolution_api"
}


def credentials_for(integration: Integration) -> dict:
    return SecureBox().decrypt(integration.credentials_encrypted or {})


def find_integration(db: Session, business_id: str, key: str) -> Integration | None:
    return db.scalar(select(Integration).where(Integration.business_id == business_id, Integration.key == key))


def post_provider(url: str, **kwargs) -> dict:
    try:
        response = httpx.post(url, timeout=30, **kwargs)
        response.raise_for_status()
        return response.json() if response.content else {}
    except httpx.HTTPStatusError as error:
        raise RuntimeError(f"Provider returned HTTP {error.response.status_code}") from error
    except httpx.HTTPError as error:
        raise RuntimeError("Provider network request failed") from error


def deliver_with_adapter(db: Session, conversation: Conversation, message: Message) -> str:
    customer = db.get(Customer, conversation.customer_id)
    if not customer:
        raise RuntimeError("Customer record not found")
    if conversation.channel == "email":
        from .email import send_email

        if not customer.email:
            raise RuntimeError("Customer email address is missing")
        return send_email(db, conversation.business_id, message.body, customer.email, conversation.subject or "Reply")
    if conversation.channel == "website":
        return "native-inbox"
    key = CHANNEL_INTEGRATIONS.get(conversation.channel)
    if not key:
        raise RuntimeError("This channel does not have a configured delivery adapter")
    integration = find_integration(db, business_id=conversation.business_id, key=key)
    if not integration or integration.status != "connected":
        raise RuntimeError("The channel integration is not connected")
    credentials = credentials_for(integration)
    config = integration.config or {}
    destination = customer.phone if conversation.channel in {"whatsapp", "evolution"} else customer.email
    if conversation.channel in {"instagram", "facebook"}:
        identity = db.scalar(
            select(CustomerIdentity).where(
                CustomerIdentity.business_id == conversation.business_id,
                CustomerIdentity.customer_id == customer.id,
                CustomerIdentity.channel == conversation.channel
            )
        )
        destination = identity.external_id if identity else ""
    if conversation.channel == "telegram":
        identity = db.scalar(
            select(CustomerIdentity).where(
                CustomerIdentity.business_id == conversation.business_id,
                CustomerIdentity.customer_id == customer.id,
                CustomerIdentity.channel == "telegram"
            )
        )
        destination = identity.external_id if identity else ""
    if not destination:
        raise RuntimeError("No verified destination identifier is stored for this customer")
    if conversation.channel == "whatsapp":
        phone_number_id = config.get("phone_number_id")
        token = credentials.get("access_token")
        if not phone_number_id or not token:
            raise RuntimeError("WhatsApp Cloud API credentials are incomplete")
        data = post_provider(
            f"https://graph.facebook.com/v21.0/{phone_number_id}/messages",
            headers={"Authorization": f"Bearer {token}"},
            json={"messaging_product": "whatsapp", "to": destination, "type": "text", "text": {"body": message.body}}
        )
        return data.get("messages", [{}])[0].get("id", "whatsapp")
    if conversation.channel in {"instagram", "facebook"}:
        recipient_id = config.get("ig_user_id") if conversation.channel == "instagram" else config.get("page_id")
        token = credentials.get("access_token")
        if not recipient_id or not token:
            raise RuntimeError("Meta Graph API credentials are incomplete")
        data = post_provider(
            f"https://graph.facebook.com/v21.0/{recipient_id}/messages",
            headers={"Authorization": f"Bearer {token}"},
            json={"recipient": {"id": destination}, "message": {"text": message.body}}
        )
        return data.get("message_id", "meta")
    if conversation.channel == "telegram":
        token = credentials.get("bot_token")
        if not token:
            raise RuntimeError("Telegram bot token is missing")
        data = post_provider(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": destination, "text": message.body}
        )
        if not data.get("ok"):
            raise RuntimeError("Telegram rejected the message")
        return str(data.get("result", {}).get("message_id", "telegram"))
    if conversation.channel == "chatwoot":
        base_url = config.get("base_url", "").rstrip("/")
        account_id = config.get("account_id")
        conversation_id = config.get("conversation_id")
        token = credentials.get("access_token")
        if not base_url or not account_id or not conversation_id or not token:
            raise RuntimeError("Chatwoot connection is incomplete")
        data = post_provider(
            f"{base_url}/api/v1/accounts/{account_id}/conversations/{conversation_id}/messages",
            headers={"api_access_token": token},
            json={"content": message.body, "message_type": "outgoing"}
        )
        return str(data.get("id", "chatwoot"))
    if conversation.channel == "evolution":
        base_url = config.get("base_url", "").rstrip("/")
        instance = config.get("instance")
        api_key = credentials.get("api_key")
        if not base_url or not instance or not api_key:
            raise RuntimeError("Evolution API connection is incomplete")
        data = post_provider(
            f"{base_url}/message/text/{instance}",
            headers={"apikey": api_key},
            json={"number": destination, "text": message.body}
        )
        return str(data.get("key", {}).get("id", "evolution"))
    raise RuntimeError("Unsupported delivery adapter")


def deliver_message(db: Session, conversation: Conversation, message: Message) -> Message:
    try:
        external_id = deliver_with_adapter(db, conversation, message)
        message.status = "sent"
        message.external_id = external_id
        message.error = None
        track(db, conversation.business_id, "message.sent", {"conversation_id": conversation.id, "channel": conversation.channel})
    except Exception as error:
        message.status = "failed"
        message.error = str(error)[:1000]
        audit(db, conversation.business_id, None, "message.delivery_failed", "message", message.id, {"error": message.error})
    db.commit()
    db.refresh(message)
    return message


def receive_message(
    db: Session,
    business_id: str,
    channel: str,
    external_sender_id: str,
    body: str,
    external_message_id: str | None = None,
    customer_name: str | None = None,
    subject: str = "",
    verified_identity: bool = True
) -> tuple[Conversation, Message]:
    identity = db.scalar(
        select(CustomerIdentity).where(
            CustomerIdentity.business_id == business_id,
            CustomerIdentity.channel == channel,
            CustomerIdentity.external_id == external_sender_id
        )
    )
    customer = db.get(Customer, identity.customer_id) if identity else None
    if not customer and channel == "email":
        matches = db.scalars(select(Customer).where(Customer.business_id == business_id, Customer.email == external_sender_id)).all()
        if len(matches) == 1:
            customer = matches[0]
    if not customer:
        customer = Customer(
            business_id=business_id,
            name=customer_name or f"{channel.title()} customer",
            email=external_sender_id if channel == "email" else None,
            phone=external_sender_id if channel == "whatsapp" else None,
            status="new_lead"
        )
        db.add(customer)
        db.flush()
        db.add(CustomerIdentity(
            business_id=business_id,
            customer_id=customer.id,
            channel=channel,
            external_id=external_sender_id,
            verified=verified_identity
        ))
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.business_id == business_id,
            Conversation.channel == channel,
            Conversation.external_id == external_sender_id
        )
    )
    if not conversation:
        conversation = Conversation(
            business_id=business_id,
            customer_id=customer.id,
            channel=channel,
            external_id=external_sender_id,
            subject=subject or f"{channel.title()} conversation"
        )
        db.add(conversation)
        db.flush()
    message = Message(
        id=new_id(),
        business_id=business_id,
        conversation_id=conversation.id,
        customer_id=customer.id,
        direction="inbound",
        channel=channel,
        external_id=external_message_id,
        body=body,
        status="received"
    )
    db.add(message)
    track(db, business_id, "message.received", {"conversation_id": conversation.id, "channel": channel})
    db.commit()
    from .automations import trigger_automations

    trigger_automations(db, business_id, "email.received" if channel == "email" else "message.received", {
        "conversation_id": conversation.id,
        "message_id": message.id,
        "customer_id": customer.id,
        "channel": channel,
        "body": body
    })
    db.refresh(conversation)
    db.refresh(message)
    return conversation, message
