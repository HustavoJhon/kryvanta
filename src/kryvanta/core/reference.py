"""Declarative reference models (e.g. the Huánuco ethnohistoric model).

A model is a JSON file with:

* ``structure`` (optional): arithmetic blocks given by the source, e.g.
  ``(800 + 700) + 500 = 2000``. Each block is a list of relations
  ``operands -> result``. Blocks are evaluated independently: no symmetry
  between blocks is assumed or enforced.
* ``exclusions``: records that must never be ranked (e.g. modern
  reproductions), each with a reason and source. Codes not found in the data
  are reported, never silently ignored.
* ``expectations``: measurable traits with a scoring function in [0, 1], a
  weight, a rationale, a source and a verification status:
  ``verified_source`` (stated by the source), ``verified_concept`` (general
  literature), ``interpretation`` (this project's operationalization) or
  ``unverified``.

Scoring functions
-----------------
* ``block_values``: for each block, the share of its distinct values present
  among the record's complete values; score = mean over blocks. The p-value
  depends on ``params.null``:
  ``"decoy"`` (default in the Huánuco model) — decoy structures of the same
  shape and rounding; the record is untouched, so its internal dependencies are
  preserved (``core.specificity``);
  ``"pool"`` — records of the same number of values drawn from the complete
  values of *other* units (liberal: ignores within-record dependence), with
  two-stage refinement.
* ``block_relations``: share of relations whose operand and result values are
  all present *and* whose cords lie in one validated group or within
  ``window`` consecutive cords (an interpretation of "recorded together").
* ``share_multiple_of_10``: share of complete values >= 10 that are multiples of 10.
* ``sum_cords_vs_null``: Monte Carlo test of the adjacent-sum-cord count
  against the within-record value permutation null; score =
  ``clip(log10(p) / log10(1 / (B + 1)), 0, 1)`` with B the stage-1 resamples.
  z is reported but not used (sparse discrete nulls inflate it).
* Generic legacy kinds kept for other models: ``max_decimal_place``,
  ``log_total_near``, ``group_count_near``.

An expectation that cannot be computed (e.g. no values) yields ``None``; it is
excluded and the record's ``coverage`` drops.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from itertools import product
from pathlib import Path
from typing import Literal

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, Field

from kryvanta.core.model import KhipuRecord
from kryvanta.core.stats import monte_carlo, null_test
from kryvanta.core.values import SumMode, sum_relations, value_profile

MODELS_DIR = Path(__file__).resolve().parents[3] / "models"

Kind = Literal[
    "block_values",
    "block_relations",
    "max_decimal_place",
    "log_total_near",
    "group_count_near",
    "share_multiple_of_10",
    "sum_cords_vs_null",
]
Verification = Literal["verified_source", "verified_concept", "interpretation", "unverified"]


class Source(BaseModel):
    id: str
    citation: str
    note: str = ""


class Relation(BaseModel):
    operands: list[int] = Field(min_length=2)
    result: int

    def holds(self) -> bool:
        return sum(self.operands) == self.result


class Block(BaseModel):
    id: str
    label: str
    relations: list[Relation] = Field(min_length=1)
    source: str
    verification: Verification

    @property
    def values(self) -> list[int]:
        seen: list[int] = []
        for r in self.relations:
            for v in [*r.operands, r.result]:
                if v not in seen:
                    seen.append(v)
        return seen


class AdministrativeReference(BaseModel):
    value: int
    meaning: str
    source: str
    verification: Verification


class Structure(BaseModel):
    blocks: list[Block] = Field(default_factory=list)
    symmetry: Literal["not_enforced", "required"] = "not_enforced"
    administrative_reference: AdministrativeReference | None = None


class Exclusion(BaseModel):
    code: str
    reason: str
    source: str
    # Which identifier scheme ``code`` belongs to (docs/NOMENCLATURE.md):
    # unit = curated QU####, kh = OKR KH####, alias = investigator alias, any = all.
    scheme: Literal["unit", "kh", "alias", "any"] = "any"

    def matches(self, record: KhipuRecord) -> bool:
        code = self.code.strip().upper()
        aliases = {t.strip().upper() for t in re.split(r"[;,/]", record.alias or "") if t.strip()}
        hits = {
            "unit": code == record.qu.upper(),
            "kh": code == record.kh.upper(),
            "alias": code in aliases,
        }
        return any(hits.values()) if self.scheme == "any" else hits[self.scheme]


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
    structure: Structure = Field(default_factory=Structure)
    exclusions: list[Exclusion] = Field(default_factory=list)
    eligibility: Eligibility
    expectations: list[Expectation]

    def source(self, sid: str) -> Source | None:
        return next((s for s in self.sources if s.id == sid), None)


def load_model(model_id: str, models_dir: Path = MODELS_DIR) -> ReferenceModel:
    path = models_dir / f"{model_id}.json"
    model = ReferenceModel.model_validate(json.loads(path.read_text(encoding="utf-8")))
    known = {s.id for s in model.sources}
    cited = [e.source for e in model.expectations] + [x.source for x in model.exclusions]
    cited += [b.source for b in model.structure.blocks]
    for sid in cited:
        if sid not in known:
            raise ValueError(f"Model {model.id} cites unknown source {sid}")
    for b in model.structure.blocks:
        for r in b.relations:
            if not r.holds():
                raise ValueError(f"Block {b.id}: {r.operands} does not sum to {r.result}")
    needs_blocks = {"block_values", "block_relations"}
    if any(e.kind in needs_blocks for e in model.expectations) and not model.structure.blocks:
        raise ValueError(f"Model {model.id} uses block expectations without blocks")
    return model


def available_models(models_dir: Path = MODELS_DIR) -> list[str]:
    return sorted(p.stem for p in models_dir.glob("*.json"))


# ---- scoring context -------------------------------------------------------


@dataclass
class ScoringContext:
    """Corpus-level data some nulls need (value pool by partition)."""

    pool: npt.NDArray[np.float64]
    pool_partition: npt.NDArray[np.str_]
    _cache: dict[str, npt.NDArray[np.float64]] = field(default_factory=dict)
    decoys: dict[tuple[object, ...], list[list[list[int]]]] = field(default_factory=dict)

    @classmethod
    def from_records(cls, records: list[KhipuRecord]) -> ScoringContext:
        vals, parts = [], []
        for r in records:
            v = r.values[~np.isnan(r.values)]
            vals.append(v)
            parts.append(np.full(v.size, r.partition))
        return cls(
            np.concatenate(vals) if vals else np.empty(0),
            np.concatenate(parts) if parts else np.empty(0, dtype=str),
        )

    def pool_excluding(self, partition: str) -> npt.NDArray[np.float64]:
        if partition not in self._cache:
            self._cache[partition] = self.pool[self.pool_partition != partition]
        return self._cache[partition]


class ExpectationScore(BaseModel):
    id: str
    score: float | None
    observed: dict[str, float | int | str | None]
    p_value: float | None = None


def _num(params: dict[str, float | int | str], key: str) -> float:
    return float(params[key])


def _present(record: KhipuRecord) -> set[int]:
    v = record.values
    return {int(x) for x in v[~np.isnan(v)]}


def block_value_matches(blocks: list[Block], present: set[int]) -> list[list[int]]:
    return [[v for v in b.values if v in present] for b in blocks]


def _positions(record: KhipuRecord) -> dict[int, list[int]]:
    pos: dict[int, list[int]] = {}
    for i, c in enumerate(record.cords):
        if c.value is not None:
            pos.setdefault(c.value, []).append(i)
    return pos


def relation_located(record: KhipuRecord, rel: Relation, window: int) -> bool:
    """All values present with cords in one validated group or within ``window`` cords."""
    pos = _positions(record)
    needed = [*rel.operands, rel.result]
    if any(v not in pos for v in needed):
        return False
    group_of = {i: gi for gi, g in enumerate(record.groups) for i in g}
    # Operands may repeat a value (e.g. 500 + 500): choose distinct cords.
    # Cap repeated values so pathological records stay tractable.
    for combo in product(*(pos[v][:40] for v in needed)):
        if len(set(combo)) < len(combo):
            continue
        groups = {group_of.get(i) for i in combo}
        if (len(groups) == 1 and None not in groups) or max(combo) - min(combo) < window:
            return True
    return False


def score_expectation(
    e: Expectation,
    record: KhipuRecord,
    n_resamples: int,
    seed: int,
    model: ReferenceModel | None = None,
    ctx: ScoringContext | None = None,
) -> ExpectationScore:
    p = e.params
    if e.kind in ("block_values", "block_relations"):
        if model is None:
            raise ValueError(f"{e.kind} needs the model structure")
        blocks = model.structure.blocks
        present = _present(record)
        if not present:
            return ExpectationScore(id=e.id, score=None, observed={"n_values": 0})
        if e.kind == "block_relations":
            window = int(p.get("window", 12))
            per_block = [[relation_located(record, r, window) for r in b.relations] for b in blocks]
            total = sum(len(x) for x in per_block)
            hits = sum(sum(x) for x in per_block)
            obs: dict[str, float | int | str | None] = {
                f"{b.id}_relations": f"{sum(x)}/{len(x)}"
                for b, x in zip(blocks, per_block, strict=True)
            }
            return ExpectationScore(id=e.id, score=hits / total, observed=obs)
        matches = block_value_matches(blocks, present)
        shares = [len(m) / len(b.values) for m, b in zip(matches, blocks, strict=True)]
        observed: dict[str, float | int | str | None] = {
            f"{b.id}_values": ",".join(map(str, m)) or "—"
            for b, m in zip(blocks, matches, strict=True)
        }
        observed["n_values"] = len(present)
        stat = float(sum(len(m) for m in matches))
        p_value = None
        if str(p.get("null", "pool")) == "decoy":
            # Structure-preserving null (core.specificity): the record is left
            # untouched; the official blocks are compared with decoy structures of
            # the same arithmetic shape and rounding.
            from kryvanta.core.specificity import decoy_p, generate_decoys

            k = int(p.get("n_decoys", 999))
            k2 = int(p.get("refine_decoys", 99999))
            spread = float(p.get("decoy_spread", 0.5))
            dseed = int(p.get("decoy_seed", 77))
            cache = ctx.decoys if ctx is not None else {}
            key1 = (model.id, model.version, k, spread, dseed)
            key2 = (model.id, model.version, k2, spread, dseed + 1_000_003)
            if key1 not in cache:
                cache[key1] = generate_decoys(blocks, k, dseed, spread)

            def stage2() -> list[list[list[int]]]:
                if key2 not in cache:
                    cache[key2] = generate_decoys(blocks, k2, dseed + 1_000_003, spread)
                return cache[key2]

            p_value, mean, used, _refined = decoy_p(
                present,
                int(stat),
                cache[key1],
                stage2 if k2 > k else None,
                float(p.get("refine_below", 0.02)),
            )
            observed["decoy_mean_matches"] = mean
            observed["n_decoys"] = used
            return ExpectationScore(
                id=e.id, score=float(np.mean(shares)), observed=observed, p_value=p_value
            )
        pool = ctx.pool_excluding(record.partition) if ctx is not None else np.empty(0)
        if pool.size > 0 and stat == 0:
            # P(T >= 0) = 1 exactly. Reporting it keeps every record in the FDR
            # family; testing only records with matches would be a selection bias.
            p_value = 1.0
        elif pool.size > 0:
            n = int((~np.isnan(record.values)).sum())
            targets = [np.array(b.values, dtype=np.float64) for b in blocks]

            def draw(g: np.random.Generator) -> float:
                sample = pool[g.integers(0, pool.size, n)]
                return float(sum(int(np.isin(t, sample).sum()) for t in targets))

            def draw_many(g: np.random.Generator, size: int) -> npt.NDArray[np.float64]:
                """Vectorized draws (chunked) for large refinements."""
                out = np.empty(size)
                done = 0
                while done < size:
                    k = min(size - done, max(1, 2_000_000 // max(n, 1)))
                    sample = pool[g.integers(0, pool.size, (k, n))]
                    out[done : done + k] = sum(
                        (sample[:, :, None] == t[None, None, :]).any(axis=1).sum(axis=1)
                        for t in targets
                    )
                    done += k
                return out

            first = null_test(stat, monte_carlo(draw, n_resamples, seed), "greater")
            test = first
            refine_below = float(p.get("refine_below", 0.02))
            refine_n = int(p.get("refine_resamples", 9999))
            if first.p_value <= refine_below and refine_n > n_resamples:
                # Same two-stage scheme as stats.adaptive_monte_carlo (fresh draws).
                g2 = np.random.default_rng(seed + 1_000_003)
                test = null_test(stat, draw_many(g2, refine_n), "greater")
            p_value = test.p_value
            observed["null_mean_matches"] = test.null_mean
        return ExpectationScore(
            id=e.id, score=float(np.mean(shares)), observed=observed, p_value=p_value
        )

    vp = value_profile(record)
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
        n_groups = len(record.groups)
        s = math.exp(-(((n_groups - _num(p, "target")) / _num(p, "scale")) ** 2))
        return ExpectationScore(id=e.id, score=s, observed={"n_groups": n_groups})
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
        observed2: dict[str, float | int | str | None] = {
            "n_sum_cords": res.n_sum_cords,
            "n_targets": res.n_targets,
        }
        if res.test is None:
            return ExpectationScore(id=e.id, score=None, observed=observed2)
        t = res.test
        observed2 |= {"null_mean": t.null_mean, "z": t.z}
        p_min = 1 / (n_resamples + 1)
        s = float(np.clip(math.log10(t.p_value) / math.log10(p_min), 0, 1)) + 0.0  # no -0.0
        return ExpectationScore(id=e.id, score=s, observed=observed2, p_value=t.p_value)
    raise ValueError(f"Unknown expectation kind {e.kind}")  # pragma: no cover


__all__ = [
    "ExpectationScore",
    "ReferenceModel",
    "ScoringContext",
    "SumMode",
    "available_models",
    "load_model",
    "score_expectation",
]
