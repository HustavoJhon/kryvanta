"""Statistical validation primitives. All randomness goes through an explicit seed.

Definitions
-----------
Permutation / Monte Carlo p-value (one-sided, "greater"):

    p = (1 + #{b : T_b >= T_obs}) / (B + 1)

where ``T_b`` are statistics under the null model. The +1 correction keeps
``p > 0`` and makes the test valid for finite ``B`` (Phipson & Smyth 2010).
"less" uses ``T_b <= T_obs``; "two-sided" doubles the smaller tail (capped at 1).

Effect size against the null: ``z = (T_obs - mean(T_null)) / sd(T_null)``.

Bootstrap CI: percentile interval of the statistic over resamples drawn with
replacement. ``group_bootstrap`` resamples whole groups (cluster bootstrap) so
related records are never split.

Multiple testing: Benjamini-Hochberg q-values.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Hashable, Iterator, Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt

Alternative = Literal["greater", "less", "two-sided"]
FloatArray = npt.NDArray[np.float64]


def rng(seed: int | None) -> np.random.Generator:
    return np.random.default_rng(seed)


@dataclass(frozen=True)
class NullTest:
    observed: float
    null_mean: float
    null_sd: float
    p_value: float
    z: float | None
    n_resamples: int
    alternative: Alternative

    def to_dict(self) -> dict[str, float | int | str | None]:
        return {
            "observed": self.observed,
            "null_mean": self.null_mean,
            "null_sd": self.null_sd,
            "p_value": self.p_value,
            "z": self.z,
            "n_resamples": self.n_resamples,
            "alternative": self.alternative,
        }


def empirical_p(observed: float, null: FloatArray, alternative: Alternative = "greater") -> float:
    b = null.size
    if b == 0:
        return float("nan")
    ge = (1 + np.count_nonzero(null >= observed - 1e-12)) / (b + 1)
    le = (1 + np.count_nonzero(null <= observed + 1e-12)) / (b + 1)
    if alternative == "greater":
        return float(ge)
    if alternative == "less":
        return float(le)
    return float(min(1.0, 2 * min(ge, le)))


def null_test(observed: float, null: FloatArray, alternative: Alternative = "greater") -> NullTest:
    mean = float(null.mean()) if null.size else float("nan")
    sd = float(null.std(ddof=1)) if null.size > 1 else 0.0
    z = (observed - mean) / sd if sd > 0 else None
    return NullTest(
        observed=float(observed),
        null_mean=mean,
        null_sd=sd,
        p_value=empirical_p(observed, null, alternative),
        z=z,
        n_resamples=int(null.size),
        alternative=alternative,
    )


def monte_carlo(
    statistic: Callable[[np.random.Generator], float],
    n_resamples: int,
    seed: int | None,
) -> FloatArray:
    """Draw ``n_resamples`` values of a statistic under a user-defined null generator."""
    g = rng(seed)
    return np.fromiter((statistic(g) for _ in range(n_resamples)), np.float64, n_resamples)


@dataclass(frozen=True)
class AdaptiveTest:
    test: NullTest
    refined: bool


def adaptive_monte_carlo(
    observed: float,
    draw: Callable[[np.random.Generator], float],
    n_resamples: int,
    seed: int,
    alternative: Alternative = "greater",
    refine_below: float = 0.02,
    refine_resamples: int = 9999,
) -> AdaptiveTest:
    """Two-stage Monte Carlo test for many simultaneous tests.

    Stage 1 uses ``n_resamples`` draws. If its p-value is ``<= refine_below``
    the test is repeated with ``refine_resamples`` *fresh* draws (independent
    seed) and that p-value is reported. With B draws the smallest attainable
    p is 1/(B+1): e.g. 0.005 for B=199, which can never survive BH correction
    across hundreds of tests. Refining only promising tests restores the
    resolution at a fraction of the cost. Each reported p-value is a valid
    Monte Carlo p-value for its own draws.
    """
    first = null_test(observed, monte_carlo(draw, n_resamples, seed), alternative)
    if first.p_value > refine_below or refine_resamples <= n_resamples:
        return AdaptiveTest(first, False)
    second = null_test(observed, monte_carlo(draw, refine_resamples, seed + 1_000_003), alternative)
    return AdaptiveTest(second, True)


def permutation_test(
    data: FloatArray,
    statistic: Callable[[FloatArray], float],
    n_resamples: int = 999,
    seed: int | None = 0,
    alternative: Alternative = "greater",
) -> NullTest:
    """Null model: the order of ``data`` is exchangeable."""
    observed = statistic(data)

    def draw(g: np.random.Generator) -> float:
        return statistic(g.permutation(data))

    return null_test(observed, monte_carlo(draw, n_resamples, seed), alternative)


def two_sample_permutation(
    a: FloatArray,
    b: FloatArray,
    statistic: Callable[[FloatArray, FloatArray], float] | None = None,
    n_resamples: int = 999,
    seed: int | None = 0,
    alternative: Alternative = "two-sided",
) -> NullTest:
    """Null model: labels a/b are exchangeable. Default statistic: difference of means."""
    stat = statistic or (lambda x, y: float(np.mean(x) - np.mean(y)))
    pooled = np.concatenate([a, b])
    n_a = a.size

    def draw(g: np.random.Generator) -> float:
        p = g.permutation(pooled)
        return stat(p[:n_a], p[n_a:])

    return null_test(stat(a, b), monte_carlo(draw, n_resamples, seed), alternative)


@dataclass(frozen=True)
class BootstrapCI:
    estimate: float
    low: float
    high: float
    level: float
    n_resamples: int

    def to_dict(self) -> dict[str, float | int]:
        return {
            "estimate": self.estimate,
            "low": self.low,
            "high": self.high,
            "level": self.level,
            "n_resamples": self.n_resamples,
        }


def bootstrap_ci(
    data: FloatArray,
    statistic: Callable[[FloatArray], float],
    n_resamples: int = 2000,
    level: float = 0.95,
    seed: int | None = 0,
) -> BootstrapCI:
    g = rng(seed)
    n = data.size
    boots = np.fromiter(
        (statistic(data[g.integers(0, n, n)]) for _ in range(n_resamples)), np.float64, n_resamples
    )
    alpha = (1 - level) / 2
    return BootstrapCI(
        estimate=float(statistic(data)),
        low=float(np.quantile(boots, alpha)),
        high=float(np.quantile(boots, 1 - alpha)),
        level=level,
        n_resamples=n_resamples,
    )


def group_bootstrap_ci[T](
    items: Sequence[T],
    groups: Sequence[Hashable],
    statistic: Callable[[list[T]], float],
    n_resamples: int = 2000,
    level: float = 0.95,
    seed: int | None = 0,
) -> BootstrapCI:
    """Cluster bootstrap: resample whole groups with replacement."""
    by_group: dict[Hashable, list[T]] = {}
    for item, grp in zip(items, groups, strict=True):
        by_group.setdefault(grp, []).append(item)
    keys = list(by_group)
    g = rng(seed)
    boots = np.empty(n_resamples)
    for i in range(n_resamples):
        sample: list[T] = []
        for k in g.integers(0, len(keys), len(keys)):
            sample.extend(by_group[keys[k]])
        boots[i] = statistic(sample)
    alpha = (1 - level) / 2
    return BootstrapCI(
        estimate=float(statistic(list(items))),
        low=float(np.quantile(boots, alpha)),
        high=float(np.quantile(boots, 1 - alpha)),
        level=level,
        n_resamples=n_resamples,
    )


def benjamini_hochberg(p_values: Sequence[float]) -> list[float]:
    """BH-adjusted q-values, in the input order. NaN p-values stay NaN."""
    p = np.asarray(p_values, dtype=np.float64)
    q = np.full_like(p, np.nan)
    ok = ~np.isnan(p)
    m = int(ok.sum())
    if m == 0:
        return q.tolist()
    idx = np.flatnonzero(ok)
    order = idx[np.argsort(p[ok])]
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.minimum(ranked, 1.0)
    return q.tolist()


def benjamini_yekutieli(p_values: Sequence[float]) -> list[float]:
    """BY-adjusted q-values: valid under arbitrary dependence between tests.

    ``q_BY = min(1, q_BH * c_m)`` with ``c_m = Σ_{i=1..m} 1/i``. Used as a
    robustness check when tests may be dependent (e.g. several KH records of
    one unit).
    """
    p = [x for x in p_values if not math.isnan(x)]
    c_m = sum(1 / i for i in range(1, len(p) + 1)) if p else 1.0
    return [min(1.0, q * c_m) if not math.isnan(q) else q for q in benjamini_hochberg(p_values)]


def group_kfold(
    groups: Sequence[Hashable], k: int = 5, seed: int | None = 0
) -> Iterator[tuple[list[int], list[int]]]:
    """Yield (train_idx, test_idx) with every group entirely on one side.

    Groups are shuffled with the seed, then assigned greedily to the fold with
    the fewest items so folds are balanced by size.
    """
    unique = list(dict.fromkeys(groups))
    if k < 2 or k > len(unique):
        raise ValueError(f"k must be in [2, n_groups={len(unique)}]")
    g = rng(seed)
    sizes: dict[Hashable, int] = {}
    for grp in groups:
        sizes[grp] = sizes.get(grp, 0) + 1
    shuffled = [unique[i] for i in g.permutation(len(unique))]
    shuffled.sort(key=lambda u: -sizes[u])  # stable: ties keep shuffled order
    fold_of: dict[Hashable, int] = {}
    load = [0] * k
    for grp in shuffled:
        f = int(np.argmin(load))
        fold_of[grp] = f
        load[f] += sizes[grp]
    for f in range(k):
        test = [i for i, grp in enumerate(groups) if fold_of[grp] == f]
        train = [i for i, grp in enumerate(groups) if fold_of[grp] != f]
        yield train, test


def assert_no_group_leak(
    train: Sequence[int], test: Sequence[int], groups: Sequence[Hashable]
) -> None:
    leaked = {groups[i] for i in train} & {groups[i] for i in test}
    if leaked:
        raise AssertionError(f"Group leakage between train and test: {sorted(map(str, leaked))}")
