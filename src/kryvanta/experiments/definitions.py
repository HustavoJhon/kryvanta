"""Experiment definitions. See docs/EXPERIMENTS.md for methodology and results."""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np
from scipy import stats as sps
from scipy.spatial.distance import pdist, squareform

from kryvanta.core import compare, patterns, sequences
from kryvanta.core.model import KhipuRecord
from kryvanta.core.patterns import count_color_repeats, permute_within_groups
from kryvanta.core.reference import load_model, relation_located
from kryvanta.core.sequences import lag1_log
from kryvanta.core.specificity import (
    generate_decoys,
    max_statistic_p,
    present_values,
    specificity,
)
from kryvanta.core.stats import (
    adaptive_monte_carlo,
    assert_no_group_leak,
    benjamini_hochberg,
    benjamini_yekutieli,
    empirical_p,
    group_kfold,
    monte_carlo,
    null_test,
)
from kryvanta.core.values import permute_values, sum_cord_mask
from kryvanta.experiments.registry import Params, Result, experiment
from kryvanta.ingest.validate import summarize, validate_corpus
from kryvanta.services.workspace import Workspace


def _fmt_num(x: float | None, digits: int = 2) -> str:
    return "n/d" if x is None or np.isnan(x) else f"{x:.{digits}f}"


def _nan(x: float | None) -> float:
    return float("nan") if x is None else x


def _none(x: float) -> float | None:
    """NaN -> None so results stay valid JSON (NaN is not JSON)."""
    return None if x != x else x


def _fdr_rows(rows: list[dict[str, Any]], alpha: float) -> dict[str, Any]:
    """BH q-values (independence/PRDS) plus BY q-values (any dependence)."""
    ps = [r["p_value"] for r in rows]
    for r, q, qby in zip(rows, benjamini_hochberg(ps), benjamini_yekutieli(ps), strict=True):
        r["q_value"] = q
        r["q_value_by"] = qby
    n = len(rows)
    return {
        "n_tested": n,
        "n_p_below_alpha": sum(r["p_value"] < alpha for r in rows),
        "expected_false_positives_at_alpha": round(alpha * n, 2),
        "n_q_below_alpha": sum(r["q_value"] < alpha for r in rows),
        "n_q_by_below_alpha": sum(r["q_value_by"] < alpha for r in rows),
        "alpha": alpha,
    }


def _sum_tests(
    records: list[KhipuRecord], params: Params, seed: int, permute_first: bool = False
) -> tuple[list[dict[str, Any]], int, np.ndarray]:
    """Per-record sum-cord tests (E02). ``permute_first`` makes H0 true (E09)."""
    b = int(params["n_resamples"])
    rows: list[dict[str, Any]] = []
    null_total = np.zeros(b)
    obs_total = 0

    def stat(vals: np.ndarray) -> float:
        return float(
            sum_cord_mask(vals, params["max_window"], params["min_target"], params["mode"]).sum()
        )

    for i, r in enumerate(records):
        v = r.values
        if permute_first:
            v = permute_values(v, np.random.default_rng(10_000_000 + seed * 1000 + i))
        targets = int((~np.isnan(v) & (v >= params["min_target"])).sum())
        if targets < params["min_targets"]:
            continue
        obs = stat(v)

        def draw(g: np.random.Generator, v: np.ndarray = v) -> float:
            return stat(permute_values(v, g))

        null = monte_carlo(draw, b, seed + i)
        obs_total += int(obs)
        null_total += null  # corpus-level null uses stage-1 draws (equal B per record)
        t = null_test(obs, null, "greater")
        refined = False
        if t.p_value <= params["refine_below"]:
            # Fresh, independent draws (different seed): see stats.adaptive_monte_carlo.
            second = monte_carlo(draw, params["refine_resamples"], seed + i + 1_000_003)
            t, refined = null_test(obs, second, "greater"), True
        rows.append(
            {
                "kh": r.kh,
                "partition": r.partition,
                "n_targets": targets,
                "observed": int(obs),
                "null_mean": t.null_mean,
                "p_value": t.p_value,
                "n_resamples": t.n_resamples,
                "refined": refined,
            }
        )
    return rows, obs_total, null_total


# ---------------------------------------------------------------------------
@experiment(
    id="E01_data_quality",
    title="Calidad y completitud de los datos",
    question="¿Se cumplen las garantías documentadas del dataset y cuánta información es utilizable?",
    hypothesis="Descriptivo: no se contrasta ninguna hipótesis.",
    null_model="No aplica.",
    tags=("datos",),
)
def data_quality(ws: Workspace, params: Params) -> Result:
    checks = validate_corpus(ws.corpus)
    recs = list(ws.records.values())
    vc = np.array([r.value_completeness for r in recs])
    cc = np.array([r.color_completeness for r in recs])
    return {
        "summary": {
            **summarize(checks),
            "records": len(recs),
            "median_value_completeness": float(np.median(vc)),
            "median_color_completeness": float(np.median(cc)),
            "records_value_completeness_ge_50": int((vc >= 0.5).sum()),
        },
        "checks": [c.to_dict() for c in checks],
        "value_completeness_histogram": np.histogram(vc, bins=10, range=(0, 1))[0].tolist(),
        "color_completeness_histogram": np.histogram(cc, bins=10, range=(0, 1))[0].tolist(),
        "conclusion": "Todas las invariantes documentadas se verifican"
        if summarize(checks)["fail"] == 0
        else "Hay invariantes documentadas que no se cumplen; revisar 'checks'.",
    }


