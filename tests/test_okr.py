"""OKR adapter tests on a synthetic release (invented values), plus a real-data
reproduction test when the public release has been fetched."""

import json
import sqlite3
from pathlib import Path

import polars as pl
import pytest

from kryvanta.data.sqlite import file_sha256
from kryvanta.ingest.corpus import load_corpus
from kryvanta.ingest.okr import _color, _num, _value, compare_with_export, load_okr_corpus
from tests.conftest import REAL_DB

REPO = Path(__file__).resolve().parents[1]
REAL_OKR = REPO / "data/raw/okr/extracted/open-khipu-repository-2.1.0/data"

DDL = """
CREATE TABLE khipu_main(KHIPU_ID INTEGER, OKR_NUM TEXT, INVESTIGATOR_NUM TEXT, PROVENANCE TEXT, MUSEUM_NAME TEXT);
CREATE TABLE primary_cord(KHIPU_ID INTEGER, PCORD_ID INTEGER);
CREATE TABLE cord(KHIPU_ID INTEGER, CORD_ID INTEGER, CORD_LEVEL INTEGER, CORD_ORDINAL, ATTACH_POS, CORD_LENGTH,
  CLUSTER_ID INTEGER, PENDANT_FROM INTEGER, INVESTIGATOR_CORD_NUM);
CREATE TABLE cord_cluster(KHIPU_ID INTEGER, CLUSTER_ID INTEGER, ORDINAL, START_POSITION);
CREATE TABLE knot(KNOT_ID INTEGER, CORD_ID INTEGER, CLUSTER_ID INTEGER, TYPE_CODE TEXT, knot_value_type,
  KNOT_ORDINAL, NUM_TURNS);
CREATE TABLE knot_cluster(CLUSTER_ID INTEGER, CORD_ID INTEGER, START_POS, END_POS, NUM_KNOTS, TOTAL_VALUE);
CREATE TABLE ascher_cord_color(color_id INTEGER, KHIPU_ID INTEGER, CORD_ID INTEGER, PCORD_FLAG INTEGER,
  FULL_COLOR TEXT, COLOR_CD_1 TEXT, OPERATOR_1 TEXT, COLOR_CD_2 TEXT, OPERATOR_2 TEXT, COLOR_CD_3 TEXT,
  OPERATOR_3 TEXT, COLOR_CD_4 TEXT, OPERATOR_4 TEXT, COLOR_CD_5 TEXT, OPERATOR_5 TEXT, RANGE_BEG, RANGE_END);
CREATE TABLE ascher_color_dc(AS_COLOR_CD TEXT, COLOR_DESCR TEXT, R_DEC REAL, G_DEC REAL, B_DEC REAL);
"""


def _db(path: Path, okr_num: bool) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    ddl = DDL if okr_num else DDL.replace("OKR_NUM TEXT, ", "")
    conn.executescript(ddl)
    conn.execute("INSERT INTO ascher_color_dc VALUES ('W','white',1,1,1)")
    return conn


@pytest.fixture
def release(tmp_path: Path) -> Path:
    root = tmp_path / "data"
    okr = _db(root / "khipu.db", okr_num=True)
    okr.execute("INSERT INTO khipu_main VALUES (1000001,'KH0100','UR100','Ica','M')")
    okr.execute("INSERT INTO primary_cord VALUES (1000001, 900)")
    okr.execute("INSERT INTO cord_cluster VALUES (1000001, 50, 1, 2.0)")
    cords = [
        # id, level, ordinal, attach, length (text on purpose), pendant_from
        (1, 1, 1, 0, "20", 900),
        (2, 1, 2, 0, "-1", 900),  # non-positive length -> incident
        (3, 2, 1, 0, "5", 1),  # subsidiary -> excluded
        (4, 1, 3, 0, "bad", 777),  # unparseable length -> NULL; unresolved parent
        (5, 1, 4, 0, "12", 900),
    ]
    for cid, lvl, o, a, ln, pf in cords:
        okr.execute(
            "INSERT INTO cord VALUES (1000001,?,?,?,?,?,50,?,?)", (cid, lvl, o, a, ln, pf, o)
        )
    okr.executemany(
        "INSERT INTO knot_cluster VALUES (?,?,0,5,?,999)", [(10, 1, 2), (20, 2, 1), (40, 4, 2)]
    )
    knots = [
        (1, 1, 10, "S", 10, 1),
        (2, 1, 10, "L", 3, 2),  # cord 1 -> 13
        (3, 2, 20, "S", 0, 1),  # zero contribution -> NULL value
        (4, 4, 40, "S", 100, 1),
        (5, 4, 41, "S", 100, 2),  # orphan cluster 41 -> outside accepted table
    ]
    okr.executemany("INSERT INTO knot VALUES (?,?,?,?,?,?,0)", knots)
    colors = [
        (1, 1, 0, "AB:W ", 0.0),  # trailing space trimmed
        (2, 2, 0, "DB :W", 0.0),  # inner space kept
        (3, 4, 0, "W", 0.0),
        (4, 4, 0, None, 5.0),  # missing expression -> incomplete, keeps "W"
        (5, 5, 0, "KB", 5.0),
        (6, 5, 0, "W", 0.0),  # interval order: W then KB
        (7, 5, 1, "AB", 0.0),  # primary cord color row ignored
    ]
    okr.executemany(
        "INSERT INTO ascher_cord_color(color_id,KHIPU_ID,CORD_ID,PCORD_FLAG,FULL_COLOR,RANGE_BEG)"
        " VALUES (?,1000001,?,?,?,?)",
        colors,
    )
    okr.commit()
    okr.close()

    as1 = _db(root / "KH0002_0010" / "AS1-AS9.db", okr_num=False)
    as1.execute("INSERT INTO khipu_main VALUES (1000662,'AS001','x','NMAI')")
    as1.execute("INSERT INTO primary_cord VALUES (1000662, 800)")
    as1.execute("INSERT INTO cord VALUES (1000662, 7, 1, 1, 0, 9, NULL, 800, 1)")
    as1.commit()
    as1.close()
    (root / "okr-kh-numbers.csv").write_text(
        "﻿OKR Number,Other Names,Collection / Location,City / State,Country,Collection Number,"
        "Comments,KH Issue Date\nKH0002,AS001,NMAI,,,,,\nKH0100,UR100,M,,,,,\n",
        encoding="utf-8",
    )
    return root


