import base64
import imaplib
import smtplib
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import parseaddr
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Integration, Message
from ..security import SecureBox
from .messaging import find_integration, receive_message


def email_integration(db: Session, business_id: str) -> Integration:
    for key in ("imap_smtp", "gmail", "outlook"):
        integration = find_integration(db, business_id, key)
        if integration and integration.status == "connected":
            return integration
    raise RuntimeError("Connect Gmail, Outlook, or IMAP/SMTP before using email")


def refresh_oauth_if_needed(db: Session, integration: Integration) -> dict:
    box = SecureBox()
    credentials = box.decrypt(integration.credentials_encrypted or {})
    expires_at = credentials.get("expires_at")
    if not expires_at or datetime.fromisoformat(expires_at) > datetime.now(timezone.utc):
        return credentials
    refresh_token = credentials.get("refresh_token")
    client_id = credentials.get("client_id")
    client_secret = credentials.get("client_secret")
    if not refresh_token or not client_id or not client_secret:
        raise RuntimeError("OAuth access token expired and refresh credentials are incomplete")
    token_url = integration.config.get("token_url")
    if integration.provider == "gmail_api":
        token_url = token_url or "https://oauth2.googleapis.com/token"
    elif integration.provider == "graph_email":
        token_url = token_url or "https://login.microsoftonline.com/common/oauth2/v2.0/token"
    if not token_url:
        raise RuntimeError("OAuth token endpoint is not configured")
    response = httpx.post(
        token_url,
        data={"client_id": client_id, "client_secret": client_secret, "refresh_token": refresh_token, "grant_type": "refresh_token"},
        timeout=30
    )
    response.raise_for_status()
    data = response.json()
    credentials["access_token"] = data["access_token"]
    credentials["expires_at"] = (datetime.now(timezone.utc).timestamp() + int(data.get("expires_in", 3600)))
    credentials["expires_at"] = datetime.fromtimestamp(float(credentials["expires_at"]), timezone.utc).isoformat()
    integration.credentials_encrypted = box.encrypt(credentials)
    db.commit()
    return credentials


def mime_message(to: str, subject: str, body: str, from_address: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = from_address
    message["To"] = to
    message["Subject"] = subject or "Re: your enquiry"
    message.set_content(body)
    return message


def send_email(db: Session, business_id: str, body: str, to: str, subject: str) -> str:
    integration = email_integration(db, business_id)
    box = SecureBox()
    if integration.provider == "imap_smtp":
        credentials = box.decrypt(integration.credentials_encrypted or {})
        config = integration.config or {}
        host = config.get("smtp_host")
        port = int(config.get("smtp_port", 465))
        username = credentials.get("username")
        password = credentials.get("password")
        from_address = config.get("from_email") or username
        if not host or not username or not password or not from_address:
            raise RuntimeError("IMAP/SMTP connection is incomplete")
        message = mime_message(to, subject, body, from_address)
        smtp_class = smtplib.SMTP_SSL if config.get("smtp_ssl", True) else smtplib.SMTP
        with smtp_class(host, port, timeout=30) as client:
            if not config.get("smtp_ssl", True):
                client.starttls()
            client.login(username, password)
            client.send_message(message)
        return f"smtp:{message['Message-ID'] or 'sent'}"
    credentials = refresh_oauth_if_needed(db, integration)
    token = credentials.get("access_token")
    if not token:
        raise RuntimeError("OAuth access token is missing")
    if integration.provider == "gmail_api":
        from_address = integration.config.get("from_email") or credentials.get("email")
        if not from_address:
            raise RuntimeError("Gmail sender address is missing")
        message = mime_message(to, subject, body, from_address)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode().rstrip("=")
        response = httpx.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={"Authorization": f"Bearer {token}"},
            json={"raw": raw},
            timeout=30
        )
        response.raise_for_status()
        return response.json().get("id", "gmail")
    if integration.provider == "graph_email":
        response = httpx.post(
            "https://graph.microsoft.com/v1.0/me/sendMail",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": {"subject": subject or "Re: your enquiry", "body": {"contentType": "Text", "content": body}, "toRecipients": [{"emailAddress": {"address": to}}]}},
            timeout=30
        )
        response.raise_for_status()
        return "graph"
    raise RuntimeError("Unsupported email provider")


def decode_body(data: str) -> str:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")


def gmail_text(payload: dict) -> str:
    if payload.get("body", {}).get("data"):
        return decode_body(payload["body"]["data"])
    for part in payload.get("parts", []):
        text = gmail_text(part)
        if text:
            return text
    return ""


