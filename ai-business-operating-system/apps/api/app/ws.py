from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from .database import SessionLocal
from .models import Conversation, Membership, User
from .security import SESSION_COOKIE, decode_access_token
from .utils import as_dict

router = APIRouter()
connections: dict[str, set[WebSocket]] = {}


@router.websocket("/api/ws/{business_id}")
async def conversation_socket(websocket: WebSocket, business_id: str):
    token = websocket.query_params.get("token") or websocket.cookies.get(SESSION_COOKIE)
    if not token:
        await websocket.close(code=4401)
        return
    try:
        payload = decode_access_token(token)
    except Exception:
        await websocket.close(code=4401)
        return
    db = SessionLocal()
    try:
        user = db.get(User, payload.get("sub"))
        membership = db.scalar(select(Membership).where(Membership.user_id == payload.get("sub"), Membership.business_id == business_id))
        if not user or not user.is_active or not membership or payload.get("bid") != business_id:
            await websocket.close(code=4403)
            return
    finally:
        db.close()
    await websocket.accept()
    connections.setdefault(business_id, set()).add(websocket)
    await websocket.send_json({"type": "ready", "business_id": business_id})
    try:
        while True:
            message = await websocket.receive_json()
            if message.get("type") == "sync":
                db = SessionLocal()
                try:
                    records = db.scalars(select(Conversation).where(Conversation.business_id == business_id).order_by(Conversation.updated_at.desc()).limit(50)).all()
                    await websocket.send_json({"type": "sync", "conversations": [as_dict(record) for record in records]})
                finally:
                    db.close()
            else:
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        connections.get(business_id, set()).discard(websocket)