# ---------------------------------------------------------------------------
@experiment(
    id="E02_sum_relations",
    title="Cuerdas suma frente a un modelo nulo",
    question="¿Aparecen cuerdas cuyo valor es la suma de un bloque contiguo vecino más a menudo que por azar?",
    hypothesis="H1: el número de cuerdas suma supera al esperado si el orden de los valores fuese aleatorio.",
    null_model="Permutación de los valores presentes dentro de cada registro (huecos fijos).",
    defaults={
        "n_resamples": 199,
        "seed": 0,
        "max_window": 12,
        "min_target": 10,
        "mode": "adjacent",
        "min_targets": 5,
        "alpha": 0.05,
        "refine_below": 0.02,
        "refine_resamples": 9999,
    },
    tags=("valores", "estructura"),
)
def sum_relations_exp(ws: Workspace, params: Params) -> Result:
    rows, obs_total, null_total = _sum_tests(list(ws.records.values()), params, params["seed"])
    fdr = _fdr_rows(rows, params["alpha"])
    corpus = null_test(float(obs_total), null_total, "greater")
    floor = 1 / (int(params["n_resamples"]) + 1)
    rows.sort(key=lambda x: x["p_value"])
    return {
        "summary": {
            **fdr,
            "observed_total_sum_cords": obs_total,
            "null_total_mean": corpus.null_mean,
            "null_total_sd": corpus.null_sd,
            "corpus_z": corpus.z,
            "corpus_p_value": corpus.p_value,
            "corpus_p_at_resolution_floor": corpus.p_value <= floor + 1e-12,
            "corpus_ratio_observed_to_null": (obs_total / corpus.null_mean)
            if corpus.null_mean
            else None,
        },
        "records": rows,
        "conclusion": (
            f"Corpus: {obs_total} cuerdas suma frente a {corpus.null_mean:.1f} ± {corpus.null_sd:.1f} "
            f"esperadas (z = {_fmt_num(corpus.z, 1)}; p {'≤' if corpus.p_value <= floor + 1e-12 else '='} "
            f"{corpus.p_value:.3f}, límite de resolución con B = {params['n_resamples']}). "
            f"{fdr['n_q_below_alpha']} de {fdr['n_tested']} registros con q_BH < {params['alpha']} "
            f"({fdr['n_q_by_below_alpha']} con BY, válido bajo dependencia)."
        ),
    }


# ---------------------------------------------------------------------------
@experiment(
    id="E03_value_autocorrelation",
    title="Dependencia secuencial de los valores",
    question="¿Los valores vecinos se parecen más (o menos) de lo esperable si el orden fuese aleatorio?",
    hypothesis="H1: la correlación lag-1 de log10(valor) difiere de cero.",
    null_model="Permutación de valores dentro del registro; prueba bilateral.",
    defaults={
        "n_resamples": 199,
        "seed": 0,
        "min_pairs": 10,
        "alpha": 0.05,
        "refine_below": 0.02,
        "refine_resamples": 9999,
    },
    tags=("secuencias",),
)
def autocorrelation_exp(ws: Workspace, params: Params) -> Result:
    rows: list[dict[str, Any]] = []
    for i, r in enumerate(ws.records.values()):
        ac = sequences.value_autocorrelation(r)
        if ac.r is None or ac.n_pairs < params["min_pairs"]:
            continue

        def draw_ac(g: np.random.Generator, v: np.ndarray = r.values) -> float:
            val = lag1_log(permute_values(v, g))
            return 0.0 if np.isnan(val) else val

        ad = adaptive_monte_carlo(
            ac.r,
            draw_ac,
            params["n_resamples"],
            params["seed"] + i,
            "two-sided",
            params["refine_below"],
            params["refine_resamples"],
        )
        rows.append(
            {
                "kh": r.kh,
                "n_pairs": ac.n_pairs,
                "r": ac.r,
                "p_value": ad.test.p_value,
                "n_resamples": ad.test.n_resamples,
                "refined": ad.refined,
            }
        )
    fdr = _fdr_rows(rows, params["alpha"])
    sig = [x for x in rows if x["q_value"] < params["alpha"]]
    return {
        "summary": {
            **fdr,
            "median_r": float(np.median([x["r"] for x in rows])) if rows else None,
            "significant_positive": sum(x["r"] > 0 for x in sig),
            "significant_negative": sum(x["r"] < 0 for x in sig),
        },
        "records": sorted(rows, key=lambda x: x["p_value"]),
        "conclusion": (
            f"{len(sig)} de {len(rows)} registros muestran dependencia secuencial tras FDR; "
            f"{sum(x['r'] > 0 for x in sig)} positiva y {sum(x['r'] < 0 for x in sig)} negativa."
        ),
    }


# ---------------------------------------------------------------------------
@experiment(
    id="E04_group_color_repeats",
    title="Grupos con secuencias de color repetidas",
    question="¿Se repite el ORDEN de colores entre grupos más de lo que explica su composición?",
    hypothesis="H1: hay más pares de grupos multicolores con secuencia idéntica que si el orden dentro de cada grupo fuese aleatorio.",
    null_model="Permutación de colores dentro de cada grupo (conserva la composición de cada grupo); los grupos de un solo color se excluyen del recuento.",
    defaults={
        "n_resamples": 199,
        "seed": 0,
        "min_groups": 3,
        "alpha": 0.05,
        "refine_below": 0.02,
        "refine_resamples": 9999,
    },
    tags=("color", "estructura"),
)
def group_repeats_exp(ws: Workspace, params: Params) -> Result:
    rows: list[dict[str, Any]] = []
    for i, r in enumerate(ws.records.values()):
        if len(r.groups) < params["min_groups"] or r.color_completeness == 0:
            continue
        observed = float(count_color_repeats(r, r.colors, exclude_uniform=True))

        def draw_rep(g: np.random.Generator, r: KhipuRecord = r) -> float:
            return float(
                count_color_repeats(r, permute_within_groups(r, r.colors, g), exclude_uniform=True)
            )

        ad = adaptive_monte_carlo(
            observed,
            draw_rep,
            params["n_resamples"],
            params["seed"] + i,
            "greater",
            params["refine_below"],
            params["refine_resamples"],
        )
        t = ad.test
        # Records with no possible repeat keep p = 1 and stay in the FDR family
        # (dropping them after testing would be a selection on the outcome).
        rows.append(
            {
                "kh": r.kh,
                "n_groups": len(r.groups),
                "observed_pairs": int(t.observed),
                "null_mean": t.null_mean,
                "p_value": t.p_value,
                "n_resamples": t.n_resamples,
                "refined": ad.refined,
            }
        )
    fdr = _fdr_rows(rows, params["alpha"])
    with_pairs = sum(1 for x in rows if x["observed_pairs"] > 0)
    return {
        "summary": {**fdr, "records_with_any_multicolor_repeat": with_pairs},
        "records": sorted(rows, key=lambda x: x["p_value"]),
        "conclusion": (
            f"{with_pairs} de {fdr['n_tested']} registros tienen algún par de grupos multicolores con "
            f"la misma secuencia; en {fdr['n_q_below_alpha']} el orden se repite más de lo que explica "
            f"la composición de los grupos (q_BH < {params['alpha']}; {fdr['n_q_by_below_alpha']} con BY)."
        ),
    }


