"""Experiment definitions. See docs/EXPERIMENTS.md for methodology and results."""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np
from scipy import stats as sps
from scipy.spatial.distance import pdist, squareform

from kryvanta.core import compare, patterns, sequences
from kryvanta.core.model import KhipuRecord
from kryvanta.core.patterns import count_color_repeats, permute_colors
from kryvanta.core.sequences import lag1_log
from kryvanta.core.stats import (
    adaptive_monte_carlo,
    benjamini_hochberg,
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


def _fdr_rows(rows: list[dict[str, Any]], alpha: float) -> dict[str, Any]:
    qs = benjamini_hochberg([r["p_value"] for r in rows])
    for r, q in zip(rows, qs, strict=True):
        r["q_value"] = q
    n = len(rows)
    return {
        "n_tested": n,
        "n_p_below_alpha": sum(r["p_value"] < alpha for r in rows),
        "expected_false_positives_at_alpha": round(alpha * n, 2),
        "n_q_below_alpha": sum(r["q_value"] < alpha for r in rows),
        "alpha": alpha,
    }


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
    b = int(params["n_resamples"])
    rows: list[dict[str, Any]] = []
    null_total = np.zeros(b)
    obs_total = 0
    for i, r in enumerate(ws.records.values()):
        v = r.values
        targets = int((~np.isnan(v) & (v >= params["min_target"])).sum())
        if targets < params["min_targets"]:
            continue

        def stat(vals: np.ndarray) -> float:
            return float(
                sum_cord_mask(
                    vals, params["max_window"], params["min_target"], params["mode"]
                ).sum()
            )

        obs = stat(v)

        def draw(g: np.random.Generator, v: np.ndarray = v) -> float:
            return stat(permute_values(v, g))

        null = monte_carlo(draw, b, params["seed"] + i)
        obs_total += int(obs)
        null_total += null  # corpus-level null uses stage-1 draws (equal B per record)
        t = null_test(obs, null, "greater")
        refined = False
        if t.p_value <= params["refine_below"]:
            ad = adaptive_monte_carlo(
                obs, draw, 0, params["seed"] + i, "greater", 1.0, params["refine_resamples"]
            )
            t, refined = ad.test, ad.refined
        rows.append(
            {
                "kh": r.kh,
                "n_targets": targets,
                "observed": int(obs),
                "null_mean": t.null_mean,
                "p_value": t.p_value,
                "n_resamples": t.n_resamples,
                "refined": refined,
            }
        )
    fdr = _fdr_rows(rows, params["alpha"])
    corpus = null_test(float(obs_total), null_total, "greater")
    rows.sort(key=lambda x: x["p_value"])
    return {
        "summary": {
            **fdr,
            "observed_total_sum_cords": obs_total,
            "null_total_mean": corpus.null_mean,
            "corpus_p_value": corpus.p_value,
            "corpus_ratio_observed_to_null": (obs_total / corpus.null_mean)
            if corpus.null_mean
            else None,
        },
        "records": rows,
        "conclusion": (
            f"A nivel de corpus se observan {obs_total} cuerdas suma frente a "
            f"{corpus.null_mean:.1f} esperadas bajo el nulo (p={corpus.p_value:.3f}). "
            f"{fdr['n_q_below_alpha']} de {fdr['n_tested']} registros mantienen "
            f"significación tras FDR (q<{params['alpha']})."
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
    question="¿Se repiten secuencias de color idénticas entre grupos más de lo esperado?",
    hypothesis="H1: el número de pares de grupos con la misma secuencia de color supera al nulo.",
    null_model="Permutación de colores presentes entre cuerdas del registro (fronteras de grupo fijas).",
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
        observed = float(count_color_repeats(r, r.colors))

        def draw_rep(g: np.random.Generator, r: KhipuRecord = r) -> float:
            return float(count_color_repeats(r, permute_colors(r.colors, g)))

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
        if t.observed == 0 and t.null_mean == 0:
            continue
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
    return {
        "summary": fdr,
        "records": sorted(rows, key=lambda x: x["p_value"]),
        "conclusion": (
            f"{fdr['n_q_below_alpha']} de {fdr['n_tested']} registros con ≥{params['min_groups']} "
            "grupos repiten secuencias de color entre grupos más de lo esperado (FDR)."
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
    null_model="Permutación de los símbolos de color entre cuerdas con valor y color completos.",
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
        logv = np.log10(r.values[[idx[k] for k in keep]])
        obs = _eta_squared(logv, labels)

        def draw(
            g: np.random.Generator, logv: np.ndarray = logv, labels: list[str] = labels
        ) -> float:
            return _eta_squared(logv, [labels[k] for k in g.permutation(len(labels))])

        ad = adaptive_monte_carlo(
            obs,
            draw,
            params["n_resamples"],
            params["seed"] + i,
            "greater",
            params["refine_below"],
            params["refine_resamples"],
        )
        rows.append(
            {
                "kh": r.kh,
                "n": len(labels),
                "n_colors": len(set(labels)),
                "eta2": obs,
                "null_mean": ad.test.null_mean,
                "p_value": ad.test.p_value,
                "n_resamples": ad.test.n_resamples,
                "refined": ad.refined,
            }
        )
    fdr = _fdr_rows(rows, params["alpha"])
    return {
        "summary": {
            **fdr,
            "median_eta2": float(np.median([x["eta2"] for x in rows])) if rows else None,
        },
        "records": sorted(rows, key=lambda x: x["p_value"]),
        "conclusion": (
            f"En {fdr['n_q_below_alpha']} de {fdr['n_tested']} registros el color se asocia con la "
            "magnitud del valor más de lo esperado (FDR). Asociación no implica significado."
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


# ---------------------------------------------------------------------------
@experiment(
    id="E06_structural_clusters",
    title="Agrupación de registros por estructura",
    question="¿Existen familias de registros con perfiles estructurales similares?",
    hypothesis="Exploratorio: describe agrupaciones; no contrasta hipótesis.",
    null_model="Silueta comparada con la de etiquetas permutadas.",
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
        s = []
        for i in range(len(lbl)):
            same = lbl == lbl[i]
            same[i] = False
            if not same.any():
                continue
            a = dist[i, same].mean()
            b = min(dist[i, lbl == k].mean() for k in set(lbl.tolist()) if k != lbl[i])
            s.append((b - a) / max(a, b))
        return float(np.mean(s)) if s else 0.0

    obs = silhouette(lab)
    null = monte_carlo(
        lambda g: silhouette(g.permutation(lab)), params["n_resamples"], params["seed"]
    )
    clusters = []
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
        },
        "clusters": clusters,
        "assignments": dict(zip([r.kh for r in recs], labels, strict=True)),
        "conclusion": (
            f"{len(clusters)} agrupaciones con silueta {obs:.2f} (nulo {float(null.mean()):.2f}). "
            "Son agrupaciones descriptivas por rasgos medidos, no tipologías confirmadas."
        ),
    }


# ---------------------------------------------------------------------------
@experiment(
    id="E07_huanuco_ranking",
    title="Ranking de compatibilidad con el modelo de Huánuco",
    question="¿Qué registros muestran rasgos estructurales más compatibles con el modelo de Huánuco?",
    hypothesis="Ordena por compatibilidad; incluye controles de sesgo por tamaño y completitud.",
    null_model="Componente de sumas contra permutación; FDR entre registros.",
    defaults={"model": "huanuco", "n_resamples": 199, "seed": 0, "top": 25},
    tags=("ranking", "modelo"),
)
def ranking_exp(ws: Workspace, params: Params) -> Result:
    res = ws.ranking(params["model"], params["n_resamples"], params["seed"])
    cands = res.candidates
    adj = np.array([c.adjusted for c in cands])
    size = np.array([ws.records[c.kh].n for c in cands], dtype=float)
    comp = np.array([ws.records[c.kh].value_completeness for c in cands])
    rho_size = _spearman(adj, size)
    rho_comp = _spearman(adj, comp)
    sig = [
        c.kh
        for c in cands
        if any(x.id == "summation" and (x.q_value or 1) < 0.05 for x in c.components)
    ]
    return {
        "summary": {
            "model": res.model_id,
            "model_status": res.model_status,
            "n_eligible": len(cands),
            "n_ineligible": len(res.ineligible),
            "top": [c.kh for c in cands[: params["top"]]],
            "spearman_score_vs_n_cords": rho_size,
            "spearman_score_vs_value_completeness": rho_comp,
            "records_with_significant_summation_q05": len(sig),
        },
        "top_candidates": [c.model_dump() for c in cands[: params["top"]]],
        "disclaimer": res.disclaimer,
        "conclusion": (
            f"Modelo {res.model_status}: {len(cands)} registros elegibles. "
            f"Correlación de Spearman del score con el nº de cuerdas: {_fmt_num(rho_size)}; "
            f"con la completitud de valores: {_fmt_num(rho_comp)}. "
            f"{len(sig)} registros tienen estructura de sumas significativa tras FDR (q<0.05)."
        ),
    }


# ---------------------------------------------------------------------------
def _nearest_centroid_acc(x: np.ndarray, y: list[str], train: list[int], test: list[int]) -> float:
    classes = sorted(set(y[i] for i in train))
    cents = np.array([x[[i for i in train if y[i] == c]].mean(axis=0) for c in classes])
    pred = [classes[int(np.argmin(np.linalg.norm(cents - x[i], axis=1)))] for i in test]
    return float(np.mean([p == y[i] for p, i in zip(pred, test, strict=True)]))


@experiment(
    id="E08_provenance_prediction",
    title="Predicción de procedencia con control de fuga",
    question="¿Los rasgos estructurales permiten predecir la procedencia mejor que el azar?",
    hypothesis="H1: la exactitud con validación por grupos supera a la de etiquetas permutadas.",
    null_model="Permutación de etiquetas de procedencia; particiones por grupo_particion.",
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
    fm = compare.feature_matrix(recs)
    x = fm.standardized
    y = [r.provenance or "" for r in recs]
    groups = [r.partition for r in recs]
    folds = list(group_kfold(groups, params["k"], params["seed"]))

    def cv_acc(labels: list[str]) -> float:
        return float(np.mean([_nearest_centroid_acc(x, labels, tr, te) for tr, te in folds]))

    obs = cv_acc(y)
    null = monte_carlo(
        lambda g: cv_acc([y[i] for i in g.permutation(len(y))]),
        params["n_resamples"],
        params["seed"],
    )
    majority = max(Counter(y).values()) / len(y)
    return {
        "summary": {
            "n_records": len(recs),
            "n_classes": len(classes),
            "classes": sorted(classes),
            "grouped_cv_accuracy": obs,
            "null_mean_accuracy": float(null.mean()),
            "p_value": empirical_p(obs, null, "greater"),
            "majority_baseline": majority,
            "n_partitions": len(set(groups)),
        },
        "conclusion": (
            f"Exactitud con particiones por grupo {obs:.2f} frente a {float(null.mean()):.2f} "
            f"con etiquetas permutadas (p={empirical_p(obs, null, 'greater'):.3f}). "
            + (
                f"Supera a la clase mayoritaria ({majority:.2f})."
                if obs > majority
                else f"NO supera a predecir siempre la clase mayoritaria ({majority:.2f}): "
                "los rasgos contienen algo de señal de procedencia, pero este clasificador "
                "no es útil para predecirla."
            )
        ),
    }
