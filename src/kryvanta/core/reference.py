"""Declarative reference models (e.g. the Huánuco ethnohistoric model).

A model is a JSON file listing *expectations*: measurable structural traits a
record would show if it were the kind of record the model describes. Each
expectation has a scoring function in [0, 1] (see ``score_expectation``), a
weight, a rationale, a source, and a verification status.

Scoring functions
-----------------
* ``max_decimal_place``: ``max(0, 1 - |m - target| / (tolerance + 1))`` with
  ``m`` the decimal place of the largest complete value.
* ``log_total_near``: ``exp(-((|log10(T) - log10(target)|) / tol)^2)`` with
  ``T`` the sum of complete values.
* ``group_count_near``: ``exp(-((n - target) / scale)^2)`` with ``n`` the
  number of validated groups.
* ``share_multiple_of_10``: share of complete values >= 10 that are multiples of 10.
* ``sum_cords_vs_null``: Monte Carlo test of the adjacent-sum-cord count
  against the within-record value permutation null;
  score = ``clip(log10(p) / log10(1 / (B + 1)), 0, 1)`` with B the stage-1
  resamples: 0 when p = 1, 1 at p <= 1/(B+1). Tests with p <= ``refine_below``
  are re-run with ``refine_resamples`` fresh draws (two-stage Monte Carlo) so
  q-values across records have enough resolution. The z effect size is
  reported but NOT used, because with sparse discrete nulls (e.g. mean
  0.07) a single hit yields z > 3 while p stays non-significant.

An expectation that cannot be computed (e.g. no values) yields ``None``; it is
excluded and the record's ``coverage`` (share of weight computable) drops.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from kryvanta.core.model import KhipuRecord
from kryvanta.core.values import SumMode, sum_relations, value_profile

MODELS_DIR = Path(__file__).resolve().parents[3] / "models"

Kind = Literal[
    "max_decimal_place",
    "log_total_near",
    "group_count_near",
    "share_multiple_of_10",
    "sum_cords_vs_null",
]
Verification = Literal["verified_concept", "verified_source", "unverified"]


class Source(BaseModel):
    id: str
    citation: str
    note: str = ""


class Expectation(BaseModel):
    id: str
    label: str
    kind: Kind
    params: dict[str, float | int | str] = Field(default_factory=dict)
    weight: float = Field(gt=0)
    rationale: str
    source: str
    verification: Verification


class Eligibility(BaseModel):
    min_cords: int = 1
    min_value_completeness: float = 0.0


class ReferenceModel(BaseModel):
    id: str
    name: str
    version: str
    status: Literal["provisional", "validated"]
    summary: str
    verification_note: str = ""
    sources: list[Source]
    eligibility: Eligibility
    expectations: list[Expectation]

    def source(self, sid: str) -> Source | None:
        return next((s for s in self.sources if s.id == sid), None)


def load_model(model_id: str, models_dir: Path = MODELS_DIR) -> ReferenceModel:
    path = models_dir / f"{model_id}.json"
    model = ReferenceModel.model_validate(json.loads(path.read_text(encoding="utf-8")))
    known = {s.id for s in model.sources}
    for e in model.expectations:
        if e.source not in known:
            raise ValueError(f"Expectation {e.id} cites unknown source {e.source}")
    return model


def available_models(models_dir: Path = MODELS_DIR) -> list[str]:
    return sorted(p.stem for p in models_dir.glob("*.json"))


class ExpectationScore(BaseModel):
    id: str
    score: float | None
    observed: dict[str, float | int | str | None]
    p_value: float | None = None


def _num(params: dict[str, float | int | str], key: str) -> float:
    return float(params[key])


def score_expectation(
    e: Expectation, record: KhipuRecord, n_resamples: int, seed: int
) -> ExpectationScore:
    vp = value_profile(record)
    p = e.params
    if e.kind == "max_decimal_place":
        if vp.max_decimal_place is None:
            return ExpectationScore(id=e.id, score=None, observed={"max_decimal_place": None})
        m = vp.max_decimal_place
        s = max(0.0, 1 - abs(m - _num(p, "target")) / (_num(p, "tolerance") + 1))
        return ExpectationScore(id=e.id, score=s, observed={"max_decimal_place": m})
    if e.kind == "log_total_near":
        if not vp.total:
            return ExpectationScore(id=e.id, score=None, observed={"total": None})
        dist = abs(math.log10(vp.total) - math.log10(_num(p, "target")))
        s = math.exp(-((dist / _num(p, "tolerance_log10")) ** 2))
        return ExpectationScore(id=e.id, score=s, observed={"total": vp.total})
    if e.kind == "group_count_near":
        n = len(record.groups)
        s = math.exp(-(((n - _num(p, "target")) / _num(p, "scale")) ** 2))
        return ExpectationScore(id=e.id, score=s, observed={"n_groups": n})
    if e.kind == "share_multiple_of_10":
        share = vp.share_multiple_of_10
        return ExpectationScore(id=e.id, score=share, observed={"share_multiple_of_10": share})
    if e.kind == "sum_cords_vs_null":
        res = sum_relations(
            record,
            max_window=int(p.get("max_window", 12)),
            min_target=float(p.get("min_target", 10)),
            mode=str(p.get("mode", "adjacent")),  # type: ignore[arg-type]
            n_resamples=n_resamples,
            seed=seed,
            refine_below=float(p.get("refine_below", 0.02)),
            refine_resamples=int(p.get("refine_resamples", 4999)),
        )
        observed: dict[str, float | int | str | None] = {
            "n_sum_cords": res.n_sum_cords,
            "n_targets": res.n_targets,
        }
        if res.test is None:
            return ExpectationScore(id=e.id, score=None, observed=observed)
        t = res.test
        observed |= {"null_mean": t.null_mean, "z": t.z}
        p_min = 1 / (n_resamples + 1)
        s = float(np.clip(math.log10(t.p_value) / math.log10(p_min), 0, 1)) + 0.0  # no -0.0
        return ExpectationScore(id=e.id, score=s, observed=observed, p_value=t.p_value)
    raise ValueError(f"Unknown expectation kind {e.kind}")  # pragma: no cover


__all__ = [
    "ExpectationScore",
    "ReferenceModel",
    "SumMode",
    "available_models",
    "load_model",
    "score_expectation",
]
