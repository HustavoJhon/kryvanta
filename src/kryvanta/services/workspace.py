"""Workspace: lazily loaded corpus, records and derived artifacts with provenance.

Derived artifacts are cached as JSON under ``results_dir/cache`` keyed by a hash
of (dataset sha256, code version, artifact name, parameters). Changing any of
them produces a new key; stale files are never reused.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache, cached_property
from pathlib import Path
from typing import Any

from kryvanta import __version__
from kryvanta.config import Settings, get_settings
from kryvanta.core.compare import FeatureMatrix, feature_matrix
from kryvanta.core.model import KhipuRecord, build_records
from kryvanta.core.ranking import RankingResult, rank_records
from kryvanta.core.reference import MODELS_DIR, load_model
from kryvanta.data.locator import DataLocator
from kryvanta.errors import NotFoundError
from kryvanta.ingest.corpus import Corpus, load_corpus
from kryvanta.ingest.schema import DEFAULT_SQLITE_NAME


def git_commit() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            cwd=Path(__file__).resolve().parent,
        )
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
            check=True,
            cwd=Path(__file__).resolve().parent,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.strip() + ("-dirty" if dirty.stdout.strip() else "")


@cache
def core_fingerprint() -> str:
    """Hash of the scientific engine source and reference models.

    Any change to an algorithm or model file changes cache keys, so cached
    artifacts can never silently come from older code.
    """
    root = Path(__file__).resolve().parents[1]
    h = hashlib.sha256()
    files = sorted((root / "core").rglob("*.py")) + sorted(MODELS_DIR.glob("*.json"))
    for f in files:
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:16]


def params_hash(payload: dict[str, Any]) -> str:
    blob = json.dumps(payload, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:16]


@dataclass
class Workspace:
    sqlite_path: Path
    results_dir: Path
    _memo: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> Workspace:
        settings = settings or get_settings()
        loc = DataLocator.from_settings(settings)
        return cls(loc.path(DEFAULT_SQLITE_NAME), settings.results_dir.resolve())

    @cached_property
    def corpus(self) -> Corpus:
        return load_corpus(self.sqlite_path)

    @cached_property
    def records(self) -> dict[str, KhipuRecord]:
        return build_records(self.corpus)

    @cached_property
    def features(self) -> FeatureMatrix:
        return feature_matrix(list(self.records.values()))

    def record(self, kh: str) -> KhipuRecord:
        try:
            return self.records[kh]
        except KeyError:
            raise NotFoundError("Unknown KH record", details={"kh": kh}) from None

    def provenance(self) -> dict[str, Any]:
        return {
            "dataset_sha256": self.corpus.sha256,
            "dataset_version": self.corpus.metadata.get("version"),
            "okr_version": self.corpus.metadata.get("version_okr"),
            "code_version": __version__,
            "engine_fingerprint": core_fingerprint(),
            "git_commit": git_commit(),
        }

    def cached(self, name: str, params: dict[str, Any], compute: Callable[[], Any]) -> Any:
        """Return a JSON artifact from disk cache or compute and store it."""
        key = params_hash(
            {
                "name": name,
                "params": params,
                "data": self.corpus.sha256,
                "code": __version__,
                "engine": core_fingerprint(),
            }
        )
        if key in self._memo:
            return self._memo[key]
        path = self.results_dir / "cache" / f"{name}-{key}.json"
        if path.is_file():
            value = json.loads(path.read_text())
        else:
            value = compute()
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(value, default=str))
            tmp.replace(path)
        self._memo[key] = value
        return value

    def ranking(
        self, model_id: str = "huanuco", n_resamples: int = 199, seed: int = 0
    ) -> RankingResult:
        model = load_model(model_id)
        params = {
            "model": model.model_dump(),
            "n_resamples": n_resamples,
            "seed": seed,
        }

        def compute() -> dict[str, Any]:
            return rank_records(self.records.values(), model, n_resamples, seed).model_dump()

        return RankingResult.model_validate(self.cached(f"ranking-{model_id}", params, compute))
