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
from bookdrill.api import books, generation, harden, learning
from bookdrill.api.state import AppState
from bookdrill.config import AppConfig, load_config
from bookdrill.core.jobs import JobRunner
from bookdrill.core.pipeline import Pipeline
from bookdrill.db.session import db_url, make_engine, migrate
from bookdrill.llm.base import LLMProvider
from bookdrill.llm.router import LLMRouter

log = logging.getLogger("bookdrill")

health = APIRouter()


@health.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


def create_app(
    config: AppConfig | None = None,
    data_dir: Path | None = None,
    *,
    providers: dict[str, LLMProvider] | None = None,
    run_jobs: bool = True,
) -> FastAPI:
    if config is None or data_dir is None:
        config, data_dir = load_config()
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "books").mkdir(exist_ok=True)
    url = db_url(data_dir)
    migrate(url)
    engine = make_engine(url)
    router = LLMRouter(config, providers)
    pipeline = Pipeline(engine, router, config)
    runner = JobRunner(engine, pipeline, config)
    state = AppState(config, data_dir, engine, router, pipeline, runner)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if run_jobs:
            runner.start()
        yield
        await runner.stop()
        await router.aclose()
        engine.dispose()

    app = FastAPI(title="BookDrill", version=__version__, lifespan=lifespan)
    app.state.bookdrill = state

    token = config.auth_token()

    @app.middleware("http")
    async def require_token(request: Request, call_next):
        if token and request.url.path.startswith("/api/") and request.url.path != "/api/healthz":
            sent = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
            if not hmac.compare_digest(sent, token):
                return JSONResponse({"detail": "Missing or wrong token."}, status_code=401)
        return await call_next(request)

    app.include_router(health, prefix="/api")
    app.include_router(books.router, prefix="/api")
    app.include_router(generation.router, prefix="/api")
    app.include_router(learning.router, prefix="/api")
    app.include_router(harden.router, prefix="/api")
    return app


def app_from_env() -> FastAPI:
    """Entry point for `uvicorn --factory bookdrill.api.app:app_from_env`."""
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper())
    return create_app()
