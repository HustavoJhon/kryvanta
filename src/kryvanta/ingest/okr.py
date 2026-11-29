"""Build a ``Corpus`` directly from the public Open Khipu Repository release.

Input: the ``data/`` directory of ``open-khipu-repository-2.1.0.zip`` (Zenodo,
DOI 10.5281/zenodo.18025748), containing ``khipu.db``,
``KH0002_0010/AS1-AS9.db`` and ``okr-kh-numbers.csv``. Files are opened
read-only and immutable.

The rules reproduce those documented by the curated export (its LEEME):

* only pendant cords with ``CORD_LEVEL = 1``;
* ``posicion = CORD_ORDINAL`` and ``posicion_cm = ATTACH_POS`` as observed;
* accepted knots: those whose ``CLUSTER_ID`` is a ``knot_cluster`` of the same
  cord. Knots pointing to a missing cluster (orphans, e.g. duplicated rows) are
  "outside the accepted table": the cord gets ``valor`` NULL with status
  ``nudos_fuera_de_tabla_aceptada`` and ``valor_parcial`` = sum of accepted knots;
* ``valor = Σ knot.knot_value_type`` of accepted knots only if the cord has
  knots and every contribution is a positive integer; otherwise NULL with an
  explicit status. ``knot_cluster.TOTAL_VALUE`` is never used;
* ``color``: distinct ``FULL_COLOR`` expressions of the cord's
  ``ascher_cord_color`` rows (``PCORD_FLAG = 0``) in interval order, trimmed at
  the ends (inner spaces kept), joined by ``" | "``; never sorted or simplified.

What the public release does NOT contain, and therefore cannot be reproduced:
the curatorial selection of 600 units, the QU unit codes and multi-KH units,
the group-ownership controls and the curators' incident codes. Here every KH
record is its own unit and partition (``codigo_qu = grupo_particion = KH``).
Differences against the export are measured by ``compare_with_export``.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import polars as pl

from kryvanta.data.sqlite import connect_readonly, file_sha256
from kryvanta.errors import NotFoundError
from kryvanta.ingest.corpus import Corpus
from kryvanta.ingest.schema import REQUIRED_COLUMNS

OKR_FILES = {
    "okr": "khipu.db",
    "as1_as9": "KH0002_0010/AS1-AS9.db",
    "catalog": "okr-kh-numbers.csv",
}


@dataclass(frozen=True)
class OkrPaths:
    root: Path

    def file(self, key: str) -> Path:
        path = self.root / OKR_FILES[key]
        if not path.is_file():
            raise NotFoundError("OKR release file not found", details={"path": str(path)})
        return path


def _rows(conn: sqlite3.Connection, sql: str) -> list[dict[str, Any]]:
    cur = conn.execute(sql)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def _catalog(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _kh_for_as1_as9(catalog: list[dict[str, str]], investigator: str) -> str | None:
    """AS1-AS9.db has no OKR_NUM: map its investigator number via the catalog."""
    target = investigator.strip().upper()
    for row in catalog:
        names = {t.strip().upper() for t in re.split(r"[,;/]", row["Other Names"])}
        if target in names:
            return row["OKR Number"]
    return None


def _num(x: Any) -> float | None:
    """Numeric value of a cell. SQLite columns in the OKR release are loosely
    typed (some numeric cells hold text); unparseable text becomes None, never 0."""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, int | float):
        return float(x)
    try:
        return float(str(x).strip())
    except ValueError:
        return None


def _int(x: Any) -> int | None:
    v = _num(x)
    return int(v) if v is not None and v.is_integer() else None


def _value(knots: list[dict[str, Any]]) -> tuple[int | None, int | None, str]:
    if not knots:
        return None, None, "sin_nudos_registrados"
    contrib = [_num(k["knot_value_type"]) for k in knots]
    numeric = [c for c in contrib if c is not None]
    partial = int(sum(numeric)) if numeric else None
    if all(c is not None and c > 0 and c.is_integer() for c in contrib):
        return int(sum(c for c in contrib if c is not None)), partial, "suma_de_valores_registrados"
    return None, partial, "valor_de_nudo_cero_o_no_valido"


def _color(records: list[dict[str, Any]]) -> tuple[str | None, str]:
    if not records:
        return None, "sin_registro_color"
    ordered = sorted(
        records, key=lambda r: (_num(r["RANGE_BEG"]) is None, _num(r["RANGE_BEG"]) or 0.0)
    )
    exprs: list[str] = []
    incomplete = False
    for r in ordered:
        fc = r["FULL_COLOR"]
        if fc is None or not str(fc).strip():
            # The export keeps the available expressions and flags the cord as
            # incomplete instead of dropping its color (verified cord by cord).
            incomplete = True
            continue
        # The export trims leading/trailing whitespace of each expression but keeps
        # inner spacing as observed (e.g. "DB :W"); verified cord by cord.
        fc = str(fc).strip()
        if fc not in exprs:
            exprs.append(fc)
    color = " | ".join(exprs) or None
    if incomplete:
        return color, "sin_codigo_completo"
    return color, ("un_codigo" if len(exprs) == 1 else "varios_codigos")


def _load_source(
    db: Path, source: str, catalog: list[dict[str, str]]
) -> dict[str, list[dict[str, Any]]]:
    with connect_readonly(db) as conn:
        has_okr_num = "OKR_NUM" in {r[1] for r in conn.execute("PRAGMA table_info(khipu_main)")}
        khipus = _rows(conn, "SELECT * FROM khipu_main")
        cords = _rows(conn, "SELECT * FROM cord WHERE CORD_LEVEL = 1")
        clusters = {r["CLUSTER_ID"]: r for r in _rows(conn, "SELECT * FROM cord_cluster")}
        knots = _rows(conn, "SELECT * FROM knot")
        kclusters = _rows(conn, "SELECT * FROM knot_cluster")
        colors = _rows(conn, "SELECT * FROM ascher_cord_color WHERE PCORD_FLAG = 0")
        pcords = {r["PCORD_ID"] for r in _rows(conn, "SELECT PCORD_ID FROM primary_cord")}

    out: dict[str, list[dict[str, Any]]] = {
        k: [] for k in ("quipus", "fuentes", "cuerdas", "grupos", "nudos", "colores")
    }
    kh_of: dict[int, str] = {}
    for k in khipus:
        kh = (k.get("OKR_NUM") if has_okr_num else None) or _kh_for_as1_as9(
            catalog, str(k.get("INVESTIGATOR_NUM") or "")
        )
        if not kh:
            continue
        kh_of[k["KHIPU_ID"]] = kh
        uid = f"{source}:khipu:{k['KHIPU_ID']}"
        out["fuentes"].append(
            {
                "fuente_uid": uid,
                "fuente": source,
                "codigo_kh": kh,
                "khipu_id_fuente": k["KHIPU_ID"],
                "alias_fuente": k.get("INVESTIGATOR_NUM"),
            }
        )
        out["quipus"].append(
            {
                "codigo_qu": kh,
                "codigos_kh": kh,
                "alias": k.get("INVESTIGATOR_NUM"),
                "museo": k.get("MUSEUM_NAME"),
                "procedencia": k.get("PROVENANCE"),
                "disponibilidad_origen": "OKR 2.1.0",
                "fuente_uid": uid,
            }
        )

    knots_by_cord: dict[int, list[dict[str, Any]]] = {}
    for kn in sorted(knots, key=lambda r: (r["CORD_ID"], _num(r["KNOT_ORDINAL"]) or 0)):
        knots_by_cord.setdefault(kn["CORD_ID"], []).append(kn)
    colors_by_cord: dict[int, list[dict[str, Any]]] = {}
    for col in colors:
        colors_by_cord.setdefault(col["CORD_ID"], []).append(col)

    clusters_of_cord: dict[int, set[Any]] = {}
    for kc in kclusters:
        clusters_of_cord.setdefault(kc["CORD_ID"], set()).add(kc["CLUSTER_ID"])

    kept: set[int] = set()
    accepted_ids: set[Any] = set()
    for c in cords:
        kh = kh_of.get(c["KHIPU_ID"])
        if kh is None:
            continue
        kept.add(c["CORD_ID"])
        all_knots = knots_by_cord.get(c["CORD_ID"], [])
        own = clusters_of_cord.get(c["CORD_ID"], set())
        cord_knots = [k for k in all_knots if k["CLUSTER_ID"] in own]
        accepted_ids.update(k["KNOT_ID"] for k in cord_knots)
        valor, parcial, estado_valor = _value(cord_knots)
        if len(cord_knots) < len(all_knots):
            valor, estado_valor = None, "nudos_fuera_de_tabla_aceptada"
        color, estado_color = _color(colors_by_cord.get(c["CORD_ID"], []))
        cl = clusters.get(c["CLUSTER_ID"])
        incid = []
        length = _num(c["CORD_LENGTH"])
        if length is not None and length <= 0:
            incid.append("NONPOSITIVE_LENGTH")
        connected = c["PENDANT_FROM"] in pcords
        if not connected:
            incid.append("UNRESOLVED_PARENT")
        out["cuerdas"].append(
            {
                "cuerda_uid": f"{source}:cord:{c['CORD_ID']}",
                "codigo_qu": kh,
                "fuente_uid": f"{source}:khipu:{c['KHIPU_ID']}",
                "cord_id_fuente": c["CORD_ID"],
                "posicion": _int(c["CORD_ORDINAL"]),
                "numero_investigador": _int(c["INVESTIGATOR_CORD_NUM"]),
                "posicion_cm": _num(c["ATTACH_POS"]),
                "longitud_cm": length,
                "nivel": 1,
                "grupo_uid": f"{source}:cord_group:{c['CLUSTER_ID']}" if cl else None,
                "grupo_ordinal": _int(cl["ORDINAL"]) if cl else None,
                "grupo_inicio_cm": _num(cl["START_POSITION"]) if cl else None,
                "color": color,
                "estado_color": estado_color,
                "valor": valor,
                "valor_parcial": parcial,
                "estado_valor": estado_valor,
                "n_nudos": len(cord_knots),
                "n_nudos_fuente": len(all_knots),
                "n_registros_color": len(colors_by_cord.get(c["CORD_ID"], [])),
                "n_registros_color_fuente": len(colors_by_cord.get(c["CORD_ID"], [])),
                "conexion_estado": "primary" if connected else "unresolved",
                "grupo_particion": kh,
                "incidencias_json": json.dumps(incid),
            }
        )
    for kn in knots:
        if kn["KNOT_ID"] in accepted_ids:
            out["nudos"].append(
                {
                    "nudo_uid": f"{source}:knot:{kn['KNOT_ID']}",
                    "cuerda_uid": f"{source}:cord:{kn['CORD_ID']}",
                    "grupo_nudos_uid": f"{source}:knot_cluster:{kn['CLUSTER_ID']}"
                    if kn["CLUSTER_ID"]
                    else None,
                    "tipo": kn["TYPE_CODE"],
                    "valor_fuente": _int(kn["knot_value_type"]),
                    "vueltas": _num(kn["NUM_TURNS"]),
                    "ordinal": _int(kn["KNOT_ORDINAL"]),
                }
            )
    for kc in kclusters:
        if kc["CORD_ID"] in kept:
            out["grupos"].append(
                {
                    "grupo_nudos_uid": f"{source}:knot_cluster:{kc['CLUSTER_ID']}",
                    "cuerda_uid": f"{source}:cord:{kc['CORD_ID']}",
                    "inicio_cm": _num(kc["START_POS"]),
                    "fin_cm": _num(kc["END_POS"]),
                    "n_nudos_fuente": _int(kc["NUM_KNOTS"]),
                }
            )
    for col in colors:
        if col["CORD_ID"] in kept:
            out["colores"].append(
                {
                    "color_uid": f"{source}:ascher_cord_color:{col['color_id']}",
                    "cuerda_uid": f"{source}:cord:{col['CORD_ID']}",
                    "codigo": col["FULL_COLOR"],
                    "inicio_cm": _num(col["RANGE_BEG"]),
                    "fin_cm": _num(col["RANGE_END"]),
                    "componentes_json": json.dumps(
                        {f"COLOR_CD_{i}": col.get(f"COLOR_CD_{i}") for i in range(1, 6)}
                        | {f"OPERATOR_{i}": col.get(f"OPERATOR_{i}") for i in range(1, 6)}
                    ),
                }
            )
    return out


def _frame(rows: list[dict[str, Any]], table: str) -> pl.DataFrame:
    cols = REQUIRED_COLUMNS[table]
    if not rows:
        return pl.DataFrame({c: [] for c in cols})
    return pl.DataFrame([{c: r.get(c) for c in cols} for r in rows], infer_schema_length=None)


def load_okr_corpus(root: Path) -> Corpus:
    """Corpus from the public OKR release (``root`` = the release's ``data/`` dir)."""
    paths = OkrPaths(root)
    catalog = _catalog(paths.file("catalog"))
    parts = [_load_source(paths.file(k), k, catalog) for k in ("okr", "as1_as9")]

    def merged(key: str) -> list[dict[str, Any]]:
        return [r for p in parts for r in p[key]]

    cords = merged("cuerdas")
    per_unit: dict[str, int] = {}
    for c in cords:
        per_unit[c["codigo_qu"]] = per_unit.get(c["codigo_qu"], 0) + 1
    quipus = []
    seen: set[str] = set()
    for i, q in enumerate(sorted(merged("quipus"), key=lambda r: r["codigo_qu"]), start=1):
        if q["codigo_qu"] in seen:  # duplicated KH records in khipu_main: keep the first
            continue
        seen.add(q["codigo_qu"])
        quipus.append(q | {"ordinal": i, "cuerdas_colgantes": per_unit.get(q["codigo_qu"], 0)})
    unit_sources = [
        {
            "codigo_qu": f["codigo_kh"],
            "fuente_uid": f["fuente_uid"],
            "codigo_kh": f["codigo_kh"],
            "etiqueta": f["codigo_kh"],
        }
        for f in merged("fuentes")
    ]
    h = hashlib.sha256()
    for key in ("okr", "as1_as9", "catalog"):
        h.update(file_sha256(paths.file(key)).encode())
    with connect_readonly(paths.file("okr")) as conn:
        catalog_colors = _rows(
            conn,
            "SELECT AS_COLOR_CD AS codigo, COLOR_DESCR AS descripcion, "
            "R_DEC AS r, G_DEC AS g, B_DEC AS b FROM ascher_color_dc",
        )
    return Corpus(
        path=paths.file("okr"),
        sha256=h.hexdigest(),
        metadata={
            "version": "okr-2.1.0",
            "version_okr": "2.1.0",
            "fuente_publica": "https://doi.org/10.5281/zenodo.18025748",
            "licencia_original": (root.parent / "LICENSE").read_text(encoding="utf-8")
            if (root.parent / "LICENSE").is_file()
            else "MIT (repository LICENSE); Zenodo data license: Other (Open)",
        },
        quipus=_frame(quipus, "quipus"),
        sources=_frame(merged("fuentes"), "fuentes_quipu"),
        unit_sources=_frame(unit_sources, "unidad_fuente"),
        cords=_frame(cords, "cuerdas"),
        knot_clusters=_frame(merged("grupos"), "grupos_nudos"),
        knots=_frame(merged("nudos"), "nudos"),
        colors=_frame(merged("colores"), "colores"),
        color_catalog=_frame(catalog_colors, "catalogo_colores"),
        dictionary=pl.DataFrame({"tabla": [], "campo": [], "descripcion": []}),
    )


def compare_with_export(okr: Corpus, export: Corpus) -> dict[str, Any]:
    """Cord-by-cord agreement on the KH records present in both corpora."""
    kh_export = set(export.sources["codigo_kh"].to_list())
    kh_okr = set(okr.sources["codigo_kh"].to_list())
    common = kh_export & kh_okr
    cols = [
        "cuerda_uid",
        "posicion",
        "posicion_cm",
        "valor",
        "estado_valor",
        "color",
        "estado_color",
    ]
    e = export.cords.select(cols)
    o = okr.cords.select(cols)
    j = e.join(o, on="cuerda_uid", how="full", suffix="_okr", coalesce=True)
    in_both = j.filter(pl.col("posicion").is_not_null() & pl.col("posicion_okr").is_not_null())

    def agree(col: str) -> float:
        a, b = in_both[col], in_both[f"{col}_okr"]
        same = (a == b) | (a.is_null() & b.is_null())
        share = same.fill_null(False).cast(pl.Float64).mean()
        return float(share) if in_both.height and isinstance(share, float) else float("nan")

    only_export = j.filter(
        pl.col("posicion_okr").is_null() & pl.col("posicion").is_not_null()
    ).height
    only_okr = j.filter(pl.col("posicion").is_null() & pl.col("posicion_okr").is_not_null()).height
    mismatch_examples = (
        in_both.filter(
            (pl.col("valor") != pl.col("valor_okr")) | (pl.col("color") != pl.col("color_okr"))
        )
        .head(10)
        .to_dicts()
    )
    return {
        "kh_in_export": len(kh_export),
        "kh_in_okr": len(kh_okr),
        "kh_common": len(common),
        "kh_only_in_okr": sorted(kh_okr - kh_export)[:50],
        "n_kh_only_in_okr": len(kh_okr - kh_export),
        "kh_only_in_export": sorted(kh_export - kh_okr),
        "cords_in_both": in_both.height,
        "cords_only_in_export": only_export,
        "cords_only_in_okr": only_okr,
        "agreement": {c: agree(c) for c in cols[1:]},
        "mismatch_examples": mismatch_examples,
    }
