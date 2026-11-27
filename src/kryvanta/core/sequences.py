"""Sequence and position analysis.

Ordinal position (``Cord.ordinal`` = CORD_ORDINAL) and physical position
(``Cord.attach_cm`` = ATTACH_POS) are different observations and are analysed
separately; neither is used to fill the other.

* ``ordinal_physical_agreement``: Spearman rho between ordinal and attach_cm over
  cords with both present. ``zero_share`` reports how many attach_cm are 0
  (a valid observation, but a constant 0 carries no positional information).
* ``value_autocorrelation``: lag-1 Pearson correlation of ``log10(v)`` over
  consecutive pairs where both values are present; Monte Carlo test with the
  ``permute_values`` null (order destroyed, multiset and gaps preserved).
* ``group_structure``: group sizes and their coefficient of variation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats as sps

from kryvanta.core.model import FloatArray, KhipuRecord
from kryvanta.core.stats import NullTest, monte_carlo, null_test
from kryvanta.core.values import permute_values


@dataclass(frozen=True)
class PositionAgreement:
    n_pairs: int
    zero_share: float | None
    spearman_rho: float | None
    monotonic_violations: int  # consecutive cords whose attach_cm decreases


def ordinal_physical_agreement(record: KhipuRecord) -> PositionAgreement:
    pairs = [
        (c.ordinal, c.attach_cm)
        for c in record.cords
        if c.ordinal is not None and c.attach_cm is not None
    ]
    if not pairs:
        return PositionAgreement(0, None, None, 0)
    o = np.array([p[0] for p in pairs], dtype=float)
    a = np.array([p[1] for p in pairs], dtype=float)
    zero_share = float((a == 0).mean())
    rho: float | None = None
    if len(pairs) >= 3 and np.ptp(a) > 0 and np.ptp(o) > 0:
        rho = float(sps.spearmanr(o, a).statistic)
    violations = int((np.diff(a) < 0).sum())
    return PositionAgreement(len(pairs), zero_share, rho, violations)


def _lag1_log(values: FloatArray) -> float:
    lv = np.log10(values)
    x, y = lv[:-1], lv[1:]
    ok = ~np.isnan(x) & ~np.isnan(y)
    if ok.sum() < 3 or np.ptp(x[ok]) == 0 or np.ptp(y[ok]) == 0:
        return float("nan")
    return float(np.corrcoef(x[ok], y[ok])[0, 1])


@dataclass(frozen=True)
class Autocorrelation:
    n_pairs: int
    r: float | None
    test: NullTest | None


def value_autocorrelation(
    record: KhipuRecord, n_resamples: int = 0, seed: int | None = 0
) -> Autocorrelation:
    v = record.values
    present = ~np.isnan(v)
    n_pairs = int((present[:-1] & present[1:]).sum()) if v.size > 1 else 0
    r = _lag1_log(v)
    if np.isnan(r):
        return Autocorrelation(n_pairs, None, None)
    test = None
    if n_resamples > 0:

        def draw(g: np.random.Generator) -> float:
            val = _lag1_log(permute_values(v, g))
            return 0.0 if np.isnan(val) else val

        test = null_test(r, monte_carlo(draw, n_resamples, seed), "two-sided")
    return Autocorrelation(n_pairs, r, test)


@dataclass(frozen=True)
class GroupStructure:
    n_groups: int
    sizes: tuple[int, ...]
    ungrouped: int
    size_cv: float | None


def group_structure(record: KhipuRecord) -> GroupStructure:
    sizes = tuple(len(g) for g in record.groups)
    grouped = sum(sizes)
    cv = None
    if len(sizes) >= 2:
        arr = np.array(sizes, dtype=float)
        cv = float(arr.std(ddof=0) / arr.mean())
    return GroupStructure(len(sizes), sizes, record.n - grouped, cv)
