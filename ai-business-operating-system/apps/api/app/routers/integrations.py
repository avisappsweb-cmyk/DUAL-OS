import imaplib

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import AuthContext, get_current_context, require_roles
from ..defaults import INTEGRATIONS
from ..models import Integration
from ..schemas import IntegrationUpsert
from ..security import SecureBox
from ..services.email import refresh_oauth_if_needed, sync_emails
from ..services.messaging import credentials_for
from ..utils import as_dict, audit

router = APIRouter(prefix="/api/integrations", tags=["integrations"])
owner_writer = require_roles("owner")
CATALOG = {item["key"]: item for item in INTEGRATIONS}


def safe_error(error: Exception) -> str:
    if isinstance(error, httpx.HTTPStatusError):
        return f"Provider returned HTTP {error.response.status_code}"
    if isinstance(error, httpx.HTTPError):
        return "Provider network request failed"
    return str(error)[:1000]


def owned_integration(db: Session, business_id: str, key: str) -> Integration:
    integration = db.scalar(select(Integration).where(Integration.business_id == business_id, Integration.key == key))
    if not integration:
        raise HTTPException(status_code=404, detail="Integration is not configured")
    return integration


@router.get("")
def list_integrations(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    stored = {integration.key: integration for integration in db.scalars(select(Integration).where(Integration.business_id == context.business.id)).all()}
    result = []
    for definition in INTEGRATIONS:
        integration = stored.get(definition["key"])
        item = {**definition}
        if integration:
            item.update({
                "status": integration.status,
                "config": integration.config or {},
                "last_error": integration.last_error,
                "updated_at": integration.updated_at
            })
        else:
            item["status"] = definition["availability"] if definition["availability"] in {"approval_required", "unavailable"} else "disconnected"
            item["config"] = {}
            item["last_error"] = None
        item.pop("credentials_encrypted", None)
        result.append(item)
    return result


@router.put("/{key}")
def save_integration(key: str, payload: IntegrationUpsert, context: AuthContext = Depends(owner_writer), db: Session = Depends(get_db)):
    definition = CATALOG.get(key)
    if not definition:
        raise HTTPException(status_code=404, detail="Unknown integration")
    if definition["availability"] == "unavailable":
        raise HTTPException(status_code=422, detail=definition["description"])
    integration = db.scalar(select(Integration).where(Integration.business_id == context.business.id, Integration.key == key))
    if not integration:
        integration = Integration(business_id=context.business.id, key=key, name=definition["name"], provider=definition["provider"])
        db.add(integration)
    box = SecureBox()
    existing_credentials = box.decrypt(integration.credentials_encrypted or {}) if integration.credentials_encrypted else {}
    credentials = payload.credentials or existing_credentials
    integration.name = payload.name or definition["name"]
    integration.provider = payload.provider or definition["provider"]
    integration.config = payload.config
    integration.credentials_encrypted = box.encrypt(credentials)
    integration.status = "connected" if definition["provider"] == "native" else "pending_verification"
    integration.last_error = None
    db.flush()
    audit(db, context.business.id, context.user.id, "integration.saved", "integration", integration.id, {"key": key})
    db.commit()
    return {key: value for key, value in as_dict(integration).items() if key != "credentials_encrypted"}


@router.post("/{key}/test")
def test_integration(key: str, context: AuthContext = Depends(owner_writer), db: Session = Depends(get_db)):
    integration = owned_integration(db, context.business.id, key)
    definition = CATALOG.get(key)
    if not definition:
        raise HTTPException(status_code=404, detail="Unknown integration")
    config = integration.config or {}
    credentials = credentials_for(integration)
    detail = "Connection verified"
    try:
        provider = integration.provider
        if provider == "native":
            detail = "Native inbox is active"
        elif provider == "whatsapp_cloud":
            response = httpx.get(f"https://graph.facebook.com/v21.0/{config.get('phone_number_id')}", headers={"Authorization": f"Bearer {credentials.get('access_token')}"}, timeout=30)
            response.raise_for_status()
        elif provider == "meta_graph":
            recipient = config.get("ig_user_id") or config.get("page_id")
            response = httpx.get(f"https://graph.facebook.com/v21.0/{recipient}", headers={"Authorization": f"Bearer {credentials.get('access_token')}"}, timeout=30)
            response.raise_for_status()
        elif provider == "telegram_bot":
            response = httpx.get(f"https://api.telegram.org/bot{credentials.get('bot_token')}/getMe", timeout=30)
            response.raise_for_status()
            if not response.json().get("ok"):
                raise RuntimeError("Telegram rejected the bot token")
        elif provider == "imap_smtp":
            imap_class = imaplib.IMAP4_SSL if config.get("imap_ssl", True) else imaplib.IMAP4
            with imap_class(config.get("imap_host"), int(config.get("imap_port", 993)), timeout=30) as client:
                client.login(credentials.get("username"), credentials.get("password"))
                client.select(config.get("mailbox", "INBOX"))
                client.logout()
        elif provider in {"gmail_api", "graph_email"}:
            credentials = refresh_oauth_if_needed(db, integration)
            if provider == "gmail_api":
                response = httpx.get("https://gmail.googleapis.com/gmail/v1/users/me/profile", headers={"Authorization": f"Bearer {credentials.get('access_token')}"}, timeout=30)
            else:
                response = httpx.get("https://graph.microsoft.com/v1.0/me", headers={"Authorization": f"Bearer {credentials.get('access_token')}"}, timeout=30)
            response.raise_for_status()
        elif provider == "twilio":
            account_sid = credentials.get("account_sid")
            response = httpx.get(f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}.json", auth=(account_sid, credentials.get("auth_token")), timeout=30)
            response.raise_for_status()
        elif provider == "chatwoot_api":
            response = httpx.get(f"{config.get('base_url', '').rstrip('/')}/api/v1/accounts/{config.get('account_id')}", headers={"api_access_token": credentials.get('access_token')}, timeout=30)
            response.raise_for_status()
        elif provider == "evolution_api":
            response = httpx.get(f"{config.get('base_url', '').rstrip('/')}/instance/fetchInstances", headers={"apikey": credentials.get('api_key')}, timeout=30)
            response.raise_for_status()
        elif provider == "twenty_graphql":
            response = httpx.post(f"{config.get('base_url', '').rstrip('/')}/graphql", headers={"Authorization": f"Bearer {credentials.get('access_token')}"}, json={"query": "query { me { id } }"}, timeout=30)
            response.raise_for_status()
            if response.json().get("errors"):
                raise RuntimeError("Twenty CRM GraphQL request was rejected")
        elif provider == "n8n_webhook":
            if not config.get("webhook_url", "").startswith(("https://", "http://")):
                raise RuntimeError("A valid n8n webhook URL is required")
            detail = "Webhook URL saved; no request was sent during verification"
        elif provider == "livekit":
            detail = "LiveKit settings saved; test a room connection from the voice client"
        else:
            raise RuntimeError("This integration requires platform approval or does not have a verification adapter")
        integration.status = "connected" if provider not in {"livekit"} else "pending_verification"
        integration.last_error = None
    except Exception as error:
        integration.status = "failed"
        integration.last_error = safe_error(error)
        detail = integration.last_error
    db.commit()
    audit(db, context.business.id, context.user.id, "integration.tested", "integration", integration.id, {"key": key, "status": integration.status})
    return {"status": integration.status, "detail": detail}


@router.post("/{key}/sync")
def sync_integration(key: str, context: AuthContext = Depends(owner_writer), db: Session = Depends(get_db)):
    integration = owned_integration(db, context.business.id, key)
    if integration.provider not in {"imap_smtp", "gmail_api", "graph_email"}:
        raise HTTPException(status_code=422, detail="Manual synchronization is available for email integrations")
    try:
        result = sync_emails(db, context.business.id, key)
    except Exception as error:
        integration.status = "failed"
        integration.last_error = safe_error(error)
        db.commit()
        raise HTTPException(status_code=502, detail=integration.last_error) from error
    integration.status = "connected"
    integration.last_error = None
    db.commit()
    return {"status": "synced", "messages": result}


@router.delete("/{key}")
def disconnect_integration(key: str, context: AuthContext = Depends(owner_writer), db: Session = Depends(get_db)):
    integration = owned_integration(db, context.business.id, key)
    integration.status = "disconnected"
    integration.credentials_encrypted = {}
    integration.config = {}
    integration.last_error = None
    audit(db, context.business.id, context.user.id, "integration.disconnected", "integration", integration.id, {"key": key})
    db.commit()
    return {"status": "disconnected"}
