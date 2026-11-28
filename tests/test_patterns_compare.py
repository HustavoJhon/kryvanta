import math

import numpy as np

from kryvanta.core import compare, patterns
from kryvanta.core.model import build_records
from kryvanta.ingest.corpus import Corpus
from tests.test_values_sequences import make_record


def test_ngrams_skip_missing() -> None:
    grams = patterns.ngrams(["A", "B", None, "A", "B"], 2)
    assert grams == [(0, ("A", "B")), (3, ("A", "B"))]


def test_non_overlapping() -> None:
    assert patterns.non_overlapping_count([0, 1, 2, 3], 2) == 2


def test_repeated_motifs_excludes_runs() -> None:
    hits = patterns.repeated_motifs(["A", "B", "A", "B", "W", "W", "W", "W"], 2, 2)
    motifs = {h.motif for h in hits}
    assert ("A", "B") in motifs
    assert ("W", "W") not in motifs


def test_repeated_groups_and_test() -> None:
    rec = make_record([1, 2, 1, 2, 3, 4], groups=[1, 1, 2, 2, 3, 3])
    reps = patterns.repeated_groups(rec)
    assert patterns.GroupRepeat(0, 1, "value") in reps
    # all colors are "W" so every pair of groups repeats in color
    assert sum(r.kind == "color" for r in reps) == 3
    t = patterns.group_color_repeat_test(rec, 49)
    assert t is not None and t.observed == 3


def test_permute_colors_keeps_missing() -> None:
    out = patterns.permute_colors(["A", None, "B"], np.random.default_rng(0))
    assert out[1] is None and sorted(c for c in out if c) == ["A", "B"]


def test_cluster_labels() -> None:
    m = np.array([[0.0, 0], [0.1, 0], [5, 5], [5.1, 5]])
    labels = patterns.cluster_labels(m, 2)
    assert labels[0] == labels[1] != labels[2] == labels[3]


def test_levenshtein() -> None:
    assert compare.levenshtein("kitten", "sitting") == 3
    assert compare.levenshtein([], ["a"]) == 1


def test_features_and_similarity(sample_corpus: Corpus) -> None:
    recs = build_records(sample_corpus)
    fm = compare.feature_matrix(list(recs.values()))
    assert fm.standardized.shape == (4, len(compare.FEATURES))
    assert not np.isnan(fm.standardized).any()
    s = compare.similarity(recs["KH0001"], recs["KH0001"], fm)
    assert s.combined is not None and math.isclose(s.combined, 1.0)
    s2 = compare.similarity(recs["KH0001"], recs["KH0002"], fm)
    assert s2.combined is not None and 0 <= s2.combined < 1
    assert math.isclose(sum(s2.weights.values()), 1.0)


def test_nearest_excludes_self(sample_corpus: Corpus) -> None:
    recs = build_records(sample_corpus)
    fm = compare.feature_matrix(list(recs.values()))
    near = compare.nearest(recs["KH0001"], recs, fm, k=2)
    assert len(near) == 2 and all(s.b != "KH0001" for s in near)


def test_uniform_groups_excluded_and_within_group_shuffle() -> None:
    from kryvanta.core.model import KhipuRecord

    base = make_record([1, 2, 3, 4, 5, 6], groups=[1, 1, 2, 2, 3, 3])
    colors = ("A", "B", "A", "B", "W", "W")
    rec = KhipuRecord(base.kh, base.qu, base.partition, None, None, None, "okr", base.cords)
    assert patterns.count_color_repeats(rec, colors) == 1
    assert patterns.count_color_repeats(rec, colors, exclude_uniform=True) == 1
    uniform = ("W", "W", "W", "W", "A", "B")
    assert patterns.count_color_repeats(rec, uniform) == 1
    assert patterns.count_color_repeats(rec, uniform, exclude_uniform=True) == 0
    shuffled = patterns.permute_within_groups(rec, colors, np.random.default_rng(1))
    for g in rec.groups:
        assert sorted(colors[i] for i in g) == sorted(shuffled[i] or "" for i in g)
