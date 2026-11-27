import sqlite3
from pathlib import Path

import polars as pl
import pytest

from kryvanta.data.sqlite import file_sha256
from kryvanta.errors import ValidationError
from kryvanta.ingest.corpus import Corpus, load_corpus
from kryvanta.ingest.validate import summarize, validate_corpus


def test_load_summary(sample_corpus: Corpus) -> None:
    assert sample_corpus.summary["quipus"] == 3
    assert sample_corpus.summary["cords"] == 13
    assert sample_corpus.metadata["version"] == "synthetic"


def test_nulls_are_preserved(sample_corpus: Corpus) -> None:
    cords = sample_corpus.cords
    no_value = cords.filter(pl.col("color") == "AB:W")
    assert no_value["valor"].to_list() == [None]  # NULL, not 0
    assert cords.filter(pl.col("color").is_null())["valor"].to_list() == [105]


def test_color_strings_verbatim(sample_corpus: Corpus) -> None:
    colors = set(sample_corpus.cords["color"].drop_nulls().to_list())
    assert {"AB:W", "KB | W"} <= colors


def test_canonical_order(sample_corpus: Corpus) -> None:
    o = sample_corpus.cords_ordered
    keys = o.select("codigo_qu", "codigo_kh", "posicion", "cuerda_uid").rows()
    assert keys == sorted(keys)
    assert o.filter(pl.col("codigo_qu") == "QU0003")["codigo_kh"].unique().sort().to_list() == [
        "KH0003",
        "KH0004",
    ]


def test_load_does_not_modify_file(sample_db: Path) -> None:
    before = file_sha256(sample_db)
    load_corpus(sample_db)
    assert file_sha256(sample_db) == before


def test_schema_mismatch(tmp_path: Path) -> None:
    db = tmp_path / "bad.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE quipus (codigo_qu TEXT)")
    conn.close()
    with pytest.raises(ValidationError) as exc:
        load_corpus(db)
    assert "cuerdas" in exc.value.details


def test_validation_on_synthetic(sample_corpus: Corpus) -> None:
    checks = {c.id: c for c in validate_corpus(sample_corpus)}
    # Documented counts are about the real dataset, so they fail here.
    assert checks["units.count"].status == "fail"
    # Structural invariants hold for the synthetic builder.
    for cid in ("value.null_semantics", "value.rederived", "ref.knots", "partition.unit_1to1"):
        assert checks[cid].status == "pass", checks[cid]
    assert checks["seq.duplicate_ordinals"].observed == 1
    assert checks["seq.ordinal_gaps"].observed == 1
    assert checks["partition.multi_kh"].observed == 1


@pytest.mark.realdata
def test_real_dataset_validates(real_corpus: Corpus) -> None:
    checks = validate_corpus(real_corpus)
    failed = [c for c in checks if c.status == "fail"]
    assert failed == [], failed
    assert summarize(checks)["fail"] == 0
    assert real_corpus.metadata["version_okr"] == "2.1.0"
