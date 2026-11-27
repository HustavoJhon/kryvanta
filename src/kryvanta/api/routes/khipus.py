"""KH records: listing, detail, knots, patterns, similarity and comparison."""

from __future__ import annotations

import math
from typing import Any, Literal

import numpy as np
import polars as pl
from fastapi import APIRouter, Query

from kryvanta.api.deps import WorkspaceDep
from kryvanta.core import colors, compare, patterns, sequences, values
from kryvanta.core.model import KhipuRecord, records_frame

router = APIRouter(tags=["khipus"])

SortKey = Literal["kh", "n_cords", "n_groups", "value_completeness", "color_completeness"]


def _clean(x: Any) -> Any:
    if isinstance(x, float) and math.isnan(x):
        return None
    return x


def _record_meta(r: KhipuRecord) -> dict[str, Any]:
    return {
        "kh": r.kh,
        "qu": r.qu,
        "partition": r.partition,
        "alias": r.alias,
        "museum": r.museum,
        "provenance": r.provenance,
        "source": r.source,
        "n_cords": r.n,
        "n_groups": len(r.groups),
        "value_completeness": r.value_completeness,
        "color_completeness": r.color_completeness,
        "duplicate_ordinals": r.duplicate_ordinals,
        "ordinal_gaps": r.ordinal_gaps,
        "n_incidents": r.n_incidents,
    }


