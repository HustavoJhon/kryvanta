"""Comparison between KH records.

Structural features
-------------------
``features(record)`` returns the numeric vector in ``FEATURES`` (documented in
``FEATURE_DOCS``). Missing features (e.g. no values at all) are NaN; they are
imputed with the column median *only* for distance computation, and the
imputation is reported in ``Similarity.notes``.

Similarity components (each in [0, 1], or None when not computable)
-------------------------------------------------------------------
* ``structure``: ``1 / (1 + d)`` with ``d`` the Euclidean distance between
  robust-standardized feature vectors divided by sqrt(#features).
* ``color_sequence``: ``1 - lev(a, b) / max(|a|, |b|)`` over the sequences of
  present color symbols (exact string equality).
* ``value_overlap``: Jaccard index of the sets of complete values.
* ``group_shape``: ``1 - lev(sizes_a, sizes_b) / max(len)`` over group sizes.

``combined`` is the weighted mean of available components; weights of
unavailable components are dropped and the rest renormalized.
"""

from __future__ import annotations

import math
import warnings
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from kryvanta.core.colors import color_profile
from kryvanta.core.model import KhipuRecord
from kryvanta.core.sequences import group_structure
from kryvanta.core.values import sum_cord_mask, value_profile

FEATURE_DOCS: dict[str, str] = {
    "log_n_cords": "log10(number of pendant cords)",
    "n_groups": "number of validated cord groups",
    "group_size_cv": "coefficient of variation of group sizes",
    "value_completeness": "share of cords with a complete value",
    "color_completeness": "share of cords with a complete color",
    "mean_log10_value": "mean of log10(value) over complete values",
    "max_decimal_place": "decimal place of the largest value (0=units)",
    "share_multiple_of_10": "share of values >= 10 that are multiples of 10",
    "sum_cord_share": "share of eligible targets that are adjacent sum cords",
    "color_entropy_norm": "normalized Shannon entropy of color symbols",
    "n_distinct_colors": "number of distinct color symbols",
    "compound_color_share": "share of colored cords with a compound expression",
}
FEATURES: tuple[str, ...] = tuple(FEATURE_DOCS)


def features(record: KhipuRecord) -> dict[str, float]:
    vp = value_profile(record)
    cp = color_profile(record.colors)
    gs = group_structure(record)
    v = record.values
    targets = int((~np.isnan(v) & (v >= 10)).sum())
    sums = int(sum_cord_mask(v).sum())

    def f(x: float | int | None) -> float:
        return float("nan") if x is None else float(x)

    return {
        "log_n_cords": math.log10(record.n) if record.n else float("nan"),
        "n_groups": float(gs.n_groups),
        "group_size_cv": f(gs.size_cv),
        "value_completeness": record.value_completeness,
        "color_completeness": record.color_completeness,
        "mean_log10_value": f(vp.mean_log10),
        "max_decimal_place": f(vp.max_decimal_place),
        "share_multiple_of_10": f(vp.share_multiple_of_10),
        "sum_cord_share": (sums / targets) if targets else float("nan"),
        "color_entropy_norm": cp.entropy_norm if cp.n_present else float("nan"),
        "n_distinct_colors": float(cp.n_distinct),
        "compound_color_share": cp.compound_share if cp.n_present else float("nan"),
    }


@dataclass
class FeatureMatrix:
    keys: list[str]
    raw: npt.NDArray[np.float64]  # with NaN
    standardized: npt.NDArray[np.float64]  # robust z, NaN imputed with column median (=0)
    center: npt.NDArray[np.float64]
    scale: npt.NDArray[np.float64]

    def row(self, kh: str) -> int:
        return self.keys.index(kh)


