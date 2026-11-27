"""Value and structure analysis.

Only *complete* values (``Cord.value is not None``) are used. A missing value
breaks every window that would contain it: we never assume what it was.

Sum relations
-------------
For a record with values ``v_1..v_n`` (NaN = missing), a cord ``i`` is a
*sum cord* if there is a contiguous window ``W = [j, k]`` with
``2 <= |W| <= max_window``, ``i ∉ W``, all values in ``W`` present, and
``Σ_{w∈W} v_w = v_i``.

* ``mode="adjacent"``: ``W`` must end at ``i-1`` or start at ``i+1``.
* ``mode="anywhere"``: ``W`` may be anywhere in the record.

Because complete values are positive integers, any window of length >= 2 that
contains ``i`` sums to more than ``v_i``; the exclusion ``i ∉ W`` is therefore
automatic in "anywhere" mode.

Targets with ``v_i < min_target`` are ignored to avoid trivial matches
(e.g. ``1 + 1 = 2``).

Group sums: a cord equals the total of a whole validated group other than
its own (all values in that group present).

Null model
----------
``permute_values`` shuffles the present values among the positions that have
a value, keeping missing positions fixed. This preserves each record's value
multiset and its pattern of missing data, and destroys only the ordering.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from kryvanta.core.model import FloatArray, KhipuRecord
from kryvanta.core.stats import NullTest, adaptive_monte_carlo

SumMode = Literal["adjacent", "anywhere"]


@dataclass(frozen=True)
class ValueProfile:
    n_values: int
    completeness: float
    total: float | None
    maximum: float | None
    median: float | None
    mean_log10: float | None
    share_multiple_of_10: float | None  # among values >= 10
    max_decimal_place: int | None  # 0 = units, 1 = tens, ...


def value_profile(record: KhipuRecord) -> ValueProfile:
    v = record.values[~np.isnan(record.values)]
    if v.size == 0:
        return ValueProfile(0, record.value_completeness, None, None, None, None, None, None)
    big = v[v >= 10]
    return ValueProfile(
        n_values=int(v.size),
        completeness=record.value_completeness,
        total=float(v.sum()),
        maximum=float(v.max()),
        median=float(np.median(v)),
        mean_log10=float(np.log10(v).mean()),
        share_multiple_of_10=float((big % 10 == 0).mean()) if big.size else None,
        max_decimal_place=int(np.floor(np.log10(v.max()))),
    )


def _window_sums(values: FloatArray, length: int) -> FloatArray:
    """Sums of all contiguous windows of ``length``; NaN if any member is missing."""
    if values.size < length:
        return np.empty(0)
    filled = np.nan_to_num(values, nan=0.0)
    missing = np.isnan(values).astype(np.int64)
    cs = np.concatenate([[0.0], np.cumsum(filled)])
    cm = np.concatenate([[0], np.cumsum(missing)])
    sums: FloatArray = np.asarray(cs[length:] - cs[:-length], dtype=np.float64)
    has_missing = (cm[length:] - cm[:-length]) > 0
    sums[has_missing] = np.nan
    return sums


def sum_cord_mask(
    values: FloatArray,
    max_window: int = 12,
    min_target: float = 10,
    mode: SumMode = "adjacent",
) -> np.ndarray:
    """Boolean mask of sum cords under the definition in the module docstring."""
    n = values.size
    mask = np.zeros(n, dtype=bool)
    target_ok = ~np.isnan(values) & (values >= min_target)
    if not target_ok.any():
        return mask
    for length in range(2, min(max_window, n - 1) + 1):
        sums = _window_sums(values, length)  # sums[j] covers [j, j+length)
        if sums.size == 0:
            break
        if mode == "anywhere":
            valid = sums[~np.isnan(sums)]
            if valid.size:
                mask |= target_ok & np.isin(values, valid)
            continue
        idx = np.arange(n)
        # window ending at i-1 starts at i-length
        before = idx - length
        ok_b = before >= 0
        hit_b = np.zeros(n, dtype=bool)
        hit_b[ok_b] = sums[before[ok_b]] == values[ok_b]
        # window starting at i+1
        after = idx + 1
        ok_a = after <= n - length
        hit_a = np.zeros(n, dtype=bool)
        hit_a[ok_a] = sums[after[ok_a]] == values[ok_a]
        mask |= target_ok & (hit_b | hit_a)
    return mask


def group_sum_mask(record: KhipuRecord, values: FloatArray | None = None) -> np.ndarray:
    """Cords whose value equals the full total of another validated group."""
    v = record.values if values is None else values
    mask = np.zeros(v.size, dtype=bool)
    totals: list[tuple[float, frozenset[int]]] = []
    for g in record.groups:
        gv = v[list(g)]
        if len(g) >= 2 and not np.isnan(gv).any():
            totals.append((float(gv.sum()), frozenset(g)))
    for i in range(v.size):
        if np.isnan(v[i]):
            continue
        mask[i] = any(t == v[i] and i not in members for t, members in totals)
    return mask


def permute_values(values: FloatArray, g: np.random.Generator) -> FloatArray:
    out = values.copy()
    present = ~np.isnan(values)
    out[present] = g.permutation(values[present])
    return out


@dataclass(frozen=True)
class SumRelationResult:
    n_targets: int  # cords eligible as targets (present and >= min_target)
    n_sum_cords: int
    sum_cord_indices: tuple[int, ...]
    n_group_sum_cords: int
    group_sum_indices: tuple[int, ...]
    test: NullTest | None  # Monte Carlo test on n_sum_cords
    params: dict[str, object]


def sum_relations(
    record: KhipuRecord,
    max_window: int = 12,
    min_target: float = 10,
    mode: SumMode = "adjacent",
    n_resamples: int = 0,
    seed: int | None = 0,
    refine_below: float = 0.0,
    refine_resamples: int = 0,
) -> SumRelationResult:
    v = record.values
    mask = sum_cord_mask(v, max_window, min_target, mode)
    gmask = group_sum_mask(record)
    n_targets = int((~np.isnan(v) & (v >= min_target)).sum())
    test = None
    if n_resamples > 0 and n_targets > 0:

        def draw(g: np.random.Generator) -> float:
            return float(sum_cord_mask(permute_values(v, g), max_window, min_target, mode).sum())

        test = adaptive_monte_carlo(
            float(mask.sum()),
            draw,
            n_resamples,
            seed or 0,
            "greater",
            refine_below,
            refine_resamples,
        ).test
    return SumRelationResult(
        n_targets=n_targets,
        n_sum_cords=int(mask.sum()),
        sum_cord_indices=tuple(int(i) for i in np.flatnonzero(mask)),
        n_group_sum_cords=int(gmask.sum()),
        group_sum_indices=tuple(int(i) for i in np.flatnonzero(gmask)),
        test=test,
        params={
            "max_window": max_window,
            "min_target": min_target,
            "mode": mode,
            "n_resamples": n_resamples,
            "seed": seed,
            "refine_below": refine_below,
            "refine_resamples": refine_resamples,
        },
    )
