import json
import math
from pathlib import Path

import numpy as np
import pytest

from kryvanta.core.model import KhipuRecord
from kryvanta.core.ranking import _fmt_p, rank_records
from kryvanta.core.reference import (
    Relation,
    ScoringContext,
    available_models,
    load_model,
    relation_located,
    score_expectation,
)
from tests.test_values_sequences import make_record


def rec(
    kh: str,
    values: list[float | None],
    groups: list[int] | None = None,
    qu: str | None = None,
    partition: str | None = None,
) -> KhipuRecord:
    base = make_record(values, groups=groups)
    return KhipuRecord(
        kh, qu or f"QU{kh[2:]}", partition or kh, None, None, None, "okr", base.cords
    )


# ---- model file ---------------------------------------------------------------


def test_huanuco_model_encodes_official_values() -> None:
    m = load_model("huanuco")
    assert "huanuco" in available_models()
    blocks = {b.id: b for b in m.structure.blocks}
    assert blocks["estatal"].values == [800, 700, 1500, 500, 2000]
    assert blocks["local"].values == [800, 580, 1380, 500, 1880]
    assert all(r.holds() for b in m.structure.blocks for r in b.relations)
    assert m.structure.symmetry == "not_enforced"
    ref = m.structure.administrative_reference
    assert ref is not None and ref.value == 4000 and "waranqa" in ref.meaning
    assert [x.code for x in m.exclusions] == ["QU10001"]
    # 4000 is not a scoring target and the old misreadings are gone
    kinds = {e.kind for e in m.expectations}
    assert not kinds & {"log_total_near", "group_count_near", "max_decimal_place"}


def test_model_rejects_wrong_arithmetic(tmp_path: Path) -> None:
    spec = json.loads(load_model("huanuco").model_dump_json())
    spec["structure"]["blocks"][1]["relations"][0]["result"] = 1400
    (tmp_path / "bad.json").write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="does not sum"):
        load_model("bad", tmp_path)


def test_model_rejects_unknown_source(tmp_path: Path) -> None:
    spec = json.loads(load_model("huanuco").model_dump_json())
    spec["exclusions"][0]["source"] = "nope"
    (tmp_path / "bad.json").write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="unknown source"):
        load_model("bad", tmp_path)


# ---- block scoring --------------------------------------------------------------


def _exp(kind: str):  # type: ignore[no-untyped-def]
    return next(e for e in load_model("huanuco").expectations if e.kind == kind)


def test_block_values_scores_blocks_independently() -> None:
    m = load_model("huanuco")
    full_state = rec("KH0001", [800, 700, 1500, 500, 2000, 13])
    s = score_expectation(_exp("block_values"), full_state, 19, 0, m)
    # estatal 5/5, local shares 800 and 500 -> 2/5; mean = 0.7. No symmetry forced.
    assert s.score == pytest.approx((1.0 + 0.4) / 2)
    assert s.observed["estatal_values"] == "800,700,1500,500,2000"


def test_block_values_none_without_values() -> None:
    m = load_model("huanuco")
    s = score_expectation(_exp("block_values"), rec("KH0002", [None, None]), 19, 0, m)
    assert s.score is None


def test_block_values_null_uses_other_units_only() -> None:
    m = load_model("huanuco")
    target = rec("KH0001", [800, 700, 1500, 500, 2000], partition="P1")
    sibling = rec("KH0002", [800, 700, 1500, 500, 2000] * 4, partition="P1")
    other = rec("KH0003", [11, 12, 13, 14, 15] * 4, partition="P2")
    ctx = ScoringContext.from_records([target, sibling, other])
    assert set(ctx.pool_excluding("P1").tolist()) == {11.0, 12.0, 13.0, 14.0, 15.0}
    pool_exp = _exp("block_values").model_copy(
        update={"params": {"null": "pool", "refine_below": 0.02, "refine_resamples": 199999}}
    )
    s = score_expectation(pool_exp, target, 99, 0, m, ctx)
    # Sibling of the same unit is excluded, so nothing in the pool matches; the
    # vectorized refinement reaches its resolution floor 1/(B2 + 1).
    assert s.p_value == pytest.approx(1 / 200000)


def test_block_values_default_null_is_decoy_and_keeps_record_intact() -> None:
    m = load_model("huanuco")
    e = _exp("block_values")
    assert e.params["null"] == "decoy"
    planted = rec("KH0001", [800, 700, 1500, 500, 2000, 13, 21])
    ctx = ScoringContext.from_records([planted])
    s = score_expectation(e, planted, 19, 0, m, ctx)
    # At the stage-1 floor, so it is refined with the larger independent decoy set.
    assert s.p_value == pytest.approx(1 / (int(e.params["refine_decoys"]) + 1))
    assert s.observed["n_decoys"] == int(e.params["refine_decoys"])
    assert s.observed["decoy_mean_matches"] is not None
    # Same record, same decoys (cached per model/version/params): deterministic.
    assert score_expectation(e, planted, 19, 0, m, ctx).p_value == s.p_value


