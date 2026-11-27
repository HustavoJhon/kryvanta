"""Locate files inside ``KRYVANTA_DATA_DIR`` without ever escaping it."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from kryvanta.config import Settings, get_settings
from kryvanta.errors import DataUnavailableError, NotFoundError


@dataclass(frozen=True)
class DataLocator:
    root: Path

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> DataLocator:
        settings = settings or get_settings()
        if settings.data_dir is None:
            raise DataUnavailableError("KRYVANTA_DATA_DIR is not configured")
        root = settings.data_dir.expanduser().resolve()
        if not root.is_dir():
            raise DataUnavailableError(
                "KRYVANTA_DATA_DIR does not exist", details={"path": str(root)}
            )
        return cls(root)

    def path(self, relative: str | Path) -> Path:
        """Resolve a path inside the data dir; reject traversal outside it."""
        candidate = (self.root / relative).resolve()
        if not candidate.is_relative_to(self.root):
            raise NotFoundError("Path outside data directory", details={"path": str(relative)})
        if not candidate.is_file():
            raise NotFoundError("Data file not found", details={"path": str(relative)})
        return candidate

    def find(self, pattern: str) -> list[Path]:
        """Return files matching a glob pattern (recursive with ``**``), sorted."""
        return sorted(p for p in self.root.glob(pattern) if p.is_file())