# ---------------------------------------------------------------------------
def _eta_squared(logv: np.ndarray, labels: list[str]) -> float:
    groups: dict[str, list[float]] = {}
    for x, lab in zip(logv, labels, strict=True):
        groups.setdefault(lab, []).append(float(x))
    grand = float(np.mean(logv))
    ss_between = sum(len(g) * (np.mean(g) - grand) ** 2 for g in groups.values())
    ss_total = float(((logv - grand) ** 2).sum())
    return float(ss_between / ss_total) if ss_total > 0 else 0.0


@experiment(
    id="E05_color_value_association",
    title="Asociación entre color y magnitud del valor",
    question="Dentro de un registro, ¿el color de la cuerda se asocia con la magnitud de su valor?",
    hypothesis="H1: η² de log10(valor) por símbolo de color supera al nulo.",
    null_model="Permutación restringida de colores dentro de cada grupo validado (las cuerdas sin grupo forman un bloque), para no confundir asociación con estructura por grupos. También se informa el nulo global.",
    defaults={
        "n_resamples": 199,
        "seed": 0,
        "min_per_color": 3,
        "alpha": 0.05,
        "refine_below": 0.02,
        "refine_resamples": 9999,
    },
    tags=("color", "valores"),
)
def color_value_exp(ws: Workspace, params: Params) -> Result:
    rows: list[dict[str, Any]] = []
    for i, r in enumerate(ws.records.values()):
        idx = [j for j, c in enumerate(r.cords) if c.has_value and c.has_color]
        labels = [r.colors[j] or "" for j in idx]
        counts = Counter(labels)
        keep = [k for k, lab in enumerate(labels) if counts[lab] >= params["min_per_color"]]
        labels = [labels[k] for k in keep]
        if len(set(labels)) < 2:
            continue
        cord_idx = [idx[k] for k in keep]
        logv = np.log10(r.values[cord_idx])
        obs = _eta_squared(logv, labels)
        group_of = {c: gi for gi, grp in enumerate(r.groups) for c in grp}
        blocks: dict[int, list[int]] = {}
        for pos, c in enumerate(cord_idx):
            blocks.setdefault(group_of.get(c, -1), []).append(pos)

        def draw_within(
            g: np.random.Generator,
            logv: np.ndarray = logv,
            labels: list[str] = labels,
            blocks: dict[int, list[int]] = blocks,
        ) -> float:
            perm = list(labels)
            for members in blocks.values():
                shuffled = [labels[members[k]] for k in g.permutation(len(members))]
                for m, lab in zip(members, shuffled, strict=True):
                    perm[m] = lab
            return _eta_squared(logv, perm)

        def draw_global(
            g: np.random.Generator, logv: np.ndarray = logv, labels: list[str] = labels
        ) -> float:
            return _eta_squared(logv, [labels[k] for k in g.permutation(len(labels))])

        ad = adaptive_monte_carlo(
            obs,
            draw_within,
            params["n_resamples"],
            params["seed"] + i,
            "greater",
            params["refine_below"],
            params["refine_resamples"],
        )
        glob = adaptive_monte_carlo(
            obs, draw_global, params["n_resamples"], params["seed"] + i, "greater", 0.0, 0
        )
        rows.append(
            {
                "kh": r.kh,
                "n": len(labels),
                "n_colors": len(set(labels)),
                "eta2": obs,
                "null_mean": ad.test.null_mean,
                "p_value": ad.test.p_value,
                "p_value_global_null": glob.test.p_value,
                "n_resamples": ad.test.n_resamples,
                "refined": ad.refined,
            }
        )
    fdr = _fdr_rows(rows, params["alpha"])
    global_q = benjamini_hochberg([x["p_value_global_null"] for x in rows])
    n_global = sum(q < params["alpha"] for q in global_q)
    return {
        "summary": {
            **fdr,
            "n_q_below_alpha_global_null": n_global,
            "median_eta2": float(np.median([x["eta2"] for x in rows])) if rows else None,
        },
        "records": sorted(rows, key=lambda x: x["p_value"]),
        "conclusion": (
            f"Con el nulo restringido a cada grupo, {fdr['n_q_below_alpha']} de {fdr['n_tested']} registros "
            f"asocian color y magnitud (q_BH < {params['alpha']}); con el nulo global serían {n_global}. "
            "La diferencia es la parte explicada por la organización en grupos. Asociación no implica significado."
        ),
    }


def _spearman(a: np.ndarray, b: np.ndarray) -> float | None:
    if a.size < 3 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return None
    return float(sps.spearmanr(a, b).statistic)


def _nanmedian_cols(rows: np.ndarray) -> np.ndarray:
    """Column medians ignoring NaN; all-NaN columns give NaN without warnings."""
    out = np.full(rows.shape[1], np.nan)
    for j in range(rows.shape[1]):
        col = rows[:, j][~np.isnan(rows[:, j])]
        if col.size:
            out[j] = float(np.median(col))
    return out


