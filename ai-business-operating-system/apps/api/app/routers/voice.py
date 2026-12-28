import base64
import hashlib
import hmac

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import AuthContext, get_current_context, require_roles
from ..models import Call, Customer, DoNotCall
from ..rate_limit import limiter
from ..schemas import CallCreate, CallUpdate, DoNotCallCreate
from ..services.messaging import credentials_for
from ..services.voice import apply_call_event, create_livekit_token, ensure_call_permitted, start_call
from ..utils import as_dict, audit

router = APIRouter(prefix="/api", tags=["voice"])
writer = require_roles("owner", "admin")


@router.get("/calls")
def list_calls(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return [as_dict(call) for call in db.scalars(select(Call).where(Call.business_id == context.business.id).order_by(Call.created_at.desc()).limit(200)).all()]


@router.post("/calls", status_code=201)
def create_call(payload: CallCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    customer = db.get(Customer, payload.customer_id)
    if not customer or customer.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Customer not found")
    try:
        ensure_call_permitted(db, customer, payload.phone, payload.consent_verified)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    call = Call(business_id=context.business.id, **payload.model_dump())
    db.add(call)
    db.flush()
    audit(db, context.business.id, context.user.id, "call.scheduled", "call", call.id, {"customer_id": customer.id})
    db.commit()
    return as_dict(call)


@router.post("/calls/{call_id}/start")
def start_voice_call(call_id: str, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    call = db.get(Call, call_id)
    if not call or call.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Call not found")
    try:
        start_call(db, call)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except (RuntimeError, ValueError) as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    audit(db, context.business.id, context.user.id, "call.started", "call", call.id, {"provider_id": call.provider_id})
    db.commit()
    return as_dict(call)


@router.patch("/calls/{call_id}")
def update_call(call_id: str, payload: CallUpdate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    call = db.get(Call, call_id)
    if not call or call.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Call not found")
    call.status = payload.status
    call.duration_seconds = payload.duration_seconds
    call.outcome = payload.outcome
    db.commit()
    return as_dict(call)


@router.get("/do-not-call")
def list_do_not_call(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return [as_dict(item) for item in db.scalars(select(DoNotCall).where(DoNotCall.business_id == context.business.id)).all()]


@router.post("/do-not-call", status_code=201)
def add_do_not_call(payload: DoNotCallCreate, context: AuthContext = Depends(writer), db: Session = Depends(get_db)):
    existing = db.scalar(select(DoNotCall).where(DoNotCall.business_id == context.business.id, DoNotCall.phone == payload.phone))
    if existing:
        return as_dict(existing)
    item = DoNotCall(business_id=context.business.id, **payload.model_dump())
    db.add(item)
    db.commit()
    return as_dict(item)


@router.delete("/do-not-call/{item_id}")
def remove_do_not_call(item_id: str, context: AuthContext = Depends(require_roles("owner")), db: Session = Depends(get_db)):
    item = db.get(DoNotCall, item_id)
    if not item or item.business_id != context.business.id:
        raise HTTPException(status_code=404, detail="Do-not-call entry not found")
    db.delete(item)
    db.commit()
    return {"status": "deleted"}


@router.post("/livekit/token")
def livekit_token(identity: str = Body(...), room: str = Body(...), name: str = Body("")):
    try:
        return create_livekit_token(identity, room, name)
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def valid_twilio_signature(request: Request, params: dict, auth_token: str) -> bool:
    signature = request.headers.get("X-Twilio-Signature", "")
    url = str(request.url)
    for key, value in sorted(params.items()):
        url += key + value
    expected = base64.b64encode(hmac.new(auth_token.encode(), url.encode(), hashlib.sha1).digest()).decode()
    return hmac.compare_digest(expected, signature)


@router.post("/webhooks/voice/{business_id}/{call_id}")
@limiter.limit("30/minute")
async def voice_event(business_id: str, call_id: str, request: Request, db: Session = Depends(get_db)):
    call = db.get(Call, call_id)
    if not call or call.business_id != business_id:
        raise HTTPException(status_code=404, detail="Call not found")
    from ..services.messaging import find_integration

    integration = find_integration(db, business_id, "twilio")
    credentials = credentials_for(integration) if integration else {}
    auth_token = credentials.get("auth_token") or get_settings().twilio_auth_token
    params = await request.form()
    if not auth_token or not valid_twilio_signature(request, dict(params), auth_token):
        raise HTTPException(status_code=403, detail="Invalid voice webhook signature")
    apply_call_event(
        db,
        call,
        params.get("CallStatus", call.status),
        int(params.get("Duration", call.duration_seconds or 0)),
        params.get("CallStatus"),
        params.get("RecordingUrl")
    )
    return {"status": "ok"}
