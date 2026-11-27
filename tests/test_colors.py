import pytest

from kryvanta.core import colors


def test_parse_compound_vs_intervals() -> None:
    compound = colors.parse_color("AB:W")
    intervals = colors.parse_color("AB | W")
    assert compound.intervals == ("AB:W",)
    assert compound.is_compound and not compound.is_multi_interval
    assert intervals.intervals == ("AB", "W")
    assert intervals.is_multi_interval and not intervals.is_compound
    assert compound.base_codes == intervals.base_codes == ("AB", "W")
    assert compound.operators == (":",)


def test_parse_preserves_inner_spacing() -> None:
    p = colors.parse_color("DB :W")
    assert p.intervals == ("DB :W",)
    assert p.raw == "DB :W"


def test_symbols_are_not_reordered() -> None:
    assert colors.parse_color("W:AB").base_codes == ("W", "AB")


def test_entropy() -> None:
    assert colors.entropy(["A", "A"]) == (0.0, 0.0)
    h, hn = colors.entropy(["A", "B", None])
    assert h == pytest.approx(1.0) and hn == pytest.approx(1.0)


def test_runs_and_period() -> None:
    seq = ["A", "A", "B", "A", "A", "B", "A", "A", "B", "A", "A", "B"]
    assert colors.runs(["A", "A", "B"]) == [("A", 2), ("B", 1)]
    best = colors.best_period(seq, max_period=6, min_pairs=4)
    assert best is not None and best.period == 3 and best.score == 1.0


def test_best_period_none_for_constant() -> None:
    assert colors.best_period(["A"] * 20) is None


def test_profile() -> None:
    prof = colors.color_profile(["W", "W", "AB:W", None, "KB | W"])
    assert prof.n_present == 4
    assert prof.n_distinct == 3
    assert prof.compound_share == pytest.approx(0.25)
    assert prof.multi_interval_share == pytest.approx(0.25)
    assert prof.top[0] == ("W", 2)