def _silhouette(dist: np.ndarray, lbl: np.ndarray) -> float:
    s = []
    for i in range(len(lbl)):
        same = lbl == lbl[i]
        same[i] = False
        if not same.any():
            continue
        others = [k for k in set(lbl.tolist()) if k != lbl[i]]
        if not others:
            continue
        a = dist[i, same].mean()
        b = min(dist[i, lbl == k].mean() for k in others)
        s.append((b - a) / max(a, b))
    return float(np.mean(s)) if s else 0.0


# ---------------------------------------------------------------------------
@experiment(
    id="E06_structural_clusters",
    title="Agrupación de registros por estructura",
    question="¿Existen familias de registros con perfiles estructurales similares?",
    hypothesis="Exploratorio: describe agrupaciones; no contrasta hipótesis.",
    null_model="Silueta frente a datos con cada rasgo barajado de forma independiente (destruye la estructura conjunta) y reagrupados con el mismo método.",
    defaults={"n_clusters": 6, "min_cords": 10, "n_resamples": 99, "seed": 0},
    tags=("comparación", "exploratorio"),
)
def clusters_exp(ws: Workspace, params: Params) -> Result:
    recs = [r for r in ws.records.values() if r.n >= params["min_cords"]]
    fm = compare.feature_matrix(recs)
    labels = patterns.cluster_labels(fm.standardized, params["n_clusters"])
    dist = squareform(pdist(fm.standardized))
    lab = np.array(labels)

    def silhouette(lbl: np.ndarray) -> float:
        return _silhouette(dist, lbl)

    obs = silhouette(lab)

    def draw_null(g: np.random.Generator) -> float:
        z = fm.standardized.copy()
        for j in range(z.shape[1]):
            z[:, j] = z[g.permutation(z.shape[0]), j]
        lab_b = np.array(patterns.cluster_labels(z, params["n_clusters"]))
        d_b = squareform(pdist(z))
        return _silhouette(d_b, lab_b)

    null = monte_carlo(draw_null, params["n_resamples"], params["seed"])
    clusters: list[dict[str, Any]] = []
    for k in sorted(set(labels)):
        members = [r for r, lk in zip(recs, labels, strict=True) if lk == k]
        rows = fm.raw[lab == k]
        prov = Counter(m.provenance or "desconocida" for m in members).most_common(3)
        clusters.append(
            {
                "cluster": k,
                "size": len(members),
                "members": [m.kh for m in members],
                "median_features": {
                    f: (None if np.isnan(x) else float(x))
                    for f, x in zip(compare.FEATURES, _nanmedian_cols(rows), strict=True)
                },
                "top_provenance": prov,
            }
        )
    return {
        "summary": {
            "n_records": len(recs),
            "n_clusters": len(clusters),
            "silhouette": obs,
            "silhouette_null_mean": float(null.mean()),
            "silhouette_p_value": empirical_p(obs, null, "greater"),
            "sizes": [c["size"] for c in clusters],
            "largest_cluster_share": max(c["size"] for c in clusters) / len(recs),
            "singleton_clusters": sum(c["size"] == 1 for c in clusters),
        },
        "clusters": clusters,
        "assignments": dict(zip([r.kh for r in recs], labels, strict=True)),
        "conclusion": (
            f"{len(clusters)} agrupaciones con silueta {obs:.2f} frente a {float(null.mean()):.2f} en datos "
            f"con rasgos barajados (p = {empirical_p(obs, null, 'greater'):.3f}). La mayor agrupación reúne "
            f"el {max(c['size'] for c in clusters) / len(recs):.0%} de los registros: la estructura la "
            "dominan pocos registros atípicos. Son agrupaciones descriptivas, no tipologías."
        ),
    }


