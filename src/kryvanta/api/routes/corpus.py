"""Corpus overview, validation and color catalog."""

from __future__ import annotations

from collections import Counter
from typing import Any

from fastapi import APIRouter

from kryvanta.api.deps import WorkspaceDep
from kryvanta.ingest.validate import summarize, validate_corpus

router = APIRouter(prefix="/corpus", tags=["corpus"])


@router.get("/summary")
def summary(ws: WorkspaceDep) -> dict[str, Any]:
    c = ws.corpus
    checks = ws.cached("validation", {}, lambda: [x.to_dict() for x in validate_corpus(c)])
    status = Counter(ch["status"] for ch in checks)
    recs = list(ws.records.values())
    prov = Counter(r.provenance or "desconocida" for r in recs)
    return {
        "counts": {**c.summary, "kh_records": len(recs)},
        "metadata": {
            k: c.metadata.get(k)
            for k in ("version", "version_okr", "fuente_publica", "autor_mediciones", "curaduria")
        },
        "license": c.metadata.get("licencia_original"),
        "validation": {"pass": status["pass"], "warn": status["warn"], "fail": status["fail"]},
        "color_status": dict(Counter(c.cords["estado_color"].to_list())),
        "value_status": dict(Counter(c.cords["estado_valor"].to_list())),
        "top_provenance": prov.most_common(12),
        "provenance": ws.provenance(),
    }


@router.get("/validation")
def validation(ws: WorkspaceDep) -> dict[str, Any]:
    checks = validate_corpus(ws.corpus)
    return {"summary": summarize(checks), "checks": [c.to_dict() for c in checks]}


@router.get("/colors")
def color_catalog(ws: WorkspaceDep) -> dict[str, Any]:
    """Source catalog codes with RGB (0-1). Codes absent here have no RGB in the source."""
    rows = ws.corpus.color_catalog.to_dicts()
    return {
        "catalog": {
            r["codigo"]: {"description": r["descripcion"], "rgb": [r["r"], r["g"], r["b"]]}
            for r in rows
        }
    }
