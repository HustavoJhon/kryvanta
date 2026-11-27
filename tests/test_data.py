import sqlite3
from pathlib import Path

import pytest

from kryvanta.config import Settings
from kryvanta.data import DataLocator, connect_readonly, file_sha256
from kryvanta.errors import DataUnavailableError, NotFoundError


@pytest.fixture
def sample_db(tmp_path: Path) -> Path:
    db = tmp_path / "sample.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
        conn.execute("INSERT INTO t (v) VALUES ('a'), ('b')")
    conn.close()
    return db


def test_locator_requires_config() -> None:
    with pytest.raises(DataUnavailableError):
        DataLocator.from_settings(Settings(data_dir=None))


def test_locator_missing_dir(tmp_path: Path) -> None:
    with pytest.raises(DataUnavailableError):
        DataLocator.from_settings(Settings(data_dir=tmp_path / "nope"))


def test_locator_path_and_find(sample_db: Path) -> None:
    loc = DataLocator.from_settings(Settings(data_dir=sample_db.parent))
    assert loc.path("sample.sqlite") == sample_db.resolve()
    assert loc.find("*.sqlite") == [sample_db.resolve()]
    with pytest.raises(NotFoundError):
        loc.path("missing.csv")


def test_locator_blocks_traversal(sample_db: Path) -> None:
    loc = DataLocator.from_settings(Settings(data_dir=sample_db.parent))
    with pytest.raises(NotFoundError):
        loc.path("../../etc/passwd")


def test_readonly_reads(sample_db: Path) -> None:
    with connect_readonly(sample_db) as conn:
        assert conn.execute("SELECT count(*) FROM t").fetchone()[0] == 2


def test_readonly_rejects_writes_and_keeps_file(sample_db: Path) -> None:
    before = file_sha256(sample_db)
    files_before = set(sample_db.parent.iterdir())
    with connect_readonly(sample_db) as conn, pytest.raises(sqlite3.OperationalError):
        conn.execute("INSERT INTO t (v) VALUES ('c')")
    assert file_sha256(sample_db) == before
    assert set(sample_db.parent.iterdir()) == files_before


def test_readonly_missing_file(tmp_path: Path) -> None:
    with pytest.raises(NotFoundError), connect_readonly(tmp_path / "x.sqlite"):
        pass