# ---------------------------------------------------------------------------
@experiment(
    id="E07_huanuco_ranking",
    title="Ranking de compatibilidad con el modelo de Huánuco",
    question="¿Qué registros contienen la estructura de bloques confirmada por las bases, y es esa coincidencia específica?",
    hypothesis="H1: algunos registros contienen los valores de los bloques más de lo que explica su tamaño (nulo de remuestreo) y más que estructuras señuelo de igual forma aritmética.",
    null_model="Principal: estructuras señuelo por registro (conserva todas las dependencias internas del registro), con refinamiento en dos etapas; familia FDR = registros con ≥ 1 valor completo. Controles: registros reales emparejados por tamaño y magnitud; estadístico máximo por selección; otra semilla.",
    defaults={
        "model": "huanuco",
        "n_resamples": 199,
        "seed": 0,
        "top": 25,
        "n_decoys": 999,
        "refine_below": 0.02,
        "refine_decoys": 99999,
        "decoy_spread": 0.5,
        "match_size_tol": 1.5,
        "match_mag_tol": 0.25,
        "robustness_seed": 1,
        "alpha": 0.05,
    },
    tags=("ranking", "modelo"),
)
def ranking_exp(ws: Workspace, params: Params) -> Result:
    model = load_model(params["model"])
    res = ws.ranking(params["model"], params["n_resamples"], params["seed"])
    cands = res.candidates
    adj = np.array([c.adjusted for c in cands])
    size = np.array([ws.records[c.kh].n for c in cands], dtype=float)
    comp = np.array([ws.records[c.kh].value_completeness for c in cands])
    rho_size = _spearman(adj, size)
    rho_comp = _spearman(adj, comp)

    def comp_of(c: Any, cid: str) -> Any:
        return next((x for x in c.components if x.id == cid), None)

    sig_blocks = [
        c.kh
        for c in cands
        if (bv := comp_of(c, "block_values")) is not None
        and bv.q_value is not None
        and bv.q_value < params["alpha"]
    ]
    sig_sum = [
        c.kh
        for c in cands
        if (sm := comp_of(c, "summation")) is not None
        and sm.q_value is not None
        and sm.q_value < params["alpha"]
    ]

    # --- structure-preserving nulls (core.specificity) ------------------------
    blocks = model.structure.blocks
    official = [b.values for b in blocks]
    decoys = generate_decoys(
        blocks, params["n_decoys"], params["seed"] + 77, params["decoy_spread"]
    )
    stage2: list[list[list[int]]] = []

    def refine() -> list[list[list[int]]]:
        if not stage2:
            stage2.extend(
                generate_decoys(
                    blocks,
                    params["refine_decoys"],
                    params["seed"] + 77 + 1_000_003,
                    params["decoy_spread"],
                )
            )
        return stage2

    eligible = [ws.records[c.kh] for c in cands]
    spec = specificity(
        eligible,
        official,
        decoys,
        params["match_size_tol"],
        params["match_mag_tol"],
        refine if params["refine_decoys"] > params["n_decoys"] else None,
        params["refine_below"],
    )
    # A priori family: records with >= 1 complete value (NaN = outside the family).
    q_decoy = benjamini_hochberg([_nan(r.p_decoy) for r in spec])
    q_decoy_by = benjamini_yekutieli([_nan(r.p_decoy) for r in spec])
    q_matched = benjamini_hochberg([_nan(r.p_matched) for r in spec])
    family = sum(r.p_decoy is not None for r in spec)
    spec_rows: list[dict[str, Any]] = [
        {
            "kh": r.kh,
            "official_values_present": r.observed,
            "decoy_mean": r.decoy_mean,
            "p_decoy": r.p_decoy,
            "q_decoy": _none(qd),
            "q_decoy_by": _none(qby),
            "n_decoys": r.n_decoys,
            "refined": r.refined,
            "n_matched_records": r.n_matched_records,
            "p_matched": r.p_matched,
            "q_matched": _none(qm),
        }
        for r, qd, qby, qm in zip(spec, q_decoy, q_decoy_by, q_matched, strict=True)
    ]
    spec_rows.sort(
        key=lambda x: (2.0 if x["p_decoy"] is None else x["p_decoy"], -x["official_values_present"])
    )
    sig_decoy = [x["kh"] for x in spec_rows if (x["q_decoy"] or 1.0) < params["alpha"]]
    sig_matched = [x["kh"] for x in spec_rows if (x["q_matched"] or 1.0) < params["alpha"]]
    best, best_decoy_mean, max_p = max_statistic_p(eligible, official, decoys)
    k_min = 3
    present = {r.kh: present_values(r) for r in eligible}
    true_hits = sum(
        1 for kh in present if any(sum(v in present[kh] for v in b) >= k_min for b in official)
    )
    decoy_hits = np.array(
        [
            sum(1 for kh in present if any(sum(v in present[kh] for v in b) >= k_min for b in d))
            for d in decoys
        ]
    )
    specific = bool(sig_decoy) or max_p < params["alpha"]
    verdict = (
        "Hay registros cuya coincidencia con el modelo es específica frente a estructuras señuelo."
        if specific
        else "Evidencia insuficiente: ningún registro coincide con el modelo de Huánuco más que con "
        "estructuras arbitrarias de la misma forma y redondeo."
    )

    # --- seed robustness ----------------------------------------------------------
    rob_seed = params.get("robustness_seed")
    robustness: dict[str, Any] = {}
    if rob_seed is not None:
        alt = ws.ranking(params["model"], params["n_resamples"], int(rob_seed))
        alt_adj = {c.kh: c.adjusted for c in alt.candidates}
        common = [c.kh for c in cands if c.kh in alt_adj]
        rho_seed = _spearman(
            np.array([c.adjusted for c in cands if c.kh in alt_adj]),
            np.array([alt_adj[k] for k in common]),
        )
        top_a = {c.kh for c in cands[:10]}
        top_b = {c.kh for c in alt.candidates[:10]}
        sig_alt = {
            c.kh
            for c in alt.candidates
            if (bv := comp_of(c, "block_values")) is not None
            and bv.q_value is not None
            and bv.q_value < params["alpha"]
        }
        robustness = {
            "robustness_seed": int(rob_seed),
            "spearman_adjusted_between_seeds": rho_seed,
            "top10_overlap": len(top_a & top_b),
            "block_significant_same_set": set(sig_blocks) == sig_alt,
            "block_significant_alt_seed": sorted(sig_alt),
        }

    return {
        "summary": {
            "model": res.model_id,
            "model_version": res.model_version,
            "model_status": res.model_status,
            "n_eligible": len(cands),
            "n_ineligible": len(res.ineligible),
            "excluded": [x.model_dump() for x in res.excluded],
            "unresolved_exclusions": res.unresolved_exclusions,
            "top": [c.kh for c in cands[: params["top"]]],
            "summation_significant_q05": len(sig_sum),
            "spearman_score_vs_n_cords": rho_size,
            "spearman_score_vs_value_completeness": rho_comp,
            "ranking_block_values_q05": sig_blocks,
            "decoy_null_significant_q05": sig_decoy,
            "decoy_null_significant_by05": [
                x["kh"] for x in spec_rows if (x["q_decoy_by"] or 1.0) < params["alpha"]
            ],
            "test_family_size": family,
            "decoy_null_refined_records": sum(r.refined for r in spec),
            "matched_null_significant_q05": sig_matched,
            "best_record_official_values": best,
            "best_record_decoy_values_mean": best_decoy_mean,
            "best_record_max_statistic_p": max_p,
            "records_with_ge3_values_of_a_block": true_hits,
            "decoy_records_with_ge3_values_mean": float(decoy_hits.mean()),
            "decoy_records_with_ge3_values_p": float(
                (1 + (decoy_hits >= true_hits).sum()) / (len(decoys) + 1)
            ),
            "verdict": "specific" if specific else "insufficient_evidence",
            **robustness,
        },
        "specificity": spec_rows[: max(params["top"], 50)],
        "top_candidates": [c.model_dump() for c in cands[: params["top"]]],
        "disclaimer": res.disclaimer,
        "conclusion": (
            f"{verdict} Modelo {res.model_status} v{res.model_version}, {len(cands)} registros. "
            f"Nulo de señuelos (conserva cada registro): {len(sig_decoy)} significativos (q_BH < {params['alpha']}). "
            f"Registros emparejados: {len(sig_matched)}. "
            f"Mejor registro: {best} valores oficiales frente a {best_decoy_mean:.1f} con señuelos "
            f"(estadístico máximo p = {max_p:.3f}). "
            + (
                f"Exclusiones no resueltas: {', '.join(res.unresolved_exclusions)}. "
                if res.unresolved_exclusions
                else ""
            )
            + "Coincidir con el modelo no identifica ni descifra un quipu."
        ),
    }


