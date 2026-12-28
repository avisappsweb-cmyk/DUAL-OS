from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    business_name: str = Field(min_length=1, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class BusinessSelectRequest(BaseModel):
    business_id: str


class ProfileUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=12, max_length=128)


class BusinessUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    ai_mode: str | None = None
    emergency_stopped: bool | None = None
    settings: dict[str, Any] | None = None


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = None
    status: str = "new_lead"
    tags: list[str] = []
    notes: str = ""
    preferences: dict[str, Any] = {}


class CustomerUpdate(BaseModel):
    name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    status: str | None = None
    tags: list[str] | None = None
    notes: str | None = None
    preferences: dict[str, Any] | None = None


class IdentityCreate(BaseModel):
    channel: str
    external_id: str = Field(min_length=1)
    verified: bool = True


class ConsentCreate(BaseModel):
    channel: str
    purpose: str
    granted: bool


class ProductCreate(BaseModel):
    name: str
    description: str = ""
    price_cents: int = Field(ge=0)
    currency: str = "USD"
    active: bool = True


class MessageCreate(BaseModel):
    body: str = Field(min_length=1)
    agent_key: str = "customer_support"


class ConversationCreate(BaseModel):
    customer_id: str
    channel: str = "website"
    subject: str = ""


class AgentUpdate(BaseModel):
    mode: str
    enabled: bool
    permissions: dict[str, Any] = {}


class AgentExecute(BaseModel):
    input: str = Field(min_length=1)
    customer_id: str | None = None


class IntegrationUpsert(BaseModel):
    name: str
    provider: str
    config: dict[str, Any] = {}
    credentials: dict[str, Any] = {}


class AutomationUpsert(BaseModel):
    name: str
    trigger_type: str
    trigger_config: dict[str, Any] = {}
    action_type: str
    action_config: dict[str, Any] = {}
    enabled: bool = True


class TriggerRequest(BaseModel):
    trigger_type: str
    payload: dict[str, Any] = {}


class CallCreate(BaseModel):
    customer_id: str
    phone: str
    scheduled_for: datetime | None = None
    consent_verified: bool = False


class CallUpdate(BaseModel):
    status: str
    duration_seconds: int = Field(default=0, ge=0)
    outcome: str | None = None


class DoNotCallCreate(BaseModel):
    phone: str
    reason: str = "opt_out"


class FollowUpCreate(BaseModel):
    customer_id: str
    channel: str = "whatsapp"
    scheduled_for: datetime
    notes: str = ""


class QuoteItem(BaseModel):
    product_id: str
    quantity: int = Field(default=1, ge=1)


class QuoteCreate(BaseModel):
    customer_id: str
    items: list[QuoteItem] = Field(min_length=1)


class NotificationCreate(BaseModel):
    title: str
    body: str = ""
    type: str = "info"


class KnowledgeUpdate(BaseModel):
    filename: str | None = None
    text_content: str | None = None
    status: str | None = None
