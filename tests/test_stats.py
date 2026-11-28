import numpy as np
import pytest

from kryvanta.core import stats


def test_empirical_p_bounds() -> None:
    null = np.arange(99, dtype=float)
    assert stats.empirical_p(1000.0, null) == pytest.approx(1 / 100)
    assert stats.empirical_p(-1.0, null) == 1.0
    assert stats.empirical_p(-1.0, null, "less") == pytest.approx(1 / 100)


def test_permutation_detects_trend_and_not_noise() -> None:
    def lag1(x: np.ndarray) -> float:
        return float(np.corrcoef(x[:-1], x[1:])[0, 1])

    trend = np.arange(40, dtype=float)
    assert stats.permutation_test(trend, lag1, 499, seed=1).p_value < 0.01
    noise = np.random.default_rng(3).normal(size=40)
    assert stats.permutation_test(noise, lag1, 499, seed=1).p_value > 0.05


def test_permutation_is_reproducible() -> None:
    x = np.random.default_rng(0).normal(size=30)
    a = stats.permutation_test(x, lambda v: float(v[0]), 199, seed=7)
    b = stats.permutation_test(x, lambda v: float(v[0]), 199, seed=7)
    assert a == b


def test_two_sample_permutation() -> None:
    a = np.full(20, 5.0) + np.random.default_rng(1).normal(0, 0.1, 20)
    b = np.zeros(20)
    assert stats.two_sample_permutation(a, b, n_resamples=499).p_value < 0.01


def test_bootstrap_ci_contains_mean() -> None:
    x = np.random.default_rng(2).normal(10, 1, 200)
    ci = stats.bootstrap_ci(x, lambda v: float(v.mean()), 500)
    assert ci.low < 10 < ci.high
    assert ci.low < ci.estimate < ci.high


def test_group_bootstrap_resamples_groups() -> None:
    items = [1.0, 1.0, 1.0, 9.0]
    groups = ["a", "a", "a", "b"]
    ci = stats.group_bootstrap_ci(items, groups, lambda s: float(np.mean(s)), 300)
    # Resampling whole groups: the mean is 1, 9 or the 3-vs-1 mixture (3.0) etc.
    assert ci.low >= 1.0 and ci.high <= 9.0


def test_benjamini_hochberg() -> None:
    q = stats.benjamini_hochberg([0.01, 0.04, 0.03, float("nan"), 0.5])
    assert q[0] == pytest.approx(0.04)
    assert q[1] == pytest.approx(0.0533333, rel=1e-4)
    assert np.isnan(q[3])
    assert q[4] == pytest.approx(0.5)


def test_group_kfold_never_leaks() -> None:
    groups = [f"g{i // 3}" for i in range(30)] + ["big"] * 12
    folds = list(stats.group_kfold(groups, k=4, seed=0))
    assert len(folds) == 4
    covered: list[int] = []
    for train, test in folds:
        stats.assert_no_group_leak(train, test, groups)
        covered.extend(test)
    assert sorted(covered) == list(range(len(groups)))


def test_leak_detection() -> None:
    with pytest.raises(AssertionError):
        stats.assert_no_group_leak([0], [1], ["a", "a"])


def test_adaptive_refines_only_promising() -> None:
    def draw(g: np.random.Generator) -> float:
        return float(g.normal())

    strong = stats.adaptive_monte_carlo(10.0, draw, 99, 0, refine_resamples=1999)
    assert strong.refined and strong.test.n_resamples == 1999
    assert strong.test.p_value == pytest.approx(1 / 2000)
    weak = stats.adaptive_monte_carlo(0.0, draw, 99, 0, refine_resamples=1999)
    assert not weak.refined and weak.test.n_resamples == 99


def test_benjamini_yekutieli_is_more_conservative() -> None:
    ps = [0.001, 0.01, 0.02, 0.04, 0.3]
    bh = stats.benjamini_hochberg(ps)
    by = stats.benjamini_yekutieli(ps)
    c = sum(1 / i for i in range(1, 6))
    assert by[0] == pytest.approx(min(1, bh[0] * c))
    assert all(b >= a for a, b in zip(bh, by, strict=True))


def test_two_stage_p_values_are_valid_under_null() -> None:
    """Simulated H0: the reported two-stage p must satisfy P(p <= a) <= a."""
    g = np.random.default_rng(11)
    n_tests = 3000
    reported = []
    for i in range(n_tests):
        observed = float(g.normal())  # statistic drawn from the null itself

        def draw(gen: np.random.Generator) -> float:
            return float(gen.normal())

        reported.append(
            stats.adaptive_monte_carlo(
                observed, draw, 99, seed=i, refine_below=0.05, refine_resamples=999
            ).test.p_value
        )
    arr = np.array(reported)
    for alpha in (0.01, 0.05, 0.1):
        # Binomial tolerance: 3 standard errors above alpha.
        tol = 3 * np.sqrt(alpha * (1 - alpha) / n_tests)
        assert (arr <= alpha).mean() <= alpha + tol
