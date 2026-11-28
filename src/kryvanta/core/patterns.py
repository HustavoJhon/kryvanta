"""Repetitive structures and clustering.

Color motifs
------------
An n-gram is ``n`` consecutive cords whose colors are all present. Windows
containing a missing color are skipped (never bridged). A motif *repeats* in a
record if it occurs at least ``min_count`` times without overlap. Motifs made
of a single repeated symbol (``W W W``) are reported separately as runs, not
motifs, since they are explained by color dominance alone.

Repeated groups
---------------
Two validated groups *repeat in color* if their color sequences are identical
(same length, all colors present, length >= 2). They *repeat in value* if their
value sequences are identical and fully present. Significance of the color
repetition count uses a null that permutes present colors among positions with
a present color (missing positions fixed, group boundaries fixed).

Clustering
----------
Average-linkage hierarchical clustering on standardized structural features
(``compare.FEATURES``), Euclidean distance.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage

from kryvanta.core.model import KhipuRecord
from kryvanta.core.stats import NullTest, monte_carlo, null_test

Motif = tuple[str, ...]


def ngrams(symbols: Sequence[str | None], n: int) -> list[tuple[int, Motif]]:
    out: list[tuple[int, Motif]] = []
    for i in range(len(symbols) - n + 1):
        window = symbols[i : i + n]
        if all(s is not None for s in window):
            out.append((i, tuple(s for s in window if s is not None)))
    return out


def non_overlapping_count(starts: Sequence[int], n: int) -> int:
    count, last_end = 0, -1
    for s in sorted(starts):
        if s > last_end:
            count += 1
            last_end = s + n - 1
    return count


@dataclass(frozen=True)
class MotifHit:
    motif: Motif
    count: int
    starts: tuple[int, ...]


def repeated_motifs(
    symbols: Sequence[str | None], n_min: int = 2, n_max: int = 5, min_count: int = 2
) -> list[MotifHit]:
    hits: list[MotifHit] = []
    for n in range(n_min, n_max + 1):
        by_motif: dict[Motif, list[int]] = {}
        for start, motif in ngrams(symbols, n):
            if len(set(motif)) > 1:
                by_motif.setdefault(motif, []).append(start)
        for motif, starts in by_motif.items():
            c = non_overlapping_count(starts, n)
            if c >= min_count:
                hits.append(MotifHit(motif, c, tuple(starts)))
    hits.sort(key=lambda h: (-len(h.motif) * h.count, h.motif))
    return hits


def corpus_motifs(
    records: Sequence[KhipuRecord], n: int = 3, top: int = 50
) -> list[tuple[Motif, int, int]]:
    """(motif, n_records containing it, total occurrences), most widespread first."""
    in_records: Counter[Motif] = Counter()
    total: Counter[Motif] = Counter()
    for r in records:
        found = [m for _, m in ngrams(r.colors, n) if len(set(m)) > 1]
        total.update(found)
        in_records.update(set(found))
    ranked = sorted(in_records, key=lambda m: (-in_records[m], -total[m], m))
    return [(m, in_records[m], total[m]) for m in ranked[:top]]


@dataclass(frozen=True)
class GroupRepeat:
    a: int  # group index
    b: int
    kind: str  # "color" or "value"


def _group_color_seqs(
    record: KhipuRecord, colors: Sequence[str | None]
) -> list[tuple[str, ...] | None]:
    out: list[tuple[str, ...] | None] = []
    for g in record.groups:
        seq = [colors[i] for i in g]
        out.append(
            tuple(s for s in seq if s is not None)
            if len(g) >= 2 and all(s is not None for s in seq)
            else None
        )
    return out


def count_color_repeats(
    record: KhipuRecord, colors: Sequence[str | None], exclude_uniform: bool = False
) -> int:
    """Pairs of groups with identical, complete color sequences.

    ``exclude_uniform`` ignores single-color groups: their "repetition" is fully
    explained by color composition and carries no ordering information.
    """
    seqs = _group_color_seqs(record, colors)
    if exclude_uniform:
        seqs = [s if s is not None and len(set(s)) > 1 else None for s in seqs]
    return sum(1 for a, b in combinations(seqs, 2) if a is not None and a == b)


def repeated_groups(record: KhipuRecord) -> list[GroupRepeat]:
    out: list[GroupRepeat] = []
    cseq = _group_color_seqs(record, record.colors)
    vseq: list[tuple[float, ...] | None] = []
    for g in record.groups:
        v = record.values[list(g)]
        vseq.append(tuple(v.tolist()) if len(g) >= 2 and not np.isnan(v).any() else None)
    for a, b in combinations(range(len(record.groups)), 2):
        if cseq[a] is not None and cseq[a] == cseq[b]:
            out.append(GroupRepeat(a, b, "color"))
        if vseq[a] is not None and vseq[a] == vseq[b]:
            out.append(GroupRepeat(a, b, "value"))
    return out


def permute_colors(colors: Sequence[str | None], g: np.random.Generator) -> list[str | None]:
    out = list(colors)
    idx = [i for i, c in enumerate(colors) if c is not None]
    shuffled = [colors[i] for i in g.permutation(idx)]
    for i, c in zip(idx, shuffled, strict=True):
        out[i] = c
    return out


def permute_within_groups(
    record: KhipuRecord, colors: Sequence[str | None], g: np.random.Generator
) -> list[str | None]:
    """Shuffle present colors inside each validated group (missing ones fixed).

    Preserves every group's color composition and destroys only the order
    within groups. Cords outside validated groups are left untouched.
    """
    out = list(colors)
    for grp in record.groups:
        idx = [i for i in grp if colors[i] is not None]
        shuffled = [colors[i] for i in g.permutation(idx)]
        for i, c in zip(idx, shuffled, strict=True):
            out[i] = c
    return out


def group_color_repeat_test(
    record: KhipuRecord, n_resamples: int = 199, seed: int | None = 0
) -> NullTest | None:
    observed = count_color_repeats(record, record.colors)
    if len(record.groups) < 2:
        return None

    def draw(g: np.random.Generator) -> float:
        return float(count_color_repeats(record, permute_colors(record.colors, g)))

    return null_test(float(observed), monte_carlo(draw, n_resamples, seed), "greater")


def cluster_labels(matrix: np.ndarray, n_clusters: int) -> list[int]:
    """Average-linkage clusters on standardized rows. Returns 1-based labels."""
    if matrix.shape[0] < 2:
        return [1] * matrix.shape[0]
    z = linkage(matrix, method="average", metric="euclidean")
    return [int(x) for x in fcluster(z, t=n_clusters, criterion="maxclust")]
