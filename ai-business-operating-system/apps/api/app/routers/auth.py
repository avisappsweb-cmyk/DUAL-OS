from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import AuthContext, get_current_context
from ..defaults import AGENTS
from ..models import AgentConfig, Business, Membership, User
from ..rate_limit import limiter
from ..schemas import BusinessSelectRequest, LoginRequest, PasswordChange, ProfileUpdate, RegisterRequest
from ..security import create_access_token, clear_auth_cookies, hash_password, set_auth_cookies, verify_password
from ..utils import as_dict, audit, unique_slug

router = APIRouter(prefix="/api/auth", tags=["auth"])


def membership_dict(db: Session, user: User) -> list[dict]:
    memberships = db.scalars(select(Membership).where(Membership.user_id == user.id)).all()
    result = []
    for membership in memberships:
        business = db.get(Business, membership.business_id)
        result.append({"business_id": business.id, "name": business.name, "slug": business.slug, "role": membership.role})
    return result


def auth_payload(db: Session, user: User, business: Business, role: str, token: str, csrf: str, include_tokens: bool = False) -> dict:
    payload = {
        "user": {key: value for key, value in as_dict(user).items() if key != "password_hash"},
        "business": as_dict(business),
        "businesses": membership_dict(db, user)
    }
    if include_tokens:
        payload["access_token"] = token
        payload["csrf_token"] = csrf
    return payload


@router.post("/register")
@limiter.limit("5/minute")
def register(payload: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    business = Business(name=payload.business_name, slug=unique_slug(db, payload.business_name), ai_mode="approval")
    user = User(email=email, name=payload.name, password_hash=hash_password(payload.password))
    db.add(business)
    db.add(user)
    db.flush()
    db.add(Membership(business_id=business.id, user_id=user.id, role="owner"))
    for definition in AGENTS:
        db.add(AgentConfig(
            business_id=business.id,
            key=definition["key"],
            name=definition["name"],
            description=definition["description"],
            mode="approval",
            enabled=True,
            permissions=definition["permissions"]
        ))
    audit(db, business.id, user.id, "account.registered", "business", business.id)
    db.commit()
    token, csrf = create_access_token(user.id, business.id, "owner")
    set_auth_cookies(response, token, csrf)
    return auth_payload(db, user, business, "owner", token, csrf, request.headers.get("X-Client-Platform") == "native")


@router.post("/login")
@limiter.limit("5/minute")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash) or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    membership = db.scalar(select(Membership).where(Membership.user_id == user.id))
    if not membership:
        raise HTTPException(status_code=403, detail="No business membership found")
    business = db.get(Business, membership.business_id)
    token, csrf = create_access_token(user.id, business.id, membership.role)
    set_auth_cookies(response, token, csrf)
    return auth_payload(db, user, business, membership.role, token, csrf, request.headers.get("X-Client-Platform") == "native")


@router.post("/logout")
def logout(response: Response):
    clear_auth_cookies(response)
    return {"status": "logged_out"}


@router.get("/me")
def me(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return {
        "user": {key: value for key, value in as_dict(context.user).items() if key != "password_hash"},
        "business": as_dict(context.business),
        "membership": as_dict(context.membership),
        "businesses": membership_dict(db, context.user)
    }


@router.get("/businesses")
def businesses(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return membership_dict(db, context.user)


@router.post("/select-business")
def select_business(payload: BusinessSelectRequest, request: Request, response: Response, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    membership = db.scalar(select(Membership).where(Membership.user_id == context.user.id, Membership.business_id == payload.business_id))
    if not membership:
        raise HTTPException(status_code=403, detail="No access to this business")
    business = db.get(Business, membership.business_id)
    token, csrf = create_access_token(context.user.id, business.id, membership.role)
    set_auth_cookies(response, token, csrf)
    return auth_payload(db, context.user, business, membership.role, token, csrf, request.headers.get("X-Client-Platform") == "native")


@router.put("/profile")
def update_profile(payload: ProfileUpdate, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    email = payload.email.lower()
    existing = db.scalar(select(User).where(User.email == email, User.id != context.user.id))
    if existing:
        raise HTTPException(status_code=409, detail="Email is already in use")
    context.user.name = payload.name
    context.user.email = email
    audit(db, context.business.id, context.user.id, "profile.updated", "user", context.user.id)
    db.commit()
    return {key: value for key, value in as_dict(context.user).items() if key != "password_hash"}


@router.put("/password")
def change_password(payload: PasswordChange, context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, context.user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    context.user.password_hash = hash_password(payload.new_password)
    audit(db, context.business.id, context.user.id, "password.changed", "user", context.user.id)
    db.commit()
    return {"status": "password_updated"}
