from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi import _rate_limit_exceeded_handler
from sqlalchemy import text

from .config import get_settings
from .database import get_db, init_db
from .rate_limit import limiter
from .routers import agents, automations, communications, core, integrations, knowledge, voice
from .routers import auth
from .ws import router as websocket_router

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.app_env != "production":
        init_db()
    yield


app = FastAPI(title="AI Business Operating System", version="0.1.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

for router in (auth.router, core.router, communications.router, agents.router, knowledge.router, integrations.router, automations.router, voice.router, websocket_router):
    app.include_router(router)


@app.get("/api/health")
def health(db=Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected", "version": app.version}
