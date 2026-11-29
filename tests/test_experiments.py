import json
from pathlib import Path

import pytest

from kryvanta.cli import _parse_overrides
from kryvanta.errors import NotFoundError
from kryvanta.experiments.registry import all_specs
from kryvanta.experiments.runner import catalog, latest_result, list_runs, load_run, run_experiment
from kryvanta.services.workspace import Workspace, core_fingerprint

FAST = {"n_resamples": 9}


@pytest.fixture
def ws(sample_db: Path, tmp_path: Path) -> Workspace:
    return Workspace(sample_db, tmp_path / "results")


def test_registry_specs_documented() -> None:
    specs = all_specs()
    assert len(specs) >= 8
    for s in specs:
        assert s.question and s.hypothesis and s.null_model


@pytest.mark.parametrize("exp_id", [s.id for s in all_specs()])
def test_every_experiment_runs_on_synthetic(ws: Workspace, exp_id: str) -> None:
    overrides = dict(FAST)
    if exp_id == "E06_structural_clusters":
        overrides |= {"min_cords": 1, "n_clusters": 2}
    if exp_id == "E08_provenance_prediction":
        overrides |= {"min_class": 1, "k": 2}
    if exp_id == "E07_huanuco_ranking":
        overrides |= {"top": 3}
    out = run_experiment(ws, exp_id, overrides)
    assert "conclusion" in out["result"]
    json.dumps(out["result"])  # serializable


def test_manifest_has_provenance(ws: Workspace) -> None:
    out = run_experiment(ws, "E01_data_quality")
    prov = out["manifest"]["provenance"]
    assert prov["dataset_sha256"] == ws.corpus.sha256
    assert prov["engine_fingerprint"] == core_fingerprint()
    runs = list_runs(ws, "E01_data_quality")
    assert runs[0]["run_id"] == out["manifest"]["run_id"]
    assert load_run(ws, "E01_data_quality", runs[0]["run_id"])["result"] == out["result"]
    assert latest_result(ws, "E01_data_quality") is not None
    cat = {c["id"]: c for c in catalog(ws)}
    assert cat["E01_data_quality"]["n_runs"] == 1
    assert cat["E02_sum_relations"]["latest"] is None


def test_same_seed_same_result(ws: Workspace) -> None:
    a = run_experiment(ws, "E02_sum_relations", {**FAST, "min_targets": 1})["result"]
    b = run_experiment(ws, "E02_sum_relations", {**FAST, "min_targets": 1})["result"]
    assert a == b


def test_unknown_experiment_and_run(ws: Workspace) -> None:
    with pytest.raises(NotFoundError):
        run_experiment(ws, "nope")
    with pytest.raises(NotFoundError):
        load_run(ws, "E01_data_quality", "../../etc")


def test_ranking_cache_reused(ws: Workspace) -> None:
    first = ws.ranking(n_resamples=9)
    files = list((ws.results_dir / "cache").glob("ranking-huanuco-*.json"))
    assert len(files) == 1
    fresh = Workspace(ws.sqlite_path, ws.results_dir)
    assert fresh.ranking(n_resamples=9) == first
    fresh.ranking(n_resamples=19)
    assert len(list((ws.results_dir / "cache").glob("ranking-huanuco-*.json"))) == 2


def test_parse_overrides() -> None:
    assert _parse_overrides(["n=5", "mode=anywhere", "x=[1,2]"]) == {
        "n": 5,
        "mode": "anywhere",
        "x": [1, 2],
    }


def test_e10_explores_full_grid_and_adjusted_formula(ws: Workspace) -> None:
    from kryvanta.experiments.definitions import WEIGHT_SCHEMES, _adjusted

    # score over available components, times coverage of the weight
    w = {"a": 0.5, "b": 0.5}
    assert _adjusted({"a": 1.0, "b": None}, w) == 0.5
    assert _adjusted({"a": 1.0, "b": 0.0}, w) == 0.5
    assert _adjusted({"a": None, "b": None}, w) == 0.0
    out = run_experiment(
        ws,
        "E10_huanuco_sensitivity",
        {"n_resamples": 9, "n_decoys": 49, "windows": [4, 12], "min_cords": [1, 5]},
    )["result"]
    assert out["summary"]["n_configurations"] == 2 * len(WEIGHT_SCHEMES) * 2 * 2
    assert {n["null"] for n in out["nulls"]} == {"señuelos", "registros emparejados"}


def test_runs_are_never_overwritten_and_results_are_hashed(ws: Workspace) -> None:
    from kryvanta.experiments.runner import verify_run

    a = run_experiment(ws, "E01_data_quality")["manifest"]
    b = run_experiment(ws, "E01_data_quality")["manifest"]
    assert a["run_id"] != b["run_id"]  # same second and params: suffixed, not overwritten
    assert len(list_runs(ws, "E01_data_quality")) == 2
    env = a["environment"]
    assert env["python"] and env["packages"]["numpy"] and env["definitions_fingerprint"]
    assert verify_run(ws, "E01_data_quality", a["run_id"])["status"] == "ok"
    path = ws.results_dir / "experiments" / "E01_data_quality" / a["run_id"] / "result.json"
    path.write_text(path.read_text().replace("pass", "PASS", 1))
    assert verify_run(ws, "E01_data_quality", a["run_id"])["status"] == "modified"