def feature_matrix(records: Sequence[KhipuRecord]) -> FeatureMatrix:
    keys = [r.kh for r in records]
    rows = [features(r) for r in records]
    raw = np.array([[row[f] for f in FEATURES] for row in rows], dtype=np.float64)
    # All-NaN columns (a feature undefined for every record) are expected in tiny
    # corpora; they get center 0 / scale 1 below, so NumPy's warnings are noise.
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        center = np.nanmedian(raw, axis=0)
        q75, q25 = np.nanpercentile(raw, [75, 25], axis=0)
        fallback = np.nanstd(raw, axis=0)
    scale = (q75 - q25) / 1.349
    scale = np.where(scale > 0, scale, np.where(fallback > 0, fallback, 1.0))
    center = np.nan_to_num(center)
    z = (raw - center) / scale
    z = np.nan_to_num(z, nan=0.0)  # median imputation in z-space
    z = np.clip(z, -6, 6)
    return FeatureMatrix(keys, raw, z, center, scale)


def levenshtein(a: Sequence[object], b: Sequence[object]) -> int:
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def _norm_lev(a: Sequence[object], b: Sequence[object]) -> float | None:
    if not a and not b:
        return None
    return 1 - levenshtein(a, b) / max(len(a), len(b))


DEFAULT_WEIGHTS: dict[str, float] = {
    "structure": 0.35,
    "color_sequence": 0.25,
    "value_overlap": 0.25,
    "group_shape": 0.15,
}


@dataclass(frozen=True)
class Similarity:
    a: str
    b: str
    components: dict[str, float | None]
    weights: dict[str, float]
    combined: float | None
    notes: list[str] = field(default_factory=list)


def similarity(
    a: KhipuRecord,
    b: KhipuRecord,
    fm: FeatureMatrix,
    weights: dict[str, float] | None = None,
    max_seq: int = 600,
) -> Similarity:
    w = weights or DEFAULT_WEIGHTS
    notes: list[str] = []
    za, zb = fm.standardized[fm.row(a.kh)], fm.standardized[fm.row(b.kh)]
    d = float(np.linalg.norm(za - zb) / math.sqrt(za.size))
    for kh in (a.kh, b.kh):
        missing = [f for f, x in zip(FEATURES, fm.raw[fm.row(kh)], strict=True) if math.isnan(x)]
        if missing:
            notes.append(f"{kh}: features imputed with corpus median: {', '.join(missing)}")
    ca = [c for c in a.colors if c is not None][:max_seq]
    cb = [c for c in b.colors if c is not None][:max_seq]
    if len(ca) == max_seq or len(cb) == max_seq:
        notes.append(f"color sequences truncated to {max_seq} symbols")
    va = {int(x) for x in a.values[~np.isnan(a.values)]}
    vb = {int(x) for x in b.values[~np.isnan(b.values)]}
    ga = [len(g) for g in a.groups]
    gb = [len(g) for g in b.groups]
    comps: dict[str, float | None] = {
        "structure": 1 / (1 + d),
        "color_sequence": _norm_lev(ca, cb),
        "value_overlap": (len(va & vb) / len(va | vb)) if (va or vb) else None,
        "group_shape": _norm_lev(ga, gb),
    }
    avail = {k: w[k] for k, v in comps.items() if v is not None and w.get(k, 0) > 0}
    total = sum(avail.values())
    combined = sum(w_k * (comps[k] or 0.0) for k, w_k in avail.items()) / total if total else None
    return Similarity(a.kh, b.kh, comps, {k: v / total for k, v in avail.items()}, combined, notes)


def nearest(
    target: KhipuRecord,
    records: dict[str, KhipuRecord],
    fm: FeatureMatrix,
    k: int = 10,
    prefilter: int = 60,
) -> list[Similarity]:
    """Top-k most similar records: prefilter by feature distance, then full similarity."""
    zt = fm.standardized[fm.row(target.kh)]
    dist = np.linalg.norm(fm.standardized - zt, axis=1)
    order = [fm.keys[i] for i in np.argsort(dist) if fm.keys[i] != target.kh][:prefilter]
    sims = [similarity(target, records[kh], fm) for kh in order]
    sims.sort(key=lambda s: -(s.combined or 0.0))
    return sims[:k]