def test_helpers_never_invent_zero() -> None:
    assert _num("bad") is None and _num(None) is None and _num("2.5") == 2.5
    assert _value([]) == (None, None, "sin_nudos_registrados")
    assert _value([{"knot_value_type": 0}])[2] == "valor_de_nudo_cero_o_no_valido"
    assert _color([]) == (None, "sin_registro_color")


def test_adapter_reproduces_export_rules(release: Path) -> None:
    before = {p: file_sha256(p) for p in release.rglob("*.db")}
    corpus = load_okr_corpus(release)
    assert {p: file_sha256(p) for p in release.rglob("*.db")} == before  # read-only
    cords = {r["cord_id_fuente"]: r for r in corpus.cords.to_dicts()}
    assert set(cords) == {1, 2, 4, 5, 7}  # level-2 cord excluded
    assert cords[1]["valor"] == 13 and cords[1]["color"] == "AB:W"
    assert (
        cords[2]["valor"] is None and cords[2]["estado_valor"] == "valor_de_nudo_cero_o_no_valido"
    )
    assert cords[2]["color"] == "DB :W"
    assert json.loads(cords[2]["incidencias_json"]) == ["NONPOSITIVE_LENGTH"]
    assert cords[4]["longitud_cm"] is None
    assert cords[4]["estado_valor"] == "nudos_fuera_de_tabla_aceptada"
    assert cords[4]["valor"] is None and cords[4]["valor_parcial"] == 100
    assert cords[4]["n_nudos"] == 1 and cords[4]["n_nudos_fuente"] == 2
    assert cords[4]["conexion_estado"] == "unresolved"
    assert cords[4]["color"] == "W" and cords[4]["estado_color"] == "sin_codigo_completo"
    assert cords[5]["color"] == "W | KB" and cords[5]["estado_color"] == "varios_codigos"
    assert cords[7]["valor"] is None and cords[7]["estado_color"] == "sin_registro_color"
    kh = dict(zip(corpus.sources["fuente_uid"], corpus.sources["codigo_kh"], strict=True))
    assert kh["as1_as9:khipu:1000662"] == "KH0002"  # mapped through the catalog
    assert corpus.knots.filter(pl.col("cuerda_uid") == "okr:cord:4").height == 1


def test_compare_with_itself_agrees(release: Path) -> None:
    corpus = load_okr_corpus(release)
    report = compare_with_export(corpus, corpus)
    assert report["cords_only_in_export"] == 0
    assert all(v == 1.0 for v in report["agreement"].values())


@pytest.mark.realdata
@pytest.mark.skipif(not (REAL_OKR / "khipu.db").is_file(), reason="run make okr-fetch first")
def test_public_release_reproduces_export_exactly() -> None:
    assert REAL_DB is not None
    export = load_corpus(REAL_DB)
    sources = json.loads(export.metadata["sha256_entradas"])
    assert file_sha256(REAL_OKR / "khipu.db") == sources["okr"]
    assert file_sha256(REAL_OKR / "KH0002_0010" / "AS1-AS9.db") == sources["as1_as9"]
    report = compare_with_export(load_okr_corpus(REAL_OKR), export)
    assert report["cords_only_in_export"] == 0
    assert report["kh_only_in_export"] == []
    assert all(v == 1.0 for v in report["agreement"].values()), report["agreement"]


def test_workspace_can_analyse_the_okr_source(release: Path, tmp_path: Path) -> None:
    from kryvanta.config import Settings
    from kryvanta.services.workspace import Workspace

    ws = Workspace.from_settings(
        Settings(data_source="okr", okr_dir=release, results_dir=tmp_path / "r")
    )
    assert ws.source == "okr"
    assert set(ws.records) == {"KH0100", "KH0002"}
    assert ws.provenance()["data_source"] == "okr"
    assert ws.features.standardized.shape[0] == 2
