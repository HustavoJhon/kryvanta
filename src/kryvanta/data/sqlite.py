"""Read-only SQLite access. Original files are opened immutable and never written."""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

from kryvanta.errors import NotFoundError


def _readonly_uri(path: Path) -> str:
    # mode=ro forbids writes; immutable=1 also skips locking and journal files,
    # so nothing is created next to the original file.
    return f"file:{quote(str(path.resolve()))}?mode=ro&immutable=1"


@contextmanager
def connect_readonly(path: Path) -> Iterator[sqlite3.Connection]:
    if not path.is_file():
        raise NotFoundError("SQLite file not found", details={"path": str(path)})
    conn = sqlite3.connect(_readonly_uri(path), uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    try:
        yield conn
    finally:
        conn.close()


def file_sha256(path: Path, chunk_size: int = 1 << 20) -> str:
    """Checksum used to verify that original files stay unchanged."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()
