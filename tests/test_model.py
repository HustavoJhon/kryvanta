import math

import pytest

from kryvanta.core.model import build_records, records_frame
from kryvanta.ingest.corpus import Corpus


def test_records_per_kh(sample_corpus: Corpus) -> None:
    recs = build_records(sample_corpus)
    assert set(recs) == {"KH0001", "KH0002", "KH0003", "KH0004"}
    assert recs["KH0003"].qu == recs["KH0004"].qu == "QU0003"
    assert recs["KH0003"].partition == "KH0003+KH0004"


def test_values_keep_missing_as_nan(sample_corpus: Corpus) -> None:
    r = build_records(sample_corpus)["KH0001"]
    assert math.isnan(r.values[4])  # AB:W cord without value
    assert r.values[5] == 105.0
    assert r.colors[5] is None  # cord without color record
    assert r.value_completeness == pytest.approx(5 / 6)


def test_groups_and_quality(sample_corpus: Corpus) -> None:
    recs = build_records(sample_corpus)
    assert recs["KH0001"].groups == ((0, 1, 2), (3, 4, 5))
    assert recs["KH0002"].duplicate_ordinals == 1
    assert recs["KH0002"].ordinal_gaps == 1


def test_records_frame(sample_corpus: Corpus) -> None:
    df = records_frame(build_records(sample_corpus))
    assert df.height == 4
    assert {"kh", "value_completeness", "ordinal_gaps"} <= set(df.columns)
