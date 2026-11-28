"""Reference models, ranking, experiments and methodology documents."""

from __future__ import annotations

import threading
import uuid
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Body, Query

from kryvanta.api.deps import WorkspaceDep
from kryvanta.core.reference import available_models, load_model
from kryvanta.errors import NotFoundError
from kryvanta.experiments.registry import all_specs, get
from kryvanta.experiments.runner import catalog, list_runs, load_run, run_experiment

router = APIRouter(tags=["research"])

DOCS_DIR = Path(__file__).resolve().parents[4] / "docs"
PUBLIC_DOCS = ("METHODOLOGY", "DATA", "EXPERIMENTS", "ARCHITECTURE")


@router.get("/models")
def models() -> dict[str, Any]:
    return {"items": [load_model(m).model_dump() for m in available_models()]}


@router.get("/models/{model_id}")
def model(model_id: str) -> dict[str, Any]:
    if model_id not in available_models():
        raise NotFoundError("Unknown model", details={"id": model_id})
    return load_model(model_id).model_dump()


@router.get("/ranking")
def ranking(
    ws: WorkspaceDep,
    model_id: str = Query("huanuco", alias="model"),
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    n_resamples: int = Query(199, ge=19, le=9999),
    seed: int = 0,
) -> dict[str, Any]:
    if model_id not in available_models():
        raise NotFoundError("Unknown model", details={"id": model_id})
    res = ws.ranking_or_start(model_id, n_resamples, seed)
    data = res.model_dump()
    data["total"] = len(res.candidates)
    data["candidates"] = data["candidates"][offset : offset + limit]
    data["n_ineligible"] = len(res.ineligible)
    data.pop("ineligible")
    return data


@router.get("/ranking/{kh}")
def ranking_entry(
    kh: str, ws: WorkspaceDep, model_id: str = Query("huanuco", alias="model")
) -> dict[str, Any]:
    res = ws.ranking_or_start(model_id)
    for c in res.candidates:
        if c.kh == kh:
            return {"candidate": c.model_dump(), "total": len(res.candidates)}
    for i in res.ineligible:
        if i.kh == kh:
            return {"candidate": None, "ineligible": i.model_dump(), "total": len(res.candidates)}
    raise NotFoundError("Record not in ranking", details={"kh": kh})


# ---- experiments ---------------------------------------------------------

_jobs: dict[str, dict[str, Any]] = {}
_jobs_lock = threading.Lock()


@router.get("/experiments")
def experiments(ws: WorkspaceDep) -> dict[str, Any]:
    return {"items": catalog(ws)}


@router.get("/experiments/{exp_id}")
def experiment_detail(exp_id: str, ws: WorkspaceDep) -> dict[str, Any]:
    try:
        spec = get(exp_id)
    except KeyError:
        raise NotFoundError("Unknown experiment", details={"id": exp_id}) from None
    runs = list_runs(ws, exp_id)
    latest = load_run(ws, exp_id, runs[0]["run_id"]) if runs else None
    return {"spec": spec.describe(), "runs": runs, "latest": latest}


@router.get("/experiments/{exp_id}/runs/{run_id}")
def experiment_run(exp_id: str, run_id: str, ws: WorkspaceDep) -> dict[str, Any]:
    return load_run(ws, exp_id, run_id)


@router.post("/experiments/{exp_id}/run", status_code=202)
def start_experiment(
    exp_id: str, ws: WorkspaceDep, params: Annotated[dict[str, Any] | None, Body()] = None
) -> dict[str, Any]:
    if exp_id not in {s.id for s in all_specs()}:
        raise NotFoundError("Unknown experiment", details={"id": exp_id})
    params = params or {}
    job_id = uuid.uuid4().hex[:12]
    job: dict[str, Any] = {
        "id": job_id,
        "experiment": exp_id,
        "status": "running",
        "params": params,
    }
    with _jobs_lock:
        _jobs[job_id] = job

    def work() -> None:
        try:
            out = run_experiment(ws, exp_id, params)
            job.update(status="done", run_id=out["manifest"]["run_id"])
        except Exception as exc:  # surfaced through the job status
            job.update(status="error", error=str(exc))

    threading.Thread(target=work, daemon=True).start()
    return job


@router.get("/jobs/{job_id}")
def job_status(job_id: str) -> dict[str, Any]:
    job = _jobs.get(job_id)
    if job is None:
        raise NotFoundError("Unknown job", details={"id": job_id})
    return job


# ---- methodology documents ----------------------------------------------


@router.get("/docs-md")
def docs_index() -> dict[str, Any]:
    return {"items": [d for d in PUBLIC_DOCS if (DOCS_DIR / f"{d}.md").is_file()]}


@router.get("/docs-md/{name}")
def docs_page(name: str) -> dict[str, Any]:
    if name not in PUBLIC_DOCS or not (DOCS_DIR / f"{name}.md").is_file():
        raise NotFoundError("Unknown document", details={"name": name})
    return {"name": name, "markdown": (DOCS_DIR / f"{name}.md").read_text(encoding="utf-8")}
