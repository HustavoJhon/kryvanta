import numpy as np
import pytest

from kryvanta.core.model import Cord, KhipuRecord
from kryvanta.core.sequences import (
    group_structure,
    ordinal_physical_agreement,
    value_autocorrelation,
)
from kryvanta.core.values import (
    _window_sums,
    group_sum_mask,
    permute_values,
    sum_cord_mask,
    sum_relations,
    value_profile,
)
from kryvanta.ingest.schema import ColorStatus, ValueStatus

NAN = float("nan")


def make_record(
    values: list[float | None],
    groups: list[int] | None = None,
    attach: list[float | None] | None = None,
) -> KhipuRecord:
    cords = tuple(
        Cord(
            uid=f"c{i}",
            ordinal=i + 1,
            attach_cm=(attach[i] if attach else 0.0),
            length_cm=20.0,
            group_uid=(f"g{groups[i]}" if groups else None),
            group_ordinal=(groups[i] if groups else None),
            color="W",
            color_status=ColorStatus.SINGLE,
            value=None if v is None else int(v),
            value_status=ValueStatus.RECORDED_SUM if v is not None else ValueStatus.NO_KNOTS,
            n_knots=1,
            incidents=(),
        )
        for i, v in enumerate(values)
    )
    return KhipuRecord("KHX", "QUX", "KHX", None, None, None, "okr", cords)


def test_window_sums_respect_missing() -> None:
    sums = _window_sums(np.array([1.0, 2.0, NAN, 4.0]), 2)
    assert sums[0] == 3.0
    assert np.isnan(sums[1]) and np.isnan(sums[2])


def test_adjacent_sum_cord() -> None:
    # 10 + 25 + 33 = 68 directly before the 68; no other window matches
    v = np.array([10.0, 25.0, 33.0, 68.0, 7.0])
    mask = sum_cord_mask(v, mode="adjacent")
    assert mask.tolist() == [False, False, False, True, False]


def test_sum_cord_after_window() -> None:
    v = np.array([45.0, 15.0, 30.0, 3.0])
    assert sum_cord_mask(v, mode="adjacent")[0]


def test_missing_value_blocks_sum() -> None:
    v = np.array([10.0, NAN, 30.0, 40.0])
    assert not sum_cord_mask(v, mode="adjacent")[3]


def test_min_target_avoids_trivial() -> None:
    v = np.array([1.0, 1.0, 2.0])
    assert not sum_cord_mask(v, min_target=10).any()
    assert sum_cord_mask(v, min_target=1)[2]


def test_anywhere_mode_finds_distant_window() -> None:
    v = np.array([25.0, 3.0, 4.0, 10.0, 15.0])
    assert not sum_cord_mask(v, mode="adjacent")[0]
    assert sum_cord_mask(v, mode="anywhere")[0]


def test_group_sum() -> None:
    rec = make_record([10, 20, 30, 60, 5], groups=[1, 1, 1, 2, 2])
    assert group_sum_mask(rec).tolist() == [False, False, False, True, False]


def test_permute_values_keeps_missing_positions() -> None:
    v = np.array([1.0, NAN, 3.0, 4.0])
    p = permute_values(v, np.random.default_rng(0))
    assert np.isnan(p[1])
    assert sorted(p[~np.isnan(p)]) == [1.0, 3.0, 4.0]


def test_sum_relations_significance() -> None:
    # Structured record: many group totals right after their members.
    vals: list[float | None] = []
    g = np.random.default_rng(5)
    for _ in range(8):
        parts = [float(x) for x in g.integers(11, 99, 4)]
        vals.extend([*parts, sum(parts)])
    res = sum_relations(make_record(vals), n_resamples=199, seed=1)
    assert res.n_sum_cords == 8
    assert res.test is not None and res.test.p_value < 0.05


def test_value_profile_none_when_empty() -> None:
    prof = value_profile(make_record([None, None]))
    assert prof.n_values == 0 and prof.total is None


def test_value_profile() -> None:
    prof = value_profile(make_record([10, 200, 3, None]))
    assert prof.n_values == 3
    assert prof.share_multiple_of_10 == 1.0
    assert prof.max_decimal_place == 2
    assert prof.completeness == pytest.approx(0.75)


def test_position_agreement() -> None:
    rec = make_record([1, 2, 3, 4], attach=[1.0, 2.0, 3.0, 2.5])
    agr = ordinal_physical_agreement(rec)
    assert agr.n_pairs == 4 and agr.monotonic_violations == 1
    assert agr.spearman_rho is not None and agr.spearman_rho > 0.5
    flat = ordinal_physical_agreement(make_record([1, 2, 3]))
    assert flat.zero_share == 1.0 and flat.spearman_rho is None


def test_autocorrelation() -> None:
    rec = make_record([float(10 + i) for i in range(30)])
    ac = value_autocorrelation(rec, n_resamples=199)
    assert ac.r is not None and ac.r > 0.9
    assert ac.test is not None and ac.test.p_value < 0.05


def test_group_structure() -> None:
    gs = group_structure(make_record([1, 2, 3, 4, 5], groups=[1, 1, 2, 2, 2]))
    assert gs.sizes == (2, 3) and gs.ungrouped == 0
    assert gs.size_cv == pytest.approx(0.2)
