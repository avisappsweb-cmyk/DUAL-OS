# Implementation status

This page intentionally distinguishes implemented code from external configuration and approval requirements.

| Area | Status | Notes |
|---|---|---|
| Architecture and reference inspection | Complete | Required repositories and licenses reviewed |
| Database and backend foundation | Complete | 21 application tables, Alembic migration, tenant-scoped models |
| Liquid Glass frontend | Complete | Twenty responsive routes, dark/light themes, mobile navigation |
| Authentication and business configuration | Complete | Roles, sessions, CSRF, native bearer sessions, business settings |
| CRM and unified inbox | Complete | Customers, identities, consent, conversations, drafts, approvals, transfer |
| Messaging integrations | Adapter structures complete | WhatsApp, Meta, Telegram, and website webhooks implemented; external accounts must be connected and approved |
| Email management | Adapter structures complete | IMAP/SMTP, Gmail, and Graph sync/send implemented; OAuth and mailbox credentials required |
| AI orchestration and memory | Core complete | LangGraph, retrieval, nine agents, optional providers; provider keys required for model-generated replies |
| Voice calling | Partial | Consent, scheduling, do-not-call, Twilio adapter, LiveKit tokens implemented; full AI media pipeline and incoming-call TwiML require deployment configuration |
| Automation engine | Core complete | Persistent triggers/actions, retries, logs, Celery support |
| Analytics and notifications | Complete | Live operational metrics and in-app notifications; push requires Firebase/provider setup |
| Security, testing, and deployment | Core complete | Backend/frontend tests pass; Docker and APK builds were not run in the authoring sandbox |

## Explicit limitations

1. No external business account is connected by default. The integration marketplace shows disconnected, pending verification, failed, approval-required, or unavailable states.
2. X, TikTok, and LinkedIn general DM automation is marked unavailable because the intended functionality is not permitted by general official APIs.
3. Pipecat is not embedded. LiveKit token issuance is implemented, but a complete real-time voice agent requires a telephony media stream and a Pipecat or LiveKit Agents worker.
4. Image OCR requires Tesseract. The API Docker image installs it; local image uploads can fail with a visible extraction error instead of silently skipping OCR.
5. Docker images and the Android APK were not built in the authoring sandbox. Compose YAML, frontend production build, Android resource generation, and Capacitor sync were validated.
6. Push notifications require the owner’s Firebase configuration and a backend push provider. In-app notifications work without them.
7. Keyword retrieval is used instead of a hosted vector database. It is database-backed and inspectable, but not a semantic vector search implementation.