@router.get("/khipus")
def list_khipus(
    ws: WorkspaceDep,
    q: str | None = None,
    provenance: str | None = None,
    min_cords: int = 0,
    sort: SortKey = "kh",
    order: Literal["asc", "desc"] = "asc",
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    df = records_frame(ws.records)
    if q:
        needle = q.lower()
        df = df.filter(
            pl.any_horizontal(
                pl.col(c).fill_null("").str.to_lowercase().str.contains(needle, literal=True)
                for c in ("kh", "qu", "alias", "provenance", "museum")
            )
        )
    if provenance:
        df = df.filter(pl.col("provenance") == provenance)
    df = df.filter(pl.col("n_cords") >= min_cords)
    df = df.sort(sort, descending=order == "desc", nulls_last=True)
    total = df.height
    return {"total": total, "items": df.slice(offset, limit).to_dicts()}


def _cord_rows(r: KhipuRecord) -> list[dict[str, Any]]:
    sums = values.sum_cord_mask(r.values)
    gsums = values.group_sum_mask(r)
    group_index = {i: gi for gi, g in enumerate(r.groups) for i in g}
    rows = []
    for i, c in enumerate(r.cords):
        parsed = colors.parse_color(c.color) if c.color else None
        rows.append(
            {
                "index": i,
                "uid": c.uid,
                "ordinal": c.ordinal,
                "attach_cm": c.attach_cm,
                "length_cm": c.length_cm,
                "group_index": group_index.get(i),
                "group_ordinal": c.group_ordinal,
                "color": c.color,
                "color_status": c.color_status.value,
                "color_intervals": list(parsed.intervals) if parsed else [],
                "color_codes": list(parsed.base_codes) if parsed else [],
                "is_compound": parsed.is_compound if parsed else False,
                "value": c.value,
                "value_status": c.value_status.value,
                "n_knots": c.n_knots,
                "incidents": list(c.incidents),
                "is_sum_cord": bool(sums[i]),
                "is_group_sum": bool(gsums[i]),
            }
        )
    return rows


@router.get("/khipus/{kh}")
def get_khipu(kh: str, ws: WorkspaceDep) -> dict[str, Any]:
    r = ws.record(kh)
    vp = values.value_profile(r)
    cp = colors.color_profile(r.colors)
    pos = sequences.ordinal_physical_agreement(r)
    gs = sequences.group_structure(r)
    feats = {k: _clean(v) for k, v in compare.features(r).items()}
    return {
        "meta": _record_meta(r),
        "cords": _cord_rows(r),
        "groups": [list(g) for g in r.groups],
        "value_profile": vp.__dict__,
        "color_profile": {**cp.__dict__, "top": [list(t) for t in cp.top]},
        "position": pos.__dict__,
        "group_structure": gs.__dict__,
        "features": feats,
        "feature_docs": compare.FEATURE_DOCS,
    }


@router.get("/khipus/{kh}/knots")
def get_knots(kh: str, ws: WorkspaceDep) -> dict[str, Any]:
    """Observed knots per cord with their cluster positions (cm from the top)."""
    r = ws.record(kh)
    uids = [c.uid for c in r.cords]
    knots = ws.corpus.knots.filter(pl.col("cuerda_uid").is_in(uids))
    clusters = ws.corpus.knot_clusters.select(
        "grupo_nudos_uid", pl.col("inicio_cm").alias("cluster_start_cm"), "fin_cm"
    )
    joined = knots.join(clusters, on="grupo_nudos_uid", how="left").sort(
        "cuerda_uid", "ordinal", nulls_last=True
    )
    by_cord: dict[str, list[dict[str, Any]]] = {}
    for row in joined.to_dicts():
        by_cord.setdefault(row["cuerda_uid"], []).append(
            {
                "type": row["tipo"],
                "value": row["valor_fuente"],
                "turns": row["vueltas"],
                "ordinal": row["ordinal"],
                "cluster": row["grupo_nudos_uid"],
                "cluster_start_cm": row["cluster_start_cm"],
            }
        )
    return {"kh": kh, "knots": {uid: by_cord.get(uid, []) for uid in uids}}


@router.get("/khipus/{kh}/patterns")
def get_patterns(kh: str, ws: WorkspaceDep) -> dict[str, Any]:
    r = ws.record(kh)
    motifs = patterns.repeated_motifs(r.colors)
    period = colors.best_period(r.colors)
    reps = patterns.repeated_groups(r)
    sr = values.sum_relations(r)
    return {
        "motifs": [
            {"motif": list(m.motif), "count": m.count, "starts": list(m.starts)}
            for m in motifs[:30]
        ],
        "period": None if period is None else period.__dict__,
        "repeated_groups": [x.__dict__ for x in reps],
        "sum_cords": list(sr.sum_cord_indices),
        "group_sum_cords": list(sr.group_sum_indices),
        "note": "Patrones descriptivos sin prueba de significación; ver experimentos E02 y E04.",
    }


def _similarity(s: compare.Similarity) -> dict[str, Any]:
    return {
        "a": s.a,
        "b": s.b,
        "combined": s.combined,
        "components": s.components,
        "weights": s.weights,
        "notes": s.notes,
    }


@router.get("/khipus/{kh}/similar")
def similar(kh: str, ws: WorkspaceDep, k: int = Query(10, ge=1, le=50)) -> dict[str, Any]:
    r = ws.record(kh)
    sims = compare.nearest(r, ws.records, ws.features, k=k)
    return {
        "kh": kh,
        "items": [{**_similarity(s), "meta": _record_meta(ws.records[s.b])} for s in sims],
    }


@router.get("/compare")
def compare_records(a: str, b: str, ws: WorkspaceDep) -> dict[str, Any]:
    ra, rb = ws.record(a), ws.record(b)
    s = compare.similarity(ra, rb, ws.features)
    va = {int(x) for x in ra.values[~np.isnan(ra.values)]}
    vb = {int(x) for x in rb.values[~np.isnan(rb.values)]}
    fa = {k: _clean(v) for k, v in compare.features(ra).items()}
    fb = {k: _clean(v) for k, v in compare.features(rb).items()}
    return {
        "similarity": _similarity(s),
        "a": {"meta": _record_meta(ra), "features": fa, "cords": _cord_rows(ra)},
        "b": {"meta": _record_meta(rb), "features": fb, "cords": _cord_rows(rb)},
        "shared_values": sorted(va & vb),
        "feature_docs": compare.FEATURE_DOCS,
    }


@router.get("/patterns/motifs")
def corpus_motifs(
    ws: WorkspaceDep, n: int = Query(3, ge=2, le=6), top: int = Query(40, ge=1, le=200)
) -> dict[str, Any]:
    rows = ws.cached(
        "motifs",
        {"n": n, "top": top},
        lambda: [
            {"motif": list(m), "n_records": nr, "occurrences": occ}
            for m, nr, occ in patterns.corpus_motifs(list(ws.records.values()), n, top)
        ],
    )
    return {"n": n, "items": rows, "n_records": len(ws.records)}


@router.get("/features")
def feature_table(ws: WorkspaceDep) -> dict[str, Any]:
    fm = ws.features
    return {
        "features": list(compare.FEATURES),
        "docs": compare.FEATURE_DOCS,
        "rows": [
            {"kh": kh, **{f: _clean(float(x)) for f, x in zip(compare.FEATURES, row, strict=True)}}
            for kh, row in zip(fm.keys, fm.raw, strict=True)
        ],
    }
