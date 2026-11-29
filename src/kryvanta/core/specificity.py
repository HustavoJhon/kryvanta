"""Nulls for "does this record contain the reference blocks?" that keep every
record's internal structure intact.

Why: a null that draws values independently from the corpus breaks the
dependencies inside a record (records rich in round hundreds tend to contain
*any* round hundreds). Both nulls below leave the observed record untouched.

Statistic: ``S(r, B)`` = number of distinct values of the blocks ``B`` present
among record ``r``'s complete values (summed over blocks).

1. **Decoy-structure null (per record).** Randomize the *hypothesis*, not the
   data: draw K decoy block structures with the same arithmetic shape, the
   same rounding of each operand (multiple of 10 or 100), shared operands kept
   shared, and no official value. Then

       p(r) = (1 + #{k : S(r, D_k) >= S(r, B)}) / (K + 1).

   Under H0 "the official structure is no more present in r than an arbitrary
   structure of the same shape and rounding", this is a valid Monte Carlo
   p-value (the official structure is exchangeable with the decoys). Records at
   the resolution floor are refined with a larger independent decoy set
   (two-stage, as for E02). Family for FDR: records with ≥ 1 complete value.

2. **Matched-records null.** Compare ``S(r, B)`` with the same statistic on
   real records of *other* units with a similar number of complete values
   (ratio within ``size_tol``) and similar magnitude (|Δ median log10 v| ≤
   ``mag_tol``):

       p(r) = (1 + #{m : S(m, B) >= S(r, B)}) / (M + 1).

   Records keep all their real internal dependencies. With few matches (M
   small) the test has little resolution; M is reported.

3. **Selection (max-statistic) correction.** When the best record is singled
   out, compare ``max_r S(r, B)`` with ``max_r S(r, D_k)`` over decoys.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from kryvanta.core.model import KhipuRecord
from kryvanta.core.reference import Block, Relation


def _trailing_zeros(v: int) -> int:
    z = 0
    while v and v % 10 == 0 and z < 2:
        v //= 10
        z += 1
    return z


def decoy_blocks(
    blocks: Sequence[Block],
    g: np.random.Generator,
    forbidden: set[int],
    spread: float = 0.5,
) -> list[list[int]]:
    """One decoy structure: same shape and rounding, values in ``[(1-s)v, (1+s)v]``.

    Free operands get a random multiple of ``10**z`` (z = trailing zeros, ≤ 2)
    in the range, never an official value nor a value already used; results
    are recomputed by summation. Operands shared across blocks stay shared.
    """
    mapping: dict[int, int] = {}
    results = {r.result for b in blocks for r in b.relations}

    def sub(v: int) -> int:
        if v not in mapping:
            step = 10 ** _trailing_zeros(v)
            lo, hi = int((1 - spread) * v) // step, int((1 + spread) * v) // step
            for _ in range(10_000):
                cand = int(g.integers(lo, hi + 1)) * step
                if cand > 0 and cand not in forbidden and cand not in mapping.values():
                    mapping[v] = cand
                    break
            else:
                raise ValueError(
                    f"Cannot draw a decoy for {v} with spread {spread}: too few distinct "
                    "values with its rounding outside the official set; widen the spread"
                )
        return mapping[v]

    out: list[list[int]] = []
    for b in blocks:
        local: dict[int, int] = {}
        vals: list[int] = []
        for rel in b.relations:
            ops = [local[o] if o in results else sub(o) for o in rel.operands]
            res = sum(ops)
            local[rel.result] = res
            for v in [*ops, res]:
                if v not in vals:
                    vals.append(v)
        if len(vals) != len(b.values) or forbidden & set(vals):
            return decoy_blocks(blocks, g, forbidden, spread)  # a sum collided: redraw
        out.append(vals)
    return out


def generate_decoys(
    blocks: Sequence[Block], n: int, seed: int, spread: float = 0.5
) -> list[list[list[int]]]:
    """``n`` decoy structures; deterministic given (blocks, n, seed, spread).

    Cached per process: large refinement sets (10^5) are reused by the API,
    the ranking and the experiments instead of being regenerated.
    """
    key = tuple((b.id, tuple((tuple(r.operands), r.result) for r in b.relations)) for b in blocks)
    return [list(map(list, d)) for d in _decoys_cached(key, n, seed, spread)]


@lru_cache(maxsize=16)
def _decoys_cached(
    key: tuple[tuple[str, tuple[tuple[tuple[int, ...], int], ...]], ...],
    n: int,
    seed: int,
    spread: float,
) -> tuple[tuple[tuple[int, ...], ...], ...]:
    blocks = [
        Block(
            id=bid,
            label=bid,
            relations=[Relation(operands=list(ops), result=res) for ops, res in rels],
            source="cache",
            verification="interpretation",
        )
        for bid, rels in key
    ]
    g = np.random.default_rng(seed)
    forbidden = {v for b in blocks for v in b.values}
    return tuple(
        tuple(tuple(b) for b in decoy_blocks(blocks, g, forbidden, spread)) for _ in range(n)
    )


def present_values(record: KhipuRecord) -> set[int]:
    v = record.values
    return {int(x) for x in v[~np.isnan(v)]}


def match_count(blocks_values: Sequence[Sequence[int]], present: set[int]) -> int:
    return sum(sum(v in present for v in b) for b in blocks_values)


Decoys = Sequence[Sequence[Sequence[int]]]


def _counts(decoys: Decoys, present: set[int]) -> np.ndarray:
    """``match_count`` for every decoy at once (decoys share one shape)."""
    if len(decoys) == 0:
        return np.empty(0)
    flat = np.array([[v for b in d for v in b] for d in decoys], dtype=np.int64)
    return np.isin(flat, np.fromiter(present, dtype=np.int64)).sum(axis=1).astype(float)


def decoy_p(
    present: set[int],
    observed: int,
    stage1: Decoys,
    stage2: Callable[[], Decoys] | None = None,
    refine_below: float = 0.02,
) -> tuple[float, float, int, bool]:
    """Two-stage decoy p-value: (p, decoy mean, decoys used, refined).

    With K decoys the smallest p is 1/(K+1). Records with ``p ≤ refine_below``
    are re-tested against a larger, independent set of decoys (``stage2``),
    exactly like ``stats.adaptive_monte_carlo``; the procedure is valid for the
    same reason (docs/METHODOLOGY.md §6.1).
    """
    counts = _counts(stage1, present)
    k = len(stage1)
    p = float((1 + (counts >= observed).sum()) / (k + 1))
    mean = float(counts.mean()) if k else float("nan")
    if stage2 is not None and p <= refine_below:
        second = stage2()
        c2 = _counts(second, present)
        return (
            float((1 + (c2 >= observed).sum()) / (len(second) + 1)),
            float(c2.mean()),
            len(second),
            True,
        )
    return p, mean, k, False


@dataclass(frozen=True)
class SpecificityRow:
    kh: str
    observed: int  # official block values present
    decoy_mean: float
    p_decoy: float | None  # None: no complete values (outside the test family)
    n_decoys: int
    refined: bool
    n_matched_records: int
    p_matched: float | None


def _log_median(record: KhipuRecord) -> float | None:
    v = record.values[~np.isnan(record.values)]
    v = v[v > 0]
    return float(np.median(np.log10(v))) if v.size else None


def specificity(
    records: Sequence[KhipuRecord],
    official: Sequence[Sequence[int]],
    decoys: Sequence[Sequence[Sequence[int]]],
    size_tol: float = 1.5,
    mag_tol: float = 0.25,
    refine_decoys: Callable[[], Decoys] | None = None,
    refine_below: float = 0.02,
) -> list[SpecificityRow]:
    """Per-record specificity. The test family is fixed a priori: records with at
    least one complete value (a record without values cannot contain any)."""
    present = {r.kh: present_values(r) for r in records}
    obs = {r.kh: match_count(official, present[r.kh]) for r in records}
    n_vals = {r.kh: len(present[r.kh]) for r in records}
    mag = {r.kh: _log_median(r) for r in records}
    rows = []
    for r in records:
        s0 = obs[r.kh]
        p_decoy: float | None
        if present[r.kh]:
            p_decoy, decoy_mean, n_dec, refined = decoy_p(
                present[r.kh], s0, decoys, refine_decoys, refine_below
            )
        else:
            p_decoy, decoy_mean, n_dec, refined = None, float("nan"), 0, False
        matched = [
            m
            for m in records
            if m.partition != r.partition
            and n_vals[m.kh] > 0
            and n_vals[r.kh] > 0
            and max(n_vals[m.kh], n_vals[r.kh]) / min(n_vals[m.kh], n_vals[r.kh]) <= size_tol
            and mag[m.kh] is not None
            and mag[r.kh] is not None
            and abs((mag[m.kh] or 0) - (mag[r.kh] or 0)) <= mag_tol
        ]
        p_matched = (
            float((1 + sum(obs[m.kh] >= s0 for m in matched)) / (len(matched) + 1))
            if matched
            else None
        )
        rows.append(
            SpecificityRow(r.kh, s0, decoy_mean, p_decoy, n_dec, refined, len(matched), p_matched)
        )
    return rows


def max_statistic_p(
    records: Sequence[KhipuRecord],
    official: Sequence[Sequence[int]],
    decoys: Sequence[Sequence[Sequence[int]]],
) -> tuple[int, float, float]:
    """(best official count, mean best decoy count, max-statistic p)."""
    present = [present_values(r) for r in records]
    best = max((match_count(official, p) for p in present), default=0)
    best_decoy = np.array(
        [max((match_count(d, p) for p in present), default=0) for d in decoys], dtype=float
    )
    p = float((1 + (best_decoy >= best).sum()) / (len(decoys) + 1))
    return best, float(best_decoy.mean()), p
