"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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

    app = FastAPI(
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
    app.middleware("http")(request_context)
    register_error_handlers(app)
    for module in (health, corpus, khipus, research, assistant):
        app.include_router(module.router, prefix=API_PREFIX)
    return app