# ---------------------------------------------------------------------------
def _fold_scores(
    raw: np.ndarray, y: list[str], train: list[int], test: list[int]
) -> tuple[float, float]:
    """Nearest-centroid accuracy and balanced accuracy, standardized on TRAIN only."""
    tr = raw[train]
    with np.errstate(all="ignore"):
        center = np.nanmedian(tr, axis=0)
        q75, q25 = np.nanpercentile(tr, [75, 25], axis=0)
    scale = (q75 - q25) / 1.349
    sd = np.nanstd(tr, axis=0)
    scale = np.where(scale > 0, scale, np.where(sd > 0, sd, 1.0))
    center = np.nan_to_num(center)
    z = np.clip(np.nan_to_num((raw - center) / scale, nan=0.0), -6, 6)
    classes = sorted({y[i] for i in train})
    cents = np.array([z[[i for i in train if y[i] == c]].mean(axis=0) for c in classes])
    pred = [classes[int(np.argmin(np.linalg.norm(cents - z[i], axis=1)))] for i in test]
    truth = [y[i] for i in test]
    acc = float(np.mean([p == t for p, t in zip(pred, truth, strict=True)]))
    recalls = [
        np.mean([p == t for p, t in zip(pred, truth, strict=True) if t == c]) for c in set(truth)
    ]
    return acc, float(np.mean(recalls))


@experiment(
    id="E08_provenance_prediction",
    title="Predicción de procedencia con control de fuga",
    question="¿Los rasgos estructurales permiten predecir la procedencia mejor que el azar?",
    hypothesis="H1: la exactitud equilibrada con validación por grupos supera a la de etiquetas permutadas por unidad.",
    null_model="Permutación de etiquetas entre unidades (grupo_particion); estandarización ajustada sólo en entrenamiento; pliegues por unidad.",
    defaults={"min_class": 15, "k": 5, "n_resamples": 199, "seed": 0},
    tags=("aprendizaje", "particiones"),
)
def provenance_exp(ws: Workspace, params: Params) -> Result:
    recs: list[KhipuRecord] = [r for r in ws.records.values() if r.provenance]
    counts = Counter(r.provenance for r in recs)
    classes = {p for p, n in counts.items() if n >= params["min_class"]}
    recs = [r for r in recs if r.provenance in classes]
    if len(classes) < 2:
        return {"summary": {"n_classes": len(classes)}, "conclusion": "Clases insuficientes."}
    raw = compare.feature_matrix(recs).raw  # standardization happens per fold
    y = [r.provenance or "" for r in recs]
    groups = [r.partition for r in recs]
    folds = list(group_kfold(groups, params["k"], params["seed"]))
    for tr, te in folds:
        assert_no_group_leak(tr, te, groups)

    def cv(labels: list[str]) -> tuple[float, float]:
        scores = [_fold_scores(raw, labels, tr, te) for tr, te in folds]
        return float(np.mean([a for a, _ in scores])), float(np.mean([b for _, b in scores]))

    acc, bal = cv(y)
    units = list(dict.fromkeys(groups))
    unit_label = {u: y[groups.index(u)] for u in units}

    def draw(g: np.random.Generator) -> float:
        shuffled = dict(
            zip(units, [unit_label[units[k]] for k in g.permutation(len(units))], strict=True)
        )
        return cv([shuffled[grp] for grp in groups])[1]

    null = monte_carlo(draw, params["n_resamples"], params["seed"])
    majority = max(Counter(y).values()) / len(y)
    p = empirical_p(bal, null, "greater")
    chance = 1 / len(classes)
    return {
        "summary": {
            "n_records": len(recs),
            "n_classes": len(classes),
            "classes": sorted(classes),
            "grouped_cv_accuracy": acc,
            "grouped_cv_balanced_accuracy": bal,
            "balanced_accuracy_chance": chance,
            "null_mean_balanced_accuracy": float(null.mean()),
            "p_value": p,
            "majority_baseline_accuracy": majority,
            "n_partitions": len(units),
        },
        "conclusion": (
            f"Exactitud equilibrada {bal:.2f} (azar {chance:.2f}; nulo por unidades {float(null.mean()):.2f}; "
            f"p = {p:.3f}). Exactitud simple {acc:.2f} frente a {majority:.2f} de la clase mayoritaria. "
            + (
                "Los rasgos discriminan procedencias por encima del azar, "
                if p < 0.05
                else "No hay evidencia de que los rasgos discriminen procedencias, "
            )
            + (
                "y superan a la clase mayoritaria."
                if acc > majority
                else "pero el clasificador no supera a predecir siempre la clase mayoritaria."
            )
        ),
    }