def parse_imap_message(data: bytes) -> dict:
    message = BytesParser(policy=policy.default).parsebytes(data)
    body = ""
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                body = part.get_content()
                break
    else:
        body = message.get_content()
    from_name, from_address = parseaddr(message.get("From", ""))
    return {
        "id": message.get("Message-ID", ""),
        "from_name": from_name,
        "from_address": from_address,
        "subject": message.get("Subject", ""),
        "body": body
    }


def sync_emails(db: Session, business_id: str, integration_key: str | None = None, limit: int = 20) -> list[dict]:
    integration = find_integration(db, business_id, integration_key) if integration_key else email_integration(db, business_id)
    if not integration or integration.status != "connected":
        raise RuntimeError("Email integration is not connected")
    box = SecureBox()
    processed = []
    if integration.provider == "imap_smtp":
        credentials = box.decrypt(integration.credentials_encrypted or {})
        config = integration.config or {}
        host = config.get("imap_host")
        port = int(config.get("imap_port", 993))
        username = credentials.get("username")
        password = credentials.get("password")
        if not host or not username or not password:
            raise RuntimeError("IMAP connection is incomplete")
        imap_class = imaplib.IMAP4_SSL if config.get("imap_ssl", True) else imaplib.IMAP4
        with imap_class(host, port, timeout=30) as client:
            client.login(username, password)
            client.select(config.get("mailbox", "INBOX"))
            status, data = client.search(None, "UNSEEN")
            if status != "OK":
                raise RuntimeError("IMAP search failed")
            ids = data[0].split()[:limit]
            for message_id in ids:
                status, fetched = client.fetch(message_id, "(RFC822)")
                if status != "OK":
                    continue
                raw = fetched[0][1]
                parsed = parse_imap_message(raw)
                processed.append(sync_one(db, business_id, parsed, integration.key))
                client.store(message_id, "+FLAGS", "\\Seen")
            client.logout()
        return processed
    credentials = refresh_oauth_if_needed(db, integration)
    token = credentials.get("access_token")
    if integration.provider == "gmail_api":
        headers = {"Authorization": f"Bearer {token}"}
        response = httpx.get("https://gmail.googleapis.com/gmail/v1/users/me/messages", headers=headers, params={"q": "is:unread", "maxResults": limit}, timeout=30)
        response.raise_for_status()
        for item in response.json().get("messages", []):
            detail = httpx.get(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{item['id']}", headers=headers, params={"format": "full"}, timeout=30)
            detail.raise_for_status()
            message = detail.json()
            request_headers = {header["name"].lower(): header.get("value", "") for header in message["payload"].get("headers", [])}
            from_name, from_address = parseaddr(request_headers.get("from", ""))
            parsed = {
                "id": message["id"],
                "from_name": from_name,
                "from_address": from_address,
                "subject": request_headers.get("subject", ""),
                "body": gmail_text(message["payload"])
            }
            processed.append(sync_one(db, business_id, parsed, integration.key))
            httpx.post(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{item['id']}/modify", headers=headers, json={"removeLabelIds": ["UNREAD"]}, timeout=30).raise_for_status()
        return processed
    if integration.provider == "graph_email":
        headers = {"Authorization": f"Bearer {token}"}
        response = httpx.get("https://graph.microsoft.com/v1.0/me/messages", headers=headers, params={"$filter": "isRead eq false", "$top": limit}, timeout=30)
        response.raise_for_status()
        for message in response.json().get("value", []):
            parsed = {
                "id": message["id"],
                "from_name": message.get("from", {}).get("emailAddress", {}).get("name", ""),
                "from_address": message.get("from", {}).get("emailAddress", {}).get("address", ""),
                "subject": message.get("subject", ""),
                "body": message.get("body", {}).get("content", "")
            }
            processed.append(sync_one(db, business_id, parsed, integration.key))
            httpx.patch(f"https://graph.microsoft.com/v1.0/me/messages/{message['id']}", headers=headers, json={"isRead": True}, timeout=30).raise_for_status()
        return processed
    raise RuntimeError("Unsupported email provider")


def sync_one(db: Session, business_id: str, parsed: dict, integration_key: str) -> dict:
    external_id = parsed.get("id") or parsed.get("from_address")
    existing = db.scalar(
        select(Message).where(
            Message.business_id == business_id,
            Message.channel == "email",
            Message.external_id == external_id
        )
    )
    if existing:
        return {"id": existing.id, "status": "duplicate"}
    if not parsed.get("from_address"):
        return {"id": None, "status": "skipped", "reason": "Sender address missing"}
    conversation, message = receive_message(
        db,
        business_id,
        "email",
        parsed["from_address"],
        parsed.get("body") or parsed.get("subject") or "",
        external_message_id=external_id,
        customer_name=parsed.get("from_name"),
        subject=parsed.get("subject", ""),
        verified_identity=False
    )
    return {"id": message.id, "conversation_id": conversation.id, "status": "received"}
