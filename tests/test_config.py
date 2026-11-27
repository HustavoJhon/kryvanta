from pathlib import Path

import pytest

from kryvanta.config import Settings, get_settings


def test_defaults() -> None:
    s = get_settings()
    assert s.env == "test"
    assert s.api_port == 8000
    assert s.data_dir is None


def test_env_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("KRYVANTA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("KRYVANTA_LOG_LEVEL", "DEBUG")
    s = Settings()
    assert s.data_dir == tmp_path
    assert s.log_level == "DEBUG"


def test_empty_data_dir_is_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KRYVANTA_DATA_DIR", "")
    assert Settings().data_dir is None


def test_invalid_port(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KRYVANTA_API_PORT", "0")
    with pytest.raises(ValueError):
        Settings()
