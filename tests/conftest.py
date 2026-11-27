import os
import tempfile
from collections.abc import Iterator

import pytest

from kryvanta.config import get_settings


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Each test starts with a clean environment and settings cache."""
    for key in list(os.environ):
        if key.startswith("KRYVANTA_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("KRYVANTA_ENV", "test")
    monkeypatch.chdir(tempfile.gettempdir())  # ignore any local .env
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
