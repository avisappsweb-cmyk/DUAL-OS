import base64
import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import Response
from cryptography.fernet import Fernet, InvalidToken

from .config import get_settings

SESSION_COOKIE = "aibios_session"
CSRF_COOKIE = "aibios_csrf"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_access_token(user_id: str, business_id: str, role: str) -> tuple[str, str]:
    settings = get_settings()
    csrf = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "bid": business_id,
        "role": role,
        "csrf": csrf,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes)
    }
    token = jwt.encode(payload, settings.app_secret_key, algorithm="HS256")
    return token, csrf


def decode_access_token(token: str) -> dict[str, Any]:
    payload = jwt.decode(token, get_settings().app_secret_key, algorithms=["HS256"])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def set_auth_cookies(response: Response, token: str, csrf: str) -> None:
    settings = get_settings()
    max_age = settings.access_token_minutes * 60
    response.set_cookie(SESSION_COOKIE, token, max_age=max_age, httponly=True, secure=settings.secure_cookies, samesite="strict", path="/")
    response.set_cookie(CSRF_COOKIE, csrf, max_age=max_age, httponly=False, secure=settings.secure_cookies, samesite="strict", path="/")


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")


class SecureBox:
    def __init__(self) -> None:
        settings = get_settings()
        key = settings.encryption_key
        if not key:
            digest = hashlib.sha256(settings.app_secret_key.encode()).digest()
            key = base64.urlsafe_b64encode(digest).decode()
        try:
            self.fernet = Fernet(key.encode())
        except ValueError:
            digest = hashlib.sha256(key.encode()).digest()
            self.fernet = Fernet(base64.urlsafe_b64encode(digest))

    def encrypt(self, value: dict[str, Any]) -> dict[str, str]:
        if not value:
            return {}
        token = self.fernet.encrypt(json.dumps(value).encode()).decode()
        return {"ciphertext": token}

    def decrypt(self, value: dict[str, str]) -> dict[str, Any]:
        if not value or "ciphertext" not in value:
            return {}
        try:
            return json.loads(self.fernet.decrypt(value["ciphertext"].encode()))
        except InvalidToken as error:
            raise ValueError("Stored credentials cannot be decrypted") from error
