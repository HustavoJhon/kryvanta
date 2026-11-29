"""Tools the assistant may call. They only read the system's own data and results.

Every tool returns JSON whose top-level keys say what *kind* of evidence it is:

* ``observed``  — values copied from the source dataset.
* ``derived``   — deterministic computations over observed data (no inference).
* ``statistical`` — tests against null models (p/q-values, effect sizes).
* ``model``     — outputs that depend on a hypothetical reference model.
* ``caveats``   — data limitations the answer must mention.

The assistant must ground every claim in these outputs.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
from pydantic import BaseModel, Field, ValidationError

from kryvanta.core import colors, compare, values
from kryvanta.core.model import KhipuRecord, records_frame
from kryvanta.core.ranking import DISCLAIMER
from kryvanta.errors import KryvantaError
from kryvanta.experiments.registry import all_specs
from kryvanta.experiments.runner import latest_result
from kryvanta.services.workspace import Workspace

MAX_CORDS_IN_TOOL = 80


def _meta(r: KhipuRecord) -> dict[str, Any]:
    return {
        "kh": r.kh,
        "qu": r.qu,
        "alias": r.alias,
        "provenance": r.provenance,
        "museum": r.museum,
        "n_cords": r.n,
        "n_groups": len(r.groups),
    }


def _caveats(r: KhipuRecord) -> list[str]:
    out = [
        f"Completitud de valores {r.value_completeness:.0%}; "
        "los valores ausentes son NULL, no cero.",
        f"Completitud de color {r.color_completeness:.0%}.",
    ]
    if r.duplicate_ordinals:
        out.append(f"{r.duplicate_ordinals} ordinales repetidos.")
    if r.ordinal_gaps:
        out.append(f"{r.ordinal_gaps} huecos de ordinal.")
    if r.n_incidents:
        out.append(f"{r.n_incidents} cuerdas con incidencias técnicas.")
    return out


# ---- argument models ------------------------------------------------------


class NoArgs(BaseModel):
    pass


class SearchArgs(BaseModel):
    query: str | None = Field(None, description="Texto en KH, QU, alias, procedencia o museo")
    provenance: str | None = Field(None, description="Procedencia exacta")
    min_cords: int = Field(0, ge=0)
    limit: int = Field(15, ge=1, le=50)


class KhArgs(BaseModel):
    kh: str = Field(description="Código KH, p. ej. KH0002")


class SimilarArgs(BaseModel):
    kh: str
    k: int = Field(5, ge=1, le=20)


class CompareArgs(BaseModel):
    a: str
    b: str


class RankingArgs(BaseModel):
    top: int = Field(10, ge=1, le=50)


class ExperimentArgs(BaseModel):
    experiment_id: str = Field(description="Id del experimento, p. ej. E02_sum_relations")
    top_records: int = Field(10, ge=0, le=50)


# ---- implementations ------------------------------------------------------


def corpus_summary(ws: Workspace, _: NoArgs) -> dict[str, Any]:
    c = ws.corpus
    return {
        "observed": {
            **c.summary,
            "kh_records": len(ws.records),
            "dataset_version": c.metadata.get("version"),
            "source": c.metadata.get("fuente_publica"),
        },
        "caveats": [
            "Sólo cuerdas colgantes de nivel 1; no incluye subsidiarias.",
            "Las 600 unidades QU no equivalen a 600 casos completos.",
        ],
    }


def search_khipus(ws: Workspace, a: SearchArgs) -> dict[str, Any]:
    df = records_frame(ws.records)
    rows = df.to_dicts()
    if a.query:
        q = a.query.lower()
        rows = [
            r
            for r in rows
            if any(
                q in str(r.get(k) or "").lower()
                for k in ("kh", "qu", "alias", "provenance", "museum")
            )
        ]
    if a.provenance:
        rows = [r for r in rows if r["provenance"] == a.provenance]
    rows = [r for r in rows if r["n_cords"] >= a.min_cords]
    return {"observed": {"total": len(rows), "items": rows[: a.limit]}}


def get_khipu(ws: Workspace, a: KhArgs) -> dict[str, Any]:
    r = ws.record(a.kh)
    vp = values.value_profile(r)
    cp = colors.color_profile(r.colors)
    sums = values.sum_cord_mask(r.values)
    cords = [
        {
            "i": i,
            "ordinal": c.ordinal,
            "attach_cm": c.attach_cm,
            "group": c.group_ordinal,
            "color": c.color,
            "value": c.value,
            "value_status": c.value_status.value,
        }
        for i, c in enumerate(r.cords[:MAX_CORDS_IN_TOOL])
    ]
    feats = {k: (None if np.isnan(v) else round(v, 4)) for k, v in compare.features(r).items()}
    return {
        "observed": {
            "meta": _meta(r),
            "cords": cords,
            "cords_truncated": r.n > MAX_CORDS_IN_TOOL,
        },
        "derived": {
            "value_profile": vp.__dict__,
            "color_profile": {**cp.__dict__, "top": [list(t) for t in cp.top]},
            "adjacent_sum_cords": [int(i) for i in np.flatnonzero(sums)],
            "features": feats,
            "feature_docs": compare.FEATURE_DOCS,
        },
        "caveats": [
            *_caveats(r),
            "Las cuerdas suma listadas son coincidencias aritméticas sin prueba de significación.",
        ],
    }


def find_similar(ws: Workspace, a: SimilarArgs) -> dict[str, Any]:
    r = ws.record(a.kh)
    sims = compare.nearest(r, ws.records, ws.features, k=a.k)
    return {
        "derived": {
            "target": _meta(r),
            "similar": [
                {
                    "meta": _meta(ws.records[s.b]),
                    "combined": s.combined,
                    "components": s.components,
                    "notes": s.notes,
                }
                for s in sims
            ],
            "method": "Similitud estructural por componentes (ver docs/METHODOLOGY.md).",
        },
        "caveats": ["La similitud estructural no implica relación histórica ni contenido común."],
    }


def compare_khipus(ws: Workspace, a: CompareArgs) -> dict[str, Any]:
    ra, rb = ws.record(a.a), ws.record(a.b)
    s = compare.similarity(ra, rb, ws.features)
    va = {int(x) for x in ra.values[~np.isnan(ra.values)]}
    vb = {int(x) for x in rb.values[~np.isnan(rb.values)]}
    fa, fb = compare.features(ra), compare.features(rb)
    return {
        "observed": {"a": _meta(ra), "b": _meta(rb), "shared_values": sorted(va & vb)[:50]},
        "derived": {
            "similarity": {
                "combined": s.combined,
                "components": s.components,
                "weights": s.weights,
            },
            "features": {
                f: {
                    "a": None if np.isnan(fa[f]) else fa[f],
                    "b": None if np.isnan(fb[f]) else fb[f],
                }
                for f in compare.FEATURES
            },
            "notes": s.notes,
        },
        "caveats": [*_caveats(ra), *_caveats(rb)],
    }


VERDICT_KEYS = (
    "verdict",
    "decoy_null_significant_q05",
    "matched_null_significant_q05",
    "size_null_significant_q05",
    "best_record_official_values",
    "best_record_decoy_values_mean",
    "best_record_max_statistic_p",
)


def _recorded_verdict(ws: Workspace) -> dict[str, Any] | None:
    """Specificity verdict as recorded by the latest E07 run (never recomputed here)."""
    latest = latest_result(ws, "E07_huanuco_ranking")
    if latest is None:
        return None
    summary = latest["result"].get("summary") or {}
    return {
        "run_id": latest["manifest"]["run_id"],
        **{k: summary.get(k) for k in VERDICT_KEYS if k in summary},
    }


def get_ranking(ws: Workspace, a: RankingArgs) -> dict[str, Any]:
    res = ws.ranking_or_start()
    verdict = _recorded_verdict(ws)
    return {
        "statistical": {"specificity_verdict_E07": verdict}
        if verdict
        else {"specificity_verdict_E07": "E07 sin ejecutar"},
        "model": {
            "model_id": res.model_id,
            "status": res.model_status,
            "top": [
                {
                    "rank": c.rank,
                    "kh": c.kh,
                    "alias": c.alias,
                    "adjusted": c.adjusted,
                    "coverage": c.coverage,
                }
                for c in res.candidates[: a.top]
            ],
            "n_eligible": len(res.candidates),
        },
        "caveats": [
            DISCLAIMER,
            "Valores de los bloques: bases oficiales. Proximidad y pesos: interpretación.",
            "El orden del ranking no indica candidatos confirmados; ver specificity_verdict_E07.",
        ],
    }


def explain_candidate(ws: Workspace, a: KhArgs) -> dict[str, Any]:
    res = ws.ranking_or_start()
    for c in res.candidates:
        if c.kh == a.kh:
            return {
                "model": {
                    "rank": c.rank,
                    "of": len(res.candidates),
                    "score": c.score,
                    "coverage": c.coverage,
                    "adjusted": c.adjusted,
                    "percentile": c.percentile,
                    "explanation": c.explanation,
                },
                "statistical": [
                    {"id": x.id, "p_value": x.p_value, "q_value": x.q_value}
                    for x in c.components
                    if x.p_value is not None
                ],
                "caveats": [DISCLAIMER, *c.caveats],
            }
    for i in res.ineligible:
        if i.kh == a.kh:
            return {"model": {"eligible": False, "reasons": i.reasons}, "caveats": [DISCLAIMER]}
    raise KryvantaError(f"{a.kh} no está en el ranking")


def list_experiments(ws: Workspace, _: NoArgs) -> dict[str, Any]:
    items = []
    for spec in all_specs():
        latest = latest_result(ws, spec.id)
        items.append(
            {
                "id": spec.id,
                "title": spec.title,
                "question": spec.question,
                "has_results": latest is not None,
                "conclusion": latest["result"].get("conclusion") if latest else None,
            }
        )
    return {"statistical": items}


def get_experiment(ws: Workspace, a: ExperimentArgs) -> dict[str, Any]:
    spec = next((s for s in all_specs() if s.id == a.experiment_id), None)
    if spec is None:
        raise KryvantaError(f"Experimento desconocido: {a.experiment_id}")
    latest = latest_result(ws, spec.id)
    if latest is None:
        return {
            "statistical": {"spec": spec.describe(), "result": None},
            "caveats": ["Sin ejecuciones."],
        }
    res = latest["result"]
    return {
        "statistical": {
            "spec": spec.describe(),
            "run_id": latest["manifest"]["run_id"],
            "params": latest["manifest"]["params"],
            "summary": res.get("summary"),
            "conclusion": res.get("conclusion"),
            "records": (res.get("records") or [])[: a.top_records],
        },
        "caveats": [
            "Significación estadística frente a un modelo nulo no equivale a significado cultural."
        ],
    }


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args: type[BaseModel]
    fn: Callable[[Workspace, Any], dict[str, Any]]

    def schema(self) -> dict[str, Any]:
        s = self.args.model_json_schema()
        return {
            "type": "object",
            "properties": s.get("properties", {}),
            "required": s.get("required", []),
            "additionalProperties": False,
        }


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            "corpus_summary",
            "Resumen del corpus: conteos, versión y fuente.",
            NoArgs,
            corpus_summary,
        ),
        Tool(
            "search_khipus",
            "Busca registros KH por texto, procedencia o tamaño mínimo.",
            SearchArgs,
            search_khipus,
        ),
        Tool(
            "get_khipu",
            "Datos observados (cuerdas, colores, valores) y perfiles derivados de un registro KH.",
            KhArgs,
            get_khipu,
        ),
        Tool(
            "find_similar",
            "Registros estructuralmente más similares a uno dado.",
            SimilarArgs,
            find_similar,
        ),
        Tool(
            "compare_khipus", "Compara dos registros KH rasgo a rasgo.", CompareArgs, compare_khipus
        ),
        Tool(
            "get_ranking",
            "Ranking de compatibilidad con el modelo hipotético de Huánuco.",
            RankingArgs,
            get_ranking,
        ),
        Tool(
            "explain_candidate",
            "Explica por qué un registro ocupa su posición en el ranking (componentes, p, q).",
            KhArgs,
            explain_candidate,
        ),
        Tool(
            "list_experiments",
            "Lista los experimentos y su última conclusión.",
            NoArgs,
            list_experiments,
        ),
        Tool(
            "get_experiment",
            "Resumen, parámetros y principales registros del último run de un experimento.",
            ExperimentArgs,
            get_experiment,
        ),
    )
}


def run_tool(ws: Workspace, name: str, raw_args: dict[str, Any]) -> tuple[str, bool]:
    """Execute a tool. Returns (JSON text, is_error). Errors are reported, never raised."""
    tool = TOOLS.get(name)
    if tool is None:
        return json.dumps({"error": f"Herramienta desconocida: {name}"}), True
    try:
        args = tool.args.model_validate(raw_args or {})
        out = tool.fn(ws, args)
    except ValidationError as exc:
        return json.dumps(
            {"error": "Argumentos inválidos", "details": exc.errors()}, default=str
        ), True
    except KryvantaError as exc:
        return json.dumps({"error": exc.message, "details": exc.details}, default=str), True
    return json.dumps(out, ensure_ascii=False, default=str), False