def test_relation_located_requires_proximity() -> None:
    rel = Relation(operands=[800, 700], result=1500)
    near = rec("KH0001", [800, 700, 1500, 7])
    far = rec("KH0002", [800, *[3.0] * 20, 700, 1500])
    grouped = rec("KH0003", [800, *[3.0] * 20, 700, 1500], groups=[1] * 23)
    assert relation_located(near, rel, window=12)
    assert not relation_located(far, rel, window=12)
    assert relation_located(grouped, rel, window=12)


def test_relation_needs_distinct_cords_for_repeated_values() -> None:
    rel = Relation(operands=[500, 500], result=1000)
    assert not relation_located(rec("KH0001", [500, 1000]), rel, 12)
    assert relation_located(rec("KH0002", [500, 500, 1000]), rel, 12)


# ---- ranking -------------------------------------------------------------------


def test_ranking_excludes_reproductions_and_reports_unresolved(tmp_path: Path) -> None:
    spec = json.loads(load_model("huanuco").model_dump_json())
    spec["exclusions"].append({"code": "QU0009", "reason": "test", "source": "bases2026"})
    (tmp_path / "m.json").write_text(json.dumps(spec))
    m = load_model("m", tmp_path)
    records = [
        rec("KH0009", [800, 700, 1500, 500, 2000], qu="QU0009"),
        rec("KH0010", [11, 12, 13, 14, 15, 16]),
    ]
    res = rank_records(records, m, n_resamples=19)
    assert [x.kh for x in res.excluded] == ["KH0009"]
    assert res.unresolved_exclusions == ["QU10001"]
    assert [c.kh for c in res.candidates] == ["KH0010"]


def test_ranking_prefers_official_structure_and_explains() -> None:
    m = load_model("huanuco")
    g = np.random.default_rng(3)
    noise = [rec(f"KH{i:04d}", [float(x) for x in g.integers(1, 99, 20)]) for i in range(10, 20)]
    match = rec("KH0001", [800, 700, 1500, 500, 2000, 41, 7, 3], groups=[1] * 5 + [2] * 3)
    res = rank_records([*noise, match], m, n_resamples=99)
    top = res.candidates[0]
    assert top.kh == "KH0001"
    bv = next(c for c in top.components if c.id == "block_values")
    assert bv.p_value is not None and bv.q_value is not None and bv.q_value < 0.05
    assert any("[interpretación]" in line for line in top.explanation)
    assert "descifra" in res.disclaimer


def test_scores_in_unit_interval() -> None:
    m = load_model("huanuco")
    r = rec("KH0001", [800, 700, 1500, 500, 2000, 40, 30], groups=[1] * 7)
    ctx = ScoringContext.from_records([r, rec("KH0002", [5, 6, 7])])
    for e in m.expectations:
        s = score_expectation(e, r, 49, 0, m, ctx)
        assert s.score is None or 0 <= s.score <= 1


def test_summation_score_tracks_p_not_z() -> None:
    m = load_model("huanuco")
    summ = next(e for e in m.expectations if e.id == "summation")
    vals: list[float | None] = [float(v) for v in np.random.default_rng(4).integers(11, 500, 30)]
    vals[10] = (vals[8] or 0) + (vals[9] or 0)
    s = score_expectation(summ, make_record(vals), 199, 0)
    assert s.p_value is not None and s.score is not None
    expected = min(1.0, max(0.0, math.log10(s.p_value) / math.log10(1 / 200)))
    assert s.score == pytest.approx(expected)


def test_small_p_values_not_rounded_to_zero() -> None:
    assert _fmt_p(0.0002) == "2.0e-04"
    assert _fmt_p(0.0112) == "0.011"


def test_records_without_matches_stay_in_fdr_family() -> None:
    m = load_model("huanuco")
    match = rec("KH0001", [800, 700, 1500, 500, 2000])
    none = rec("KH0002", [11, 12, 13, 14, 15])
    ctx = ScoringContext.from_records([match, none])
    s = score_expectation(_exp("block_values"), none, 19, 0, m, ctx)
    assert s.score == 0 and s.p_value == 1.0
    res = rank_records([match, none], m, n_resamples=19)
    qs = [x.q_value for c in res.candidates for x in c.components if x.id == "block_values"]
    assert len(qs) == 2 and all(q is not None for q in qs)


def test_exclusion_schemes_do_not_cross_nomenclatures() -> None:
    from kryvanta.core.reference import Exclusion

    base = make_record([1, 2, 3])
    # Curated unit QU0574 whose investigator alias is the Quave code QU001.
    r = KhipuRecord("KH0589", "QU0574", "KH0589", "QU001;X9", None, None, "okr", base.cords)
    assert Exclusion(code="QU001", reason="x", source="s", scheme="alias").matches(r)
    assert not Exclusion(code="QU001", reason="x", source="s", scheme="unit").matches(r)
    assert Exclusion(code="QU0574", reason="x", source="s", scheme="unit").matches(r)
    assert not Exclusion(code="QU0574", reason="x", source="s", scheme="alias").matches(r)
    assert Exclusion(code="kh0589", reason="x", source="s", scheme="kh").matches(r)
    assert not Exclusion(code="QU10001", reason="x", source="s").matches(r)
