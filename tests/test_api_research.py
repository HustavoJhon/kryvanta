import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kryvanta.api.app import create_app
from kryvanta.config import Settings


@pytest.fixture
def client(sample_db: Path, tmp_path: Path) -> TestClient:
    settings = Settings(data_dir=sample_db.parent, results_dir=tmp_path / "results")
    return TestClient(create_app(settings), raise_server_exceptions=False)


def test_data_unavailable_is_503(tmp_path: Path) -> None:
    c = TestClient(create_app(Settings(data_dir=None)), raise_server_exceptions=False)
    r = c.get("/api/corpus/summary")
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "data_unavailable"


def test_corpus_summary(client: TestClient) -> None:
    body = client.get("/api/corpus/summary").json()
    assert body["counts"]["quipus"] == 3
    assert body["counts"]["kh_records"] == 4
    assert body["provenance"]["dataset_sha256"]
    assert client.get("/api/corpus/validation").json()["summary"]["fail"] >= 1
    assert "W" in client.get("/api/corpus/colors").json()["catalog"]


def test_list_filter_sort(client: TestClient) -> None:
    body = client.get("/api/khipus", params={"sort": "n_cords", "order": "desc"}).json()
    assert body["total"] == 4
    assert body["items"][0]["kh"] == "KH0001"
    assert client.get("/api/khipus", params={"q": "kh0002"}).json()["total"] == 1
    assert client.get("/api/khipus", params={"min_cords": 5}).json()["total"] == 1


def test_khipu_detail_preserves_nulls(client: TestClient) -> None:
    body = client.get("/api/khipus/KH0001").json()
    cords = body["cords"]
    assert len(cords) == 6
    compound = next(c for c in cords if c["color"] == "AB:W")
    assert compound["value"] is None and compound["is_compound"]
    assert compound["color_codes"] == ["AB", "W"]
    no_color = next(c for c in cords if c["color"] is None)
    assert no_color["value"] == 105
    assert body["features"]["log_n_cords"] is not None


def test_knots_and_patterns(client: TestClient) -> None:
    knots = client.get("/api/khipus/KH0001/knots").json()["knots"]
    assert sum(len(v) for v in knots.values()) > 0
    pat = client.get("/api/khipus/KH0001/patterns").json()
    assert "motifs" in pat and "note" in pat


def test_unknown_khipu_404(client: TestClient) -> None:
    r = client.get("/api/khipus/KH9999")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_similar_and_compare(client: TestClient) -> None:
    sim = client.get("/api/khipus/KH0001/similar", params={"k": 2}).json()
    assert len(sim["items"]) == 2
    cmp_ = client.get("/api/compare", params={"a": "KH0001", "b": "KH0002"}).json()
    assert 0 <= cmp_["similarity"]["combined"] <= 1
    assert "shared_values" in cmp_


def test_motifs_and_features(client: TestClient) -> None:
    assert client.get("/api/patterns/motifs", params={"n": 2}).json()["n"] == 2
    feats = client.get("/api/features").json()
    assert len(feats["rows"]) == 4


def test_models_and_ranking(client: TestClient) -> None:
    models = client.get("/api/models").json()["items"]
    assert models[0]["id"] == "huanuco"
    first = client.get("/api/ranking", params={"n_resamples": 19})
    assert first.status_code == 503 and first.json()["error"]["code"] == "computing"
    for _ in range(200):  # computed in a background thread; never blocks the request
        r = client.get("/api/ranking", params={"n_resamples": 19})
        if r.status_code == 200:
            break
        time.sleep(0.05)
    rank = r.json()
    assert "descifra" in rank["disclaimer"]
    assert rank["unresolved_exclusions"] == ["QU10001"]
    assert rank["total"] + rank["n_ineligible"] + len(rank["excluded"]) == 4
    assert client.get("/api/models/nope").status_code == 404


def test_experiment_job_lifecycle(client: TestClient) -> None:
    cat = client.get("/api/experiments").json()["items"]
    assert any(e["id"] == "E01_data_quality" for e in cat)
    job = client.post("/api/experiments/E01_data_quality/run", json={}).json()
    assert job["status"] == "running"
    for _ in range(100):
        status = client.get(f"/api/jobs/{job['id']}").json()
        if status["status"] != "running":
            break
        time.sleep(0.05)
    assert status["status"] == "done", status
    detail = client.get("/api/experiments/E01_data_quality").json()
    assert detail["latest"]["manifest"]["run_id"] == status["run_id"]
    run = client.get(f"/api/experiments/E01_data_quality/runs/{status['run_id']}")
    assert run.status_code == 200
    assert client.post("/api/experiments/nope/run", json={}).status_code == 404


def test_docs_endpoint(client: TestClient) -> None:
    items = client.get("/api/docs-md").json()["items"]
    assert "DATA" in items
    assert client.get("/api/docs-md/DATA").json()["markdown"].startswith("# Data")
    assert client.get("/api/docs-md/..%2F..%2Fetc").status_code == 404


def test_large_responses_are_gzipped(client: TestClient) -> None:
    r = client.get("/api/features", headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 200
    assert r.headers.get("content-encoding") == "gzip"


def test_endpoints_are_mutually_consistent(client: TestClient) -> None:
    summary = client.get("/api/corpus/summary").json()
    listing = client.get("/api/khipus", params={"limit": 1000}).json()
    assert listing["total"] == summary["counts"]["kh_records"]
    assert sum(r["n_cords"] for r in listing["items"]) == summary["counts"]["cords"]
    for item in listing["items"]:
        detail = client.get(f"/api/khipus/{item['kh']}").json()
        assert len(detail["cords"]) == item["n_cords"]
        assert detail["meta"]["value_completeness"] == item["value_completeness"]
        present = sum(c["value"] is not None for c in detail["cords"])
        assert present / len(detail["cords"]) == item["value_completeness"]
