from __future__ import annotations

from fastapi import APIRouter

from kryvanta import __version__
from kryvanta.api.deps import SettingsDep
from kryvanta.api.schemas import HealthResponse

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health(settings: SettingsDep) -> HealthResponse:
    data_dir = settings.data_dir
    return HealthResponse(
        status="ok",
        version=__version__,
        env=settings.env,
        data_dir_configured=data_dir is not None,
        data_dir_available=bool(data_dir and data_dir.expanduser().is_dir()),
    )
