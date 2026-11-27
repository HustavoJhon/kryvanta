import json
import math
from pathlib import Path

import numpy as np
import pytest

from kryvanta.core.ranking import rank_records
from kryvanta.core.reference import available_models, load_model, score_expectation
from tests.test_values_sequences import make_record


def test_huanuco_model_loads() -> None:
    assert "huanuco" in available_models()
    m = load_model("huanuco")
    assert m.status == "provisional"
    assert {e.verification for e in m.expectations} <= {"verified_concept", "unverified"}


def test_unknown_source_rejected(tmp_path: Path) -> None:
    spec = json.loads(load_model("huanuco").model_dump_json())
    spec["expectations"][0]["source"] = "nope"
    (tmp_path / "bad.json").write_text(json.dumps(spec))
    with pytest.raises(ValueError):
        load_model("bad", tmp_path)


def _structured_record() -> list[float | None]:
    g = np.random.default_rng(1)
    vals: list[float | None] = []
    for _ in range(4):
        parts = [float(x) * 10 for x in g.integers(5, 60, 5)]
        vals.extend([*parts, sum(parts)])
    return vals


def test_scores_in_unit_interval() -> None:
    m = load_model("huanuco")
    rec = make_record(_structured_record(), groups=[i // 6 for i in range(24)])
    for e in m.expectations:
        s = score_expectation(e, rec, 99, 0)
        assert s.score is None or 0 <= s.score <= 1


def test_missing_values_not_scored() -> None:
    m = load_model("huanuco")
    rec = make_record([None] * 12)
    scores = {e.id: score_expectation(e, rec, 19, 0).score for e in m.expectations}
    assert scores["total_magnitude"] is None
    assert scores["round_values"] is None


def test_ranking_orders_and_explains() -> None:
    m = load_model("huanuco")
    structured = make_record(_structured_record(), groups=[i // 6 for i in range(24)])
    g = np.random.default_rng(2)
    noise = make_record([float(x) for x in g.integers(1, 9, 24)], groups=[0] * 24)
    tiny = make_record([10, 20])
    object.__setattr__(noise, "kh", "KHNOISE")
    object.__setattr__(tiny, "kh", "KHTINY")
    result = rank_records([noise, structured, tiny], m, n_resamples=99)
    assert [c.kh for c in result.candidates] == ["KHX", "KHNOISE"]
    assert result.ineligible[0].kh == "KHTINY"
    top = result.candidates[0]
    assert top.rank == 1 and top.percentile == 0.5
    assert top.explanation and any("sin verificar" in line for line in top.explanation)
    summ = next(c for c in top.components if c.id == "summation")
    assert summ.p_value is not None and summ.q_value is not None
    assert "descifra" in result.disclaimer


def test_summation_score_tracks_p_not_z() -> None:
    m = load_model("huanuco")
    summ = next(e for e in m.expectations if e.id == "summation")
    # One isolated sum among many random values: sparse null, large z, weak p.
    vals: list[float | None] = [float(v) for v in np.random.default_rng(4).integers(11, 500, 30)]
    vals[10] = (vals[8] or 0) + (vals[9] or 0)
    s = score_expectation(summ, make_record(vals), 199, 0)
    assert s.p_value is not None and s.score is not None
    expected = min(1.0, max(0.0, math.log10(s.p_value) / math.log10(1 / 200)))
    assert s.score == pytest.approx(expected)
    assert s.observed["z"] is None or s.score < 1.0 or s.p_value <= 1 / 200


def test_small_p_values_not_rounded_to_zero() -> None:
    from kryvanta.core.ranking import _fmt_p

    assert _fmt_p(0.0002) == "2.0e-04"
    assert _fmt_p(0.0112) == "0.011"
