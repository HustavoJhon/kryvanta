"""Run the API server: ``python -m kryvanta``."""

from __future__ import annotations

import uvicorn

from kryvanta.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "kryvanta.api.app:create_app",
        factory=True,
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.env == "development",
        reload_dirs=["src"] if settings.env == "development" else None,
    )


if __name__ == "__main__":
    main()
