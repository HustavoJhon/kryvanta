import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from kryvanta.config import Settings, get_settings
from kryvanta.ingest.corpus import Corpus, load_corpus
from kryvanta.ingest.schema import DEFAULT_SQLITE_NAME
from tests.factory import CordSpec, SyntheticDB

REPO = Path(__file__).resolve().parents[1]


def _real_db() -> Path | None:
    """The real dataset, if configured for this checkout (env or repo .env)."""
    data_dir = Settings(_env_file=REPO / ".env").data_dir  # type: ignore[call-arg]
    if data_dir is None:
        return None
    path = data_dir / DEFAULT_SQLITE_NAME
    return path if path.is_file() else None


REAL_DB = _real_db()


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    skip = pytest.mark.skip(reason="real dataset not configured (KRYVANTA_DATA_DIR)")
    for item in items:
        if "realdata" in item.keywords and REAL_DB is None:
            item.add_marker(skip)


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


def sample_builder() -> SyntheticDB:
    """Three units; QU0003 joins two KH records. Invented values."""
    db = SyntheticDB()
    db.add(
        "QU0001",
        "KH0001",
        [
            CordSpec(1, "W", 12, group=1),
            CordSpec(2, "W", 30, group=1),
            CordSpec(3, "AB", 42, group=1),
            CordSpec(4, "W", 7, group=2),
            CordSpec(5, "AB:W", None, group=2),
            CordSpec(6, None, 105, group=2),
        ],
    )
    db.add(
        "QU0002",
        "KH0002",
        [
            CordSpec(1, "KB", 3, group=1),
            CordSpec(2, "KB | W", 3, group=1),
            CordSpec(2, "W", 8, group=1),  # repeated ordinal
            CordSpec(4, "W", 11, group=1),  # gap at 3
        ],
    )
    db.add(
        "QU0003",
        ["KH0003", "KH0004"],
        [[CordSpec(1, "W", 1), CordSpec(2, "W", 2)], [CordSpec(1, "AB", 5)]],
    )
    return db


@pytest.fixture(scope="session")
def sample_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return sample_builder().write(tmp_path_factory.mktemp("synthetic") / DEFAULT_SQLITE_NAME)


@pytest.fixture(scope="session")
def sample_corpus(sample_db: Path) -> Corpus:
    return load_corpus(sample_db)


@pytest.fixture(scope="session")
def real_corpus() -> Corpus:
    assert REAL_DB is not None
    return load_corpus(REAL_DB)
