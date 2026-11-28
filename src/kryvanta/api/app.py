"""FastAPI application factory."""

from __future__ import annotations

import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from kryvanta import __version__
from kryvanta.api.errors import register_error_handlers
from kryvanta.api.middleware import request_context
from kryvanta.api.routes import assistant, corpus, health, khipus, research
from kryvanta.config import Settings, get_settings
from kryvanta.log import configure_logging

API_PREFIX = "/api"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if settings.warmup and settings.env != "test":
            _warmup(app)
        yield

    app = FastAPI(
        lifespan=lifespan,
        title="Kryvanta API",
        version=__version__,
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
    )
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["x-request-id"],
    )
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.middleware("http")(request_context)
    register_error_handlers(app)
    for module in (health, corpus, khipus, research, assistant):
        app.include_router(module.router, prefix=API_PREFIX)
    return app


def _warmup(app: FastAPI) -> None:
    """Load the corpus and start the default ranking in the background."""
    import threading

    from kryvanta.errors import KryvantaError
    from kryvanta.services.workspace import Workspace

    def work() -> None:
        log = logging.getLogger("kryvanta.warmup")
        try:
            ws = Workspace.from_settings(app.state.settings)
            app.state.workspace = ws
            _ = ws.features  # corpus, records and features
            with contextlib.suppress(KryvantaError):  # ComputingError: runs in its own thread
                ws.ranking_or_start()
            log.info("warmup done")
        except KryvantaError as exc:
            log.info("warmup skipped: %s", exc.message)

    threading.Thread(target=work, daemon=True, name="warmup").start()
