"""FastAPI app factory. Every route lives under /api."""

from __future__ import annotations

import hmac
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse

from bookdrill import __version__
from bookdrill.api import books
from bookdrill.api.state import AppState
from bookdrill.config import AppConfig, load_config
from bookdrill.db.session import db_url, make_engine, migrate

log = logging.getLogger("bookdrill")

health = APIRouter()


@health.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


def create_app(config: AppConfig | None = None, data_dir: Path | None = None) -> FastAPI:
    if config is None or data_dir is None:
        config, data_dir = load_config()
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "books").mkdir(exist_ok=True)
    url = db_url(data_dir)
    migrate(url)
    state = AppState(config=config, data_dir=data_dir, engine=make_engine(url))

    @asynccontextmanager
    async def lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
        yield
        state.engine.dispose()

    app = FastAPI(title="BookDrill", version=__version__, lifespan=lifespan)
    app.state.bookdrill = state

    token = config.auth_token()

    @app.middleware("http")
    async def require_token(request: Request, call_next):  # type: ignore[no-untyped-def]
        if token and request.url.path.startswith("/api/") and request.url.path != "/api/healthz":
            sent = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
            if not hmac.compare_digest(sent, token):
                return JSONResponse({"detail": "Missing or wrong token."}, status_code=401)
        return await call_next(request)

    app.include_router(health, prefix="/api")
    app.include_router(books.router, prefix="/api")
    return app


def app_from_env() -> FastAPI:
    """Entry point for `uvicorn --factory bookdrill.api.app:app_from_env`."""
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper())
    return create_app()
