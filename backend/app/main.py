import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import analytics, auth, cases, chat, dashboard, health, leaderboard
from app.core.config import get_settings
from app.core.security import decode_access_token
from app.db.dgraph import dgraph_store
from app.db.postgres import Base, engine
from app.db.qdrant import qdrant_store
import app.models  # noqa: F401 - ensure models are registered for table creation

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info("Starting %s (%s)", settings.app_name, settings.app_env)

    # Dev convenience: optionally create tables. Prefer Alembic migrations for schema evolution.
    if settings.auto_create_tables:
        try:
            Base.metadata.create_all(bind=engine)
            logger.info("Postgres tables ensured (auto_create_tables=True)")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Postgres unavailable at startup (%s). DB-backed routes will fail until DB is up.", exc)
    else:
        logger.info("Skipping auto table creation (auto_create_tables=False). Use Alembic migrations.")

    # Init external stores (best-effort; app still boots for local dev).
    qdrant_store.connect()
    dgraph_store.connect()

    yield

    dgraph_store.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        # Identify the caller from the bearer token when present so auth failures and
        # per-user behaviour can be traced. The token itself is never logged.
        user_id = "-"
        auth_header = request.headers.get("Authorization") or ""
        if auth_header.lower().startswith("bearer "):
            claims = decode_access_token(auth_header[7:].strip())
            if claims:
                user_id = str(claims.get("sub", "-"))
        logger.info(
            "request method=%s path=%s status=%s duration_ms=%s request_id=%s user_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
            user_id,
        )
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.cors_origin_regex or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Public health
    app.include_router(health.router)

    # Versioned API
    app.include_router(auth.router, prefix=settings.api_v1_prefix)
    app.include_router(cases.router, prefix=settings.api_v1_prefix)
    app.include_router(chat.router, prefix=settings.api_v1_prefix)
    app.include_router(leaderboard.router, prefix=settings.api_v1_prefix)
    app.include_router(dashboard.router, prefix=settings.api_v1_prefix)
    app.include_router(analytics.router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