# ---------------------------------------------------------------------------
@experiment(
    id="E09_null_calibration",
    title="Calibración y robustez de la prueba de sumas (E02)",
    question="¿Produce E02 falsos positivos cuando no hay estructura, y son sus resultados estables al cambiar la semilla?",
    hypothesis="Control: con H0 verdadera la proporción de p ≤ α no debe superar α y FDR no debe declarar casi ningún registro; con otra semilla los registros significativos deben coincidir.",
    null_model="H0 impuesta permutando una vez los valores de cada registro real (conserva tamaños, multiconjuntos y huecos), y después el mismo procedimiento de dos etapas de E02.",
    defaults={
        "n_resamples": 199,
        "seed": 0,
        "robustness_seed": 1,
        "max_window": 12,
        "min_target": 10,
        "mode": "adjacent",
        "min_targets": 5,
        "alpha": 0.05,
        "refine_below": 0.02,
        "refine_resamples": 9999,
    },
    tags=("validación", "estadística"),
)
def null_calibration_exp(ws: Workspace, params: Params) -> Result:
    records = list(ws.records.values())
    alpha = params["alpha"]
    null_rows, _, _ = _sum_tests(records, params, params["seed"], permute_first=True)
    null_fdr = _fdr_rows(null_rows, alpha)
    ps = np.array([r["p_value"] for r in null_rows])
    calib = {
        f"share_p_le_{a}": float((ps <= a).mean()) if ps.size else float("nan")
        for a in (0.01, 0.05, 0.1)
    }

    real_a, _, _ = _sum_tests(records, params, params["seed"])
    real_b, _, _ = _sum_tests(records, params, int(params["robustness_seed"]))
    fa, fb = _fdr_rows(real_a, alpha), _fdr_rows(real_b, alpha)
    sig_a = {r["kh"] for r in real_a if r["q_value"] < alpha}
    sig_b = {r["kh"] for r in real_b if r["q_value"] < alpha}
    union = sig_a | sig_b
    jaccard = len(sig_a & sig_b) / len(union) if union else 1.0
    return {
        "summary": {
            "n_tested": len(null_rows),
            **calib,
            "null_n_q_below_alpha": null_fdr["n_q_below_alpha"],
            "null_n_q_by_below_alpha": null_fdr["n_q_by_below_alpha"],
            "seed_a": params["seed"],
            "seed_b": int(params["robustness_seed"]),
            "significant_seed_a": fa["n_q_below_alpha"],
            "significant_seed_b": fb["n_q_below_alpha"],
            "jaccard_significant_sets": jaccard,
            "only_in_seed_a": sorted(sig_a - sig_b),
            "only_in_seed_b": sorted(sig_b - sig_a),
        },
        "conclusion": (
            f"Con H0 impuesta: p ≤ 0.05 en el {calib['share_p_le_0.05']:.1%} de {len(null_rows)} registros "
            f"(debe ser ≤ 5%) y {null_fdr['n_q_below_alpha']} descubrimientos falsos tras BH. "
            f"Semillas {params['seed']} y {params['robustness_seed']}: {fa['n_q_below_alpha']} y "
            f"{fb['n_q_below_alpha']} registros significativos; Jaccard {jaccard:.2f}."
        ),
    }


# ---------------------------------------------------------------------------
WEIGHT_SCHEMES: dict[str, dict[str, float]] = {
    "modelo": {"block_values": 0.5, "block_relations": 0.3, "round_values": 0.1, "summation": 0.1},
    "iguales": {
        "block_values": 0.25,
        "block_relations": 0.25,
        "round_values": 0.25,
        "summation": 0.25,
    },
    "solo_bloques": {
        "block_values": 0.6,
        "block_relations": 0.4,
        "round_values": 0.0,
        "summation": 0.0,
    },
    "solo_valores": {
        "block_values": 1.0,
        "block_relations": 0.0,
        "round_values": 0.0,
        "summation": 0.0,
    },
}


def _adjusted(scores: dict[str, float | None], weights: dict[str, float]) -> float:
    total = sum(weights.values())
    avail = {k: w for k, w in weights.items() if w > 0 and scores.get(k) is not None}
    cov = sum(avail.values()) / total if total else 0.0
    if not avail:
        return 0.0
    score = sum(w * (scores[k] or 0.0) for k, w in avail.items()) / sum(avail.values())
    return score * cov


