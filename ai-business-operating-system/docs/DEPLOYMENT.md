# Deployment guide

## Independent services

Deploy these services separately:

- FastAPI application
- Celery worker
- PostgreSQL
- Redis
- React/Nginx web frontend
- Optional Pipecat or LiveKit Agents voice worker
- Optional provider webhooks and push-notification provider

The Android APK communicates only with the HTTPS API. It does not contain database credentials or the AI orchestration runtime.

## Docker Compose

```bash
cp .env.example .env
# Edit .env with strong secrets and real deployment values
docker compose up --build
```

Services:

- PostgreSQL: internal, persistent `postgres-data` volume
- Redis: internal cache, rate-limit storage, and Celery broker
- API: port `8000`, runs migrations before startup
- Worker: Celery background execution
- Web: port `8080`, Nginx SPA serving and `/api` reverse proxy

The authoring sandbox did not have a Docker daemon, so these images still need a build verification in the deployment environment.

## Required production settings

| Variable | Requirement |
|---|---|
| `APP_ENV` | `production` |
| `APP_SECRET_KEY` | Long random value; rotates invalidate sessions |
| `ENCRYPTION_KEY` | Stable Fernet key; losing it makes stored credentials unrecoverable |
| `DATABASE_URL` | PostgreSQL with `psycopg` |
| `REDIS_URL` | Redis connection |
| `RATELIMIT_STORAGE_URI` | Redis in multi-replica deployments |
| `WEB_ORIGINS` | Exact public web origin and `https://localhost` for Capacitor |
| `VITE_API_BASE_URL` | Public HTTPS API origin for the Android web build, without `/api` |
| `STORAGE_DIR` | Persistent document storage |
| `AI_PROVIDER` | `none`, `anthropic`, or `gemini` |
| Provider keys | Optional until the corresponding integration is enabled |
| `ALLOW_CALL_RECORDING` | Keep `false` unless legally required and approved |

## Database migrations

The API container runs:

```bash
alembic upgrade head
```

For manual deployment:

```bash
cd apps/api
alembic upgrade head
```

Back up PostgreSQL and persistent document storage before migrations. Test migrations on a restored copy first.

## Backups and recovery

- Schedule encrypted PostgreSQL dumps and retain them off-host.
- Back up `STORAGE_DIR` with the same retention policy.
- Store `APP_SECRET_KEY` and `ENCRYPTION_KEY` in a secret manager with restricted access and rotation procedures.
- Test restoring a database and documents before relying on backups.

## Logging and monitoring

Uvicorn and Celery emit structured process logs. Add centralized log collection, health checks, disk monitoring, database latency alerts, failed workflow alerts, and provider error tracking. Do not log provider tokens, password hashes, session cookies, or decrypted credentials.

## Security checklist

- Terminate TLS at a trusted proxy or load balancer.
- Use exact CORS origins; do not use wildcard origins with credentials.
- Keep rate-limit storage shared across API replicas.
- Restrict audit-log access to owners/admins.
- Verify every public webhook signature.
- Keep call recording disabled by default.
- Review third-party licenses before self-hosting Chatwoot, n8n, Evolution API, or Twenty CRM.
- Scan the final web and Android bundles for accidental secrets before distribution.

## Scaling

Run multiple stateless API replicas behind a load balancer, use shared Redis for rate limits and Celery, and scale workers independently. WebSocket synchronization is available at `/api/ws/{businessId}`; use a Redis-backed pub/sub layer if you need multi-replica push fan-out.
