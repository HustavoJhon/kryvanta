"""Load the source SQLite into typed, immutable in-memory tables.

Rules enforced here (see docs/DATA.md):

* The file is opened read-only and immutable; nothing is written next to it.
* NULL stays NULL (polars ``null``). It is never coerced to 0 or "".
* Color strings are preserved verbatim, including operators and spacing.
* ``posicion`` (ordinal) and ``posicion_cm`` (physical) are separate columns.
* Canonical cord order is (codigo_qu, codigo_kh, posicion, cuerda_uid).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import polars as pl

from kryvanta.data.sqlite import connect_readonly, file_sha256
from kryvanta.errors import ValidationError
from kryvanta.ingest.schema import REQUIRED_COLUMNS

CORD_ORDER = ("codigo_qu", "codigo_kh", "posicion", "cuerda_uid")


def _read_table(conn: sqlite3.Connection, table: str) -> pl.DataFrame:
    cur = conn.execute(f'SELECT * FROM "{table}"')  # table names come from REQUIRED_COLUMNS
    columns = [d[0] for d in cur.description]
    rows = cur.fetchall()
    return pl.DataFrame(
        [tuple(r) for r in rows], schema=columns, orient="row", infer_schema_length=None
    )


def _check_schema(conn: sqlite3.Connection) -> None:
    missing: dict[str, object] = {}
    for table, cols in REQUIRED_COLUMNS.items():
        present = {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')}
        if not present:
            missing[table] = ["<table missing>"]
        elif lacking := [c for c in cols if c not in present]:
            missing[table] = lacking
    if missing:
        raise ValidationError("Source SQLite does not match expected schema", details=missing)


@dataclass(frozen=True)
class Corpus:
    """All source tables plus provenance. Treat every frame as read-only."""

    path: Path
    sha256: str
    metadata: dict[str, str]
    quipus: pl.DataFrame
    sources: pl.DataFrame
    unit_sources: pl.DataFrame
    cords: pl.DataFrame
    knot_clusters: pl.DataFrame
    knots: pl.DataFrame
    colors: pl.DataFrame
    color_catalog: pl.DataFrame
    dictionary: pl.DataFrame = field(repr=False)

    @cached_property
    def cords_ordered(self) -> pl.DataFrame:
        """Cords joined with their KH code, in canonical sequence order."""
        kh = self.sources.select("fuente_uid", "codigo_kh")
        return (
            self.cords.join(kh, on="fuente_uid", how="left")
            .with_columns(
                pl.col("incidencias_json").str.json_decode(pl.List(pl.String)).alias("incidencias")
            )
            .sort(list(CORD_ORDER), nulls_last=True)
        )

    @property
    def summary(self) -> dict[str, int]:
        return {
            "quipus": self.quipus.height,
            "sources": self.sources.height,
            "cords": self.cords.height,
            "knots": self.knots.height,
            "knot_clusters": self.knot_clusters.height,
            "color_records": self.colors.height,
        }


def load_corpus(path: Path) -> Corpus:
    with connect_readonly(path) as conn:
        _check_schema(conn)
        t = {name: _read_table(conn, name) for name in REQUIRED_COLUMNS}
    meta = dict(zip(t["metadatos"]["clave"], t["metadatos"]["valor"], strict=True))
    return Corpus(
        path=path.resolve(),
        sha256=file_sha256(path),
        metadata={str(k): str(v) for k, v in meta.items()},
        quipus=t["quipus"].sort("ordinal"),
        sources=t["fuentes_quipu"],
        unit_sources=t["unidad_fuente"],
        cords=t["cuerdas"],
        knot_clusters=t["grupos_nudos"],
        knots=t["nudos"],
        colors=t["colores"],
        color_catalog=t["catalogo_colores"],
        dictionary=t["diccionario"],
    )