@experiment(
    id="E10_huanuco_sensitivity",
    title="Sensibilidad del modelo de Huánuco",
    question="¿Cambian el ranking o la conclusión de especificidad al variar los parámetros interpretativos del modelo?",
    hypothesis="Robustez: la conclusión no debe depender de la ventana de proximidad, los pesos, la combinación de bloques, el umbral de elegibilidad ni el diseño de los nulos.",
    null_model="Por configuración: nulo de señuelos (K = 999) con BH y estadístico máximo; nulo de registros emparejados con distintas tolerancias.",
    defaults={
        "model": "huanuco",
        "n_resamples": 199,
        "seed": 0,
        "windows": [4, 8, 12, 20, 40, 100000],
        "min_cords": [5, 10, 20],
        "spreads": [0.5, 0.75, 1.0],
        "n_decoys": 999,
        "refine_decoys": 99999,
        "match_tols": [[1.25, 0.15], [1.5, 0.25], [2.0, 0.4]],
        "alpha": 0.05,
    },
    tags=("modelo", "robustez"),
)
def huanuco_sensitivity_exp(ws: Workspace, params: Params) -> Result:
    model = load_model(params["model"])
    res = ws.ranking(params["model"], params["n_resamples"], params["seed"])
    blocks = model.structure.blocks
    official = [b.values for b in blocks]
    cands = {c.kh: c for c in res.candidates}
    records = [ws.records[kh] for kh in cands]
    present = {r.kh: present_values(r) for r in records}

    def comp_score(kh: str, cid: str) -> float | None:
        return next((x.score for x in cands[kh].components if x.id == cid), None)

    shares = {
        r.kh: [sum(v in present[r.kh] for v in b) / len(b) for b in official] for r in records
    }
    rel_by_window = {
        w: {
            r.kh: (
                sum(relation_located(r, rel, w) for b in blocks for rel in b.relations)
                / sum(len(b.relations) for b in blocks)
                if present[r.kh]
                else None
            )
            for r in records
        }
        for w in params["windows"]
    }

    def ranking_for(
        window: int, weights: dict[str, float], combine: str, min_cords: int
    ) -> list[tuple[str, float]]:
        rows = []
        for r in records:
            if r.n < min_cords:
                continue
            sh = shares[r.kh]
            bv = (max(sh) if combine == "max" else float(np.mean(sh))) if present[r.kh] else None
            scores = {
                "block_values": bv,
                "block_relations": rel_by_window[window][r.kh],
                "round_values": comp_score(r.kh, "round_values"),
                "summation": comp_score(r.kh, "summation"),
            }
            rows.append((r.kh, _adjusted(scores, weights)))
        rows.sort(key=lambda x: (-x[1], x[0]))
        return rows

    base = ranking_for(12, WEIGHT_SCHEMES["modelo"], "mean", 5)
    base_score = dict(base)
    configs = []
    for window in params["windows"]:
        for wname, weights in WEIGHT_SCHEMES.items():
            for combine in ("mean", "max"):
                for min_cords in params["min_cords"]:
                    rk = ranking_for(window, weights, combine, min_cords)
                    common = [kh for kh, _ in rk]
                    rho = _spearman(
                        np.array([dict(rk)[k] for k in common]),
                        np.array([base_score.get(k, 0.0) for k in common]),
                    )
                    configs.append(
                        {
                            "window": window if window < 100000 else "sin límite",
                            "weights": wname,
                            "combine": combine,
                            "min_cords": min_cords,
                            "n_records": len(rk),
                            "top1": rk[0][0] if rk else None,
                            "top5": [kh for kh, _ in rk[:5]],
                            "top5_overlap_with_base": len(
                                {kh for kh, _ in rk[:5]} & {kh for kh, _ in base[:5]}
                            ),
                            "spearman_with_base": rho,
                        }
                    )

    nulls = []
    for spread in params["spreads"]:
        decoys = generate_decoys(blocks, params["n_decoys"], params["seed"] + 77, spread)
        stage2: list[list[list[int]]] = []

        def refine(
            spread: float = spread, stage2: list[list[list[int]]] = stage2
        ) -> list[list[list[int]]]:
            if not stage2:
                stage2.extend(
                    generate_decoys(
                        blocks, params["refine_decoys"], params["seed"] + 1_000_080, spread
                    )
                )
            return stage2

        spec = specificity(
            records,
            official,
            decoys,
            refine_decoys=refine if params["refine_decoys"] > params["n_decoys"] else None,
        )
        q = benjamini_hochberg([_nan(s.p_decoy) for s in spec])
        best, best_decoy, max_p = max_statistic_p(records, official, decoys)
        nulls.append(
            {
                "null": "señuelos",
                "spread": spread,
                "n_significant_q05": sum(x < params["alpha"] for x in q),
                "significant": [s.kh for s, x in zip(spec, q, strict=True) if x < params["alpha"]],
                "min_p": min((s.p_decoy for s in spec if s.p_decoy is not None), default=None),
                "max_statistic_p": max_p,
                "best_official_values": best,
                "best_decoy_values_mean": best_decoy,
            }
        )
    for size_tol, mag_tol in params["match_tols"]:
        spec = specificity(records, official, [], size_tol, mag_tol)
        ps = [_nan(s.p_matched) for s in spec]
        q = benjamini_hochberg(ps)
        nulls.append(
            {
                "null": "registros emparejados",
                "size_tol": size_tol,
                "mag_tol": mag_tol,
                "median_matched_records": float(np.median([s.n_matched_records for s in spec])),
                "n_significant_q05": sum(x < params["alpha"] for x in q),
                "significant": [s.kh for s, x in zip(spec, q, strict=True) if x < params["alpha"]],
                "min_p": _none(float(np.nanmin(ps))) if any(p == p for p in ps) else None,
            }
        )

    top1 = Counter(c["top1"] for c in configs)
    any_specific = any(n["n_significant_q05"] > 0 for n in nulls) or any(
        n.get("max_statistic_p", 1.0) < params["alpha"] for n in nulls
    )
    rhos = [c["spearman_with_base"] for c in configs if c["spearman_with_base"] is not None]
    return {
        "summary": {
            "n_configurations": len(configs),
            "top1_counts": dict(top1.most_common()),
            "share_configs_top1_is_base_top1": top1.get(base[0][0], 0) / len(configs)
            if configs
            else None,
            "base_top1": base[0][0] if base else None,
            "spearman_with_base_min": min(rhos) if rhos else None,
            "spearman_with_base_median": float(np.median(rhos)) if rhos else None,
            "null_configurations": len(nulls),
            "null_configurations_with_any_significant": sum(
                n["n_significant_q05"] > 0 for n in nulls
            ),
            "conclusion_changes": any_specific,
        },
        "configurations": configs,
        "nulls": nulls,
        "conclusion": (
            f"{len(configs)} configuraciones de ventana, pesos, combinación de bloques y umbral: "
            f"{base[0][0] if base else '—'} encabeza el ranking en el "
            f"{(top1.get(base[0][0], 0) / len(configs) if configs else 0):.0%} de ellas "
            f"(Spearman con la configuración base: mediana {np.median(rhos) if rhos else float('nan'):.2f}, "
            f"mínimo {min(rhos) if rhos else float('nan'):.2f}). "
            + (
                "En alguna configuración de los nulos aparece una coincidencia específica: revisar 'nulls'."
                if any_specific
                else f"En ninguna de las {len(nulls)} configuraciones de nulos (señuelos con margen "
                "±50–100 %, registros emparejados con tres tolerancias) hay registros significativos ni "
                "estadístico máximo < 0.05: la ausencia de un candidato específico es robusta."
            )
        ),
    }
