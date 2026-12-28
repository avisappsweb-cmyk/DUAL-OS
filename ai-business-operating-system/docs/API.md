# API reference

Base URL: `/api`. All responses are JSON unless a webhook verification endpoint returns a challenge value.

## Authentication

Web clients use the `aibios_session` HttpOnly cookie and send `X-CSRF-Token` on mutating requests. Native clients send `X-Client-Platform: native` during login/registration and then use `Authorization: Bearer <token>`. Business members can select a tenant with `X-Business-ID`.

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/register` | Create user, business, owner membership, and nine agent configurations |
| POST | `/auth/login` | Create a session |
| POST | `/auth/logout` | Clear the web session |
| GET | `/auth/me` | Current user, business, membership, and workspaces |
| GET | `/auth/businesses` | Memberships for the current user |
| POST | `/auth/select-business` | Switch workspace |
| PUT | `/auth/profile` | Update name and email |
| PUT | `/auth/password` | Change password |

## Business and security

| Method | Path | Purpose |
|---|---|---|
| GET/PATCH | `/business` | Read or update business settings and global AI mode |
| POST | `/business/emergency-stop` | Pause AI operations |
| POST | `/business/resume` | Resume AI operations |
| GET | `/agents` | List agent configurations |
| PATCH | `/agents/{key}` | Update agent mode, enabled state, and permissions |
| POST | `/agents/{key}/execute` | Execute a grounded agent draft |
| GET | `/memory?query=` | Search approved knowledge and customer notes |
| GET | `/audit-logs` | Owner/admin audit events |

Global modes: `autonomous`, `approval`, `draft`, `disabled`.

## CRM and business records

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/customers` | List or create customers |
| GET/PATCH/DELETE | `/customers/{id}` | Read, update, or delete a customer |
| POST | `/customers/{id}/identities` | Add a channel identifier |
| POST | `/customers/{id}/consents` | Record consent or revocation |
| GET/POST | `/products` | List or create exact products and prices |
| PATCH/DELETE | `/products/{id}` | Update or deactivate a product |
| GET/POST | `/quotes` | List or create quotations from product records |
| GET/POST | `/follow-ups` | List or schedule consented follow-ups |
| GET/POST | `/notifications` | List or create notifications |
| POST | `/notifications/{id}/read` | Mark one notification read |
| POST | `/notifications/read-all` | Mark all notifications read |
| GET | `/analytics/overview` | Operational metrics and chart data |

## Inbox and webhooks

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/conversations` | List or create conversations |
| GET | `/conversations?channel=whatsapp` | Filter by channel |
| GET | `/conversations/{id}/messages` | List conversation messages |
| POST | `/conversations/{id}/messages` | Create an outbound draft |
| POST | `/conversations/{id}/messages/{messageId}/approve` | Approve and deliver a draft |
| POST | `/conversations/{id}/ai-reply` | Generate an AI draft from conversation context |
| POST | `/conversations/{id}/transfer` | Transfer to a human |
| GET/POST | `/webhooks/whatsapp/{businessId}` | WhatsApp verification and signed message ingestion |
| GET/POST | `/webhooks/meta/{businessId}/{channel}` | Facebook or Instagram verification and ingestion |
| POST | `/webhooks/telegram/{businessId}` | Telegram message ingestion |
| POST | `/webhooks/website/{businessId}` | Rate-limited native website chat ingestion |
| WS | `/api/ws/{businessId}` | Authenticated WebSocket synchronization |

WhatsApp and Meta require `X-Hub-Signature-256`. Telegram uses `X-Telegram-Bot-Api-Secret-Token` when a webhook secret is configured.

## Knowledge base

| Method | Path | Purpose |
|---|---|---|
| POST | `/knowledge/documents` | Multipart file upload and text extraction |
| GET | `/knowledge/documents` | List document metadata |
| GET | `/knowledge/documents/search?query=` | Retrieve approved context |
| GET/PATCH/DELETE | `/knowledge/documents/{id}` | Read, edit, or delete a document |

Supported inputs: PDF, TXT, MD, CSV, JSON, PNG, JPG, JPEG, and WebP. Image OCR requires Tesseract.

## Integrations

| Method | Path | Purpose |
|---|---|---|
| GET | `/integrations` | Marketplace catalog and non-secret connection state |
| PUT | `/integrations/{key}` | Save configuration and encrypted credentials |
| POST | `/integrations/{key}/test` | Verify through the provider API where supported |
| POST | `/integrations/{key}/sync` | Synchronize a connected email account |
| DELETE | `/integrations/{key}` | Disconnect and clear stored credentials |

Credential responses never include `credentials_encrypted` or plaintext provider tokens.

## Automations

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/automations` | List or create workflows |
| PATCH/DELETE | `/automations/{id}` | Update or delete a workflow |
| POST | `/automations/{id}/run` | Queue a manual run with a JSON payload |
| POST | `/automations/trigger` | Trigger all matching enabled workflows |
| GET | `/automations/runs` | Execution status, attempts, results, and errors |

Triggers: `message.received`, `email.received`, `quotation.requested`, `purchase.completed`, `follow_up.due`, `human_transfer.requested`, `manual`.

Actions: `ai.reply`, `ai.classify`, `crm.update`, `notification.send`, `follow_up.schedule`, `transfer.human`, `quotation.create`.

## Voice

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/calls` | List or schedule calls after consent and opt-out checks |
| POST | `/calls/{id}/start` | Place an outbound call through a configured provider |
| PATCH | `/calls/{id}` | Record status, duration, and outcome |
| GET/POST | `/do-not-call` | List or add opted-out numbers |
| DELETE | `/do-not-call/{id}` | Remove an opt-out entry |
| POST | `/livekit/token` | Issue a short-lived LiveKit room token |
| POST | `/webhooks/voice/{businessId}/{callId}` | Signed telephony status and recording events |

A call is never simulated. If no telephony provider is configured, the start endpoint returns an error.

## Health

`GET /api/health` checks the application and database with `SELECT 1`.
