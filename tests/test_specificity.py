import numpy as np
import pytest

from kryvanta.core.model import KhipuRecord
from kryvanta.core.reference import load_model
from kryvanta.core.specificity import (
    generate_decoys,
    match_count,
    max_statistic_p,
    specificity,
)
from tests.test_values_sequences import make_record


def rec(kh: str, values: list[float | None], partition: str | None = None) -> KhipuRecord:
    base = make_record(values)
    return KhipuRecord(kh, f"QU{kh[2:]}", partition or kh, None, None, None, "okr", base.cords)


BLOCKS = load_model("huanuco").structure.blocks
OFFICIAL = [b.values for b in BLOCKS]


def test_decoys_keep_shape_rounding_and_sharing() -> None:
    official = {v for b in OFFICIAL for v in b}
    for spread in (0.5, 0.75, 1.0):
        for est, loc in generate_decoys(BLOCKS, 40, seed=1, spread=spread):
            a, b, ab, d, total = est
            assert a + b == ab and ab + d == total
            assert loc[0] == a and loc[3] == d
            assert loc[0] + loc[1] == loc[2] and loc[2] + loc[3] == loc[4]
            assert not (set(est) | set(loc)) & official
            assert a % 100 == 0 and d % 100 == 0 and loc[1] % 10 == 0
            assert (1 - spread) * 800 <= a <= (1 + spread) * 800


def test_infeasible_spread_fails_clearly() -> None:
    # 700 rounded to hundreds in [525, 875] leaves only 600 once official values
    # are excluded, which collides with other operands.
    with pytest.raises(ValueError, match="widen the spread"):
        generate_decoys(BLOCKS, 20, seed=0, spread=0.25)


def test_match_count() -> None:
    assert match_count(OFFICIAL, {800, 500, 2000, 7}) == 3 + 2


def test_decoy_null_detects_planted_structure() -> None:
    decoys = generate_decoys(BLOCKS, 199, seed=2)
    g = np.random.default_rng(3)
    planted = rec("KH0001", [800, 700, 1500, 500, 2000, *g.integers(1, 99, 20)])
    noise = rec("KH0002", [float(x) * 100 for x in g.integers(1, 30, 25)])
    rows = {r.kh: r for r in specificity([planted, noise], OFFICIAL, decoys)}
    assert rows["KH0001"].observed == 7 and rows["KH0001"].p_decoy == pytest.approx(1 / 200)
    assert rows["KH0002"].p_decoy > 0.05


def test_decoy_null_is_valid_when_official_is_exchangeable() -> None:
    """If the 'official' structure is just one more decoy, p must be ~uniform."""
    g = np.random.default_rng(5)
    structures = generate_decoys(BLOCKS, 400, seed=6)
    ps = []
    for i in range(300):
        values = [float(x) * 10 for x in g.integers(20, 200, 40)]  # round, magnitude-matched
        r = rec(f"KH{i:04d}", values)
        j = int(g.integers(0, len(structures)))
        pseudo_official = structures[j]
        others = structures[:j] + structures[j + 1 :]
        ps.append(specificity([r], pseudo_official, others[:99])[0].p_decoy)
    arr = np.array(ps)
    for alpha in (0.05, 0.1, 0.25):
        assert (arr <= alpha).mean() <= alpha + 3 * np.sqrt(alpha * (1 - alpha) / len(arr))


def test_matched_records_null_uses_other_units_of_similar_size_and_magnitude() -> None:
    target = rec("KH0001", [800, 700, 1500, 500, 2000, 300], partition="P1")
    sibling = rec("KH0002", [800, 700, 1500, 500, 2000, 300], partition="P1")  # same unit
    similar = [rec(f"KH{i:04d}", [900, 600, 1200, 400, 2100, 300]) for i in range(10, 19)]
    small = rec("KH0099", [5, 6, 7])  # different magnitude: not matched
    rows = {r.kh: r for r in specificity([target, sibling, *similar, small], OFFICIAL, [])}
    assert rows["KH0001"].n_matched_records == 9  # sibling and small excluded
    assert rows["KH0001"].p_matched == pytest.approx(1 / 10)


def test_max_statistic_p() -> None:
    decoys = generate_decoys(BLOCKS, 99, seed=8)
    records = [rec("KH0001", [800, 700, 1500, 500, 2000])]
    best, decoy_mean, p = max_statistic_p(records, OFFICIAL, decoys)
    assert best == 7 and decoy_mean < 1 and p == pytest.approx(1 / 100)


def test_refinement_resolves_records_at_the_floor() -> None:
    stage1 = generate_decoys(BLOCKS, 99, seed=2)
    planted = rec("KH0001", [800, 700, 1500, 500, 2000, 13])
    calls = []

    def stage2():  # type: ignore[no-untyped-def]
        calls.append(1)
        return generate_decoys(BLOCKS, 999, seed=3)

    row = specificity([planted], OFFICIAL, stage1, refine_decoys=stage2)[0]
    assert row.refined and row.n_decoys == 999 and row.p_decoy == pytest.approx(1 / 1000)
    noise = rec("KH0002", [11, 13, 17, 19])
    row2 = specificity([noise], OFFICIAL, stage1, refine_decoys=stage2)[0]
    assert not row2.refined and row2.p_decoy == 1.0 and len(calls) == 1


def test_records_without_values_are_outside_the_family() -> None:
    empty = rec("KH0003", [None, None])
    row = specificity([empty], OFFICIAL, generate_decoys(BLOCKS, 9, seed=1))[0]
    assert row.p_decoy is None and row.n_decoys == 0


def test_vectorized_counts_match_reference_implementation() -> None:
    from kryvanta.core.specificity import _counts

    decoys = generate_decoys(BLOCKS, 200, seed=4)
    present = {800, 900, 600, 1500, 1300, 500, 2000, 1700, 7}
    expected = [match_count(d, present) for d in decoys]
    assert _counts(decoys, present).tolist() == expected
