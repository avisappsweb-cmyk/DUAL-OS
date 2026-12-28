# AI Business Operating System

A production-oriented, modular AI business platform with a FastAPI backend, PostgreSQL schema, React/TypeScript Liquid Glass interface, native CRM, unified inbox, workflow engine, knowledge retrieval, voice controls, and a Capacitor Android wrapper.

## What is working

- Secure registration, login, business workspaces, roles, HttpOnly web sessions, CSRF checks, and native in-memory bearer sessions.
- Tenant-isolated customers, verified channel identities, consent records, products, quotations, follow-ups, notifications, analytics, and audit logs.
- Unified inbox with website chat, drafts, owner approval, provider delivery, AI-drafted replies, email sync, and human transfer.
- Nine configurable AI agents with LangGraph orchestration, keyword retrieval over approved documents, exact product records, and optional Anthropic or Gemini providers.
- Persistent automations with triggers, actions, retries, execution history, emergency-stop enforcement, and Celery/Redis support.
- Encrypted integration credentials and real adapter structures for WhatsApp Cloud API, Meta, Telegram, Gmail, Outlook, IMAP/SMTP, Twilio, LiveKit, Chatwoot, Evolution API, n8n, and Twenty CRM.
- Twenty responsive pages with dark/light Liquid Glass styling and functional controls.
- Capacitor Android project with launcher icons, splash resources, microphone permission, notification permission, and push-notification plugin configuration.
- Docker Compose services for PostgreSQL, Redis, API, Celery worker, and Nginx web frontend.

External services are not represented as connected until the owner supplies credentials and completes any required platform approval. See [Implementation status](docs/IMPLEMENTATION_STATUS.md).

## Architecture

```text
React web / Capacitor Android
              |
        HTTPS / WebSocket
              |
       FastAPI application
   |          |           |          |
 Auth     Tenancy      AI agents   Adapters
   |          |           |          |
 PostgreSQL  Redis     LangGraph   Provider APIs
              |
        Celery worker
```

The Android APK is only the mobile client. The AI brain, database, automations, integrations, email, and telephony services run independently on the backend.

## Project structure

```text
apps/api/                 FastAPI application, services, migrations, tests
apps/web/                 React/TypeScript application and tests
android/                  Capacitor Android project
docs/                     Architecture, API, deployment, and integration guides
resources/                Source icon and splash artwork
scripts/                  ZIP build and validation
docker-compose.yml       Independent backend, worker, database, cache, and web services
capacitor.config.ts       Android application configuration
.env.example              Non-secret environment template
MANUS_BUILD_INSTRUCTIONS.md
```

## Local development

### Backend

```bash
cd apps/api
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[test]'
export APP_SECRET_KEY='replace-with-a-long-random-value'
export DATABASE_URL='sqlite:///./aibios.db'
export CELERY_TASK_ALWAYS_EAGER='true'
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

SQLite is supported for local development and tests. Production deployments should use PostgreSQL through `DATABASE_URL`.

### Frontend

```bash
npm ci
npm run dev
```

The Vite development server proxies `/api` to `127.0.0.1:8000`.

### Tests

```bash
cd apps/api
.venv/bin/pytest

cd ../..
npm test
npm run build
```

The migration can be verified independently:

```bash
cd apps/api
DATABASE_URL='sqlite:////tmp/aibios-migration.db' alembic upgrade head
```

## Docker deployment

1. Copy `.env.example` to `.env` and replace every placeholder, especially `APP_SECRET_KEY` and `ENCRYPTION_KEY`.
2. Set a strong PostgreSQL password and update the Compose database credentials consistently.
3. Run `docker compose up --build`.
4. The API listens on port `8000`; the web frontend listens on port `8080` and proxies `/api` to the API service.
5. The API container runs `alembic upgrade head` before Uvicorn starts.

Docker configuration is supplied and YAML-validated, but container images were not built in the authoring sandbox because no Docker daemon was available.

## Android

See [MANUS_BUILD_INSTRUCTIONS.md](MANUS_BUILD_INSTRUCTIONS.md). The APK must be built by Manus or another Android build environment. Set an HTTPS `VITE_API_BASE_URL` before building the web assets so the native client can reach the separately deployed backend.

## Security and owner control

- Integration credentials are encrypted with AES through Fernet and are never returned by integration APIs.
- Web authentication uses HttpOnly cookies and a CSRF header check. Native authentication uses a bearer token held only in memory.
- Every business-scoped query includes a business identifier and validates membership.
- Public webhooks require provider signatures or secrets. Authentication and webhooks are rate limited.
- Global and per-agent modes support autonomous low-risk, approval, draft-only, and disabled operation.
- Emergency stop prevents AI execution and skips queued automation work.
- Outgoing calls require verified consent and a do-not-call check. Recording is disabled unless explicitly enabled and legally permitted.
- The AI does not have verified prices or policies in its context; it returns a request for owner confirmation instead of inventing them.

## Integration and delivery documentation

- [API reference](docs/API.md)
- [Integration setup](docs/INTEGRATIONS.md)
- [Deployment guide](docs/DEPLOYMENT.md)
- [Reference repository and license review](docs/REFERENCE_REPOSITORIES.md)
- [Implementation status and limitations](docs/IMPLEMENTATION_STATUS.md)
