from datetime import datetime, timedelta, timezone

import httpx
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import ConsentRecord, DoNotCall, Customer, Integration
from ..security import SecureBox
from .messaging import find_integration


def ensure_call_permitted(db: Session, customer: Customer, phone: str, consent_verified: bool) -> None:
    blocked = db.scalar(
        select(DoNotCall).where(DoNotCall.business_id == customer.business_id, DoNotCall.phone == phone)
    )
    if blocked:
        raise PermissionError("This number is on the do-not-call list")
    if consent_verified:
        return
    consent = db.scalar(
        select(ConsentRecord).where(
            ConsentRecord.business_id == customer.business_id,
            ConsentRecord.customer_id == customer.id,
            ConsentRecord.channel == "phone",
            ConsentRecord.purpose == "voice_call",
            ConsentRecord.granted.is_(True)
        )
    )
    if not consent and not (customer.consent or {}).get("voice_call"):
        raise PermissionError("Verified voice-call consent is required")


def telephony_configuration(db: Session, business_id: str) -> tuple[str, str, str, str, bool]:
    settings = get_settings()
    integration = find_integration(db, business_id, "twilio")
    config = integration.config if integration and integration.status == "connected" else {}
    credentials = SecureBox().decrypt(integration.credentials_encrypted or {}) if integration else {}
    account_sid = credentials.get("account_sid") or settings.twilio_account_sid
    auth_token = credentials.get("auth_token") or settings.twilio_auth_token
    from_number = config.get("from_number") or settings.twilio_from_number
    voice_url = config.get("voice_url") or settings.twilio_voice_url
    if not account_sid or not auth_token or not from_number or not voice_url:
        raise RuntimeError("A programmable telephony provider is not configured")
    allow_recording = settings.allow_call_recording and bool(config.get("allow_recording", False))
    return account_sid, auth_token, from_number, voice_url, allow_recording


def start_call(db: Session, call) -> None:
    customer = db.get(Customer, call.customer_id)
    if not customer or customer.business_id != call.business_id:
        raise ValueError("Customer not found")
    if call.direction != "outbound":
        raise ValueError("Only outbound calls can be started by this endpoint")
    if call.scheduled_for and call.scheduled_for > datetime.now(timezone.utc):
        raise RuntimeError("This call is scheduled for a future time")
    ensure_call_permitted(db, customer, call.phone, call.consent_verified)
    account_sid, auth_token, from_number, voice_url, allow_recording = telephony_configuration(db, call.business_id)
    integration = find_integration(db, call.business_id, "twilio")
    config = integration.config if integration else {}
    try:
        response = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Calls.json",
            auth=(account_sid, auth_token),
            data={"To": call.phone, "From": from_number, "Url": voice_url, "Record": "true" if allow_recording else "false"},
            timeout=30
        )
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPStatusError as error:
        raise RuntimeError(f"Telephony provider returned HTTP {error.response.status_code}") from error
    except httpx.HTTPError as error:
        raise RuntimeError("Telephony provider network request failed") from error
    call.provider_id = data.get("sid")
    call.status = data.get("status", "queued")
    call.recording_url = None
    call.error = None
    if not allow_recording and config.get("recording_notice"):
        call.outcome = "recording_disabled"
    db.commit()
    db.refresh(call)


def create_livekit_token(identity: str, room: str, name: str = "") -> dict:
    settings = get_settings()
    if not settings.livekit_url or not settings.livekit_api_key or not settings.livekit_api_secret:
        raise RuntimeError("LiveKit is not configured")
    now = datetime.now(timezone.utc)
    claims = {
        "sub": identity,
        "name": name or identity,
        "iss": settings.livekit_api_key,
        "nbf": now - timedelta(seconds=10),
        "exp": now + timedelta(hours=6),
        "video": {
            "roomJoin": True,
            "room": room,
            "canPublish": True,
            "canSubscribe": True,
            "canPublishData": True
        }
    }
    token = jwt.encode(claims, settings.livekit_api_secret, algorithm="HS256")
    return {"url": settings.livekit_url, "token": token, "room": room, "identity": identity}


def apply_call_event(db: Session, call, status: str, duration_seconds: int = 0, outcome: str | None = None, recording_url: str | None = None) -> None:
    call.status = status
    call.duration_seconds = max(0, duration_seconds)
    call.outcome = outcome
    if recording_url and get_settings().allow_call_recording:
        call.recording_url = recording_url
    db.commit()
    db.refresh(call)
