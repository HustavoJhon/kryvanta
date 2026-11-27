"""Run experiments and persist results with full provenance.

Layout::

    results/experiments/<id>/<run_id>/manifest.json   # spec, params, provenance, timing
    results/experiments/<id>/<run_id>/result.json     # the experiment's output

``run_id`` = UTC timestamp + params hash, so re-running with the same params
creates a new run (allowing reproducibility checks) and runs sort by time.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kryvanta.errors import NotFoundError
from kryvanta.experiments.registry import Params, all_specs, get
from kryvanta.services.workspace import Workspace, params_hash


def _exp_dir(ws: Workspace, exp_id: str) -> Path:
    return ws.results_dir / "experiments" / exp_id


def run_experiment(ws: Workspace, exp_id: str, overrides: Params | None = None) -> dict[str, Any]:
    try:
        spec = get(exp_id)
    except KeyError:
        raise NotFoundError("Unknown experiment", details={"id": exp_id}) from None
    params = {**spec.defaults, **(overrides or {})}
    started = datetime.now(UTC)
    t0 = time.perf_counter()
    result = spec.fn(ws, params)
    duration = time.perf_counter() - t0
    run_id = f"{started.strftime('%Y%m%dT%H%M%SZ')}-{params_hash(params)[:8]}"
    out = _exp_dir(ws, exp_id) / run_id
    out.mkdir(parents=True, exist_ok=True)
    manifest = {
        "run_id": run_id,
        "experiment": spec.describe(),
        "params": params,
        "provenance": ws.provenance(),
        "started_at": started.isoformat(),
        "duration_s": round(duration, 3),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
    (out / "result.json").write_text(json.dumps(result, indent=2, default=str))
    return {"manifest": manifest, "result": result}


def list_runs(ws: Workspace, exp_id: str) -> list[dict[str, Any]]:
    d = _exp_dir(ws, exp_id)
    if not d.is_dir():
        return []
    runs = []
    for run in sorted(d.iterdir(), reverse=True):
        mf = run / "manifest.json"
        if mf.is_file():
            runs.append(json.loads(mf.read_text()))
    return runs


def load_run(ws: Workspace, exp_id: str, run_id: str) -> dict[str, Any]:
    run = _exp_dir(ws, exp_id) / run_id
    if not (run / "result.json").is_file() or run.parent != _exp_dir(ws, exp_id):
        raise NotFoundError("Unknown run", details={"id": exp_id, "run": run_id})
    return {
        "manifest": json.loads((run / "manifest.json").read_text()),
        "result": json.loads((run / "result.json").read_text()),
    }


def latest_result(ws: Workspace, exp_id: str) -> dict[str, Any] | None:
    runs = list_runs(ws, exp_id)
    return load_run(ws, exp_id, runs[0]["run_id"]) if runs else None


def catalog(ws: Workspace) -> list[dict[str, Any]]:
    out = []
    for spec in all_specs():
        runs = list_runs(ws, spec.id)
        latest = load_run(ws, spec.id, runs[0]["run_id"]) if runs else None
        out.append(
            {
                **spec.describe(),
                "n_runs": len(runs),
                "latest": None
                if latest is None
                else {
                    "run_id": latest["manifest"]["run_id"],
                    "started_at": latest["manifest"]["started_at"],
                    "summary": latest["result"].get("summary"),
                    "conclusion": latest["result"].get("conclusion"),
                },
            }
        )
    return out
