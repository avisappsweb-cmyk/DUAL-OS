from dataclasses import dataclass
from typing import Callable

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .models import Business, Membership, User
from .security import CSRF_COOKIE, SESSION_COOKIE, decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


@dataclass
class AuthContext:
    user: User
    membership: Membership
    business: Business
    token_payload: dict


def get_current_context(
    request: Request,
    db: Session = Depends(get_db),
    bearer: str | None = Depends(oauth2_scheme),
    business_id: str | None = Header(default=None, alias="X-Business-ID")
) -> AuthContext:
    token = bearer or request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = decode_access_token(token)
    except jwt.InvalidTokenError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session") from error
    if not bearer and request.method not in {"GET", "HEAD", "OPTIONS"}:
        expected = payload.get("csrf")
        supplied = request.headers.get("X-CSRF-Token")
        cookie_csrf = request.cookies.get(CSRF_COOKIE)
        if not expected or supplied != expected or cookie_csrf != expected:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")
    user = db.get(User, payload.get("sub"))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is inactive")
    selected_business = business_id or payload.get("bid")
    membership = db.scalar(select(Membership).where(Membership.user_id == user.id, Membership.business_id == selected_business))
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No access to this business")
    business = db.get(Business, membership.business_id)
    if not business:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business not found")
    return AuthContext(user=user, membership=membership, business=business, token_payload=payload)


def require_roles(*roles: str) -> Callable[[AuthContext], AuthContext]:
    def dependency(context: AuthContext = Depends(get_current_context)) -> AuthContext:
        if context.membership.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return context

    return dependency


def owner_context(context: AuthContext = Depends(get_current_context)) -> AuthContext:
    if context.membership.role != "owner":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner permission required")
    return context
