import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.api.routes import auth, chat, articles, escalations, tools, access_requests, documents, analytics, audit, teams, resource_approvers, voice, teams_calls
from app.services.sla_monitor import run_sla_monitor

logger = logging.getLogger(__name__)
limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(run_sla_monitor())
    logger.info("SLA monitor started.")
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="IT Help Desk Agent",
    description="AI-powered IT Help Desk FAQ Support Agent — AG-IT-0426-001",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in [
    auth.router, chat.router, articles.router, escalations.router,
    tools.router, access_requests.router, documents.router,
    analytics.router, audit.router, teams.router, resource_approvers.router, voice.router,
    teams_calls.router,
]:
    app.include_router(router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok", "agent": "AG-IT-0426-001"}
