"""Validation of the loaded corpus against the dataset's documented guarantees.

Each check states what the dataset documentation promises and what we observe.
``fail`` means a documented invariant does not hold; ``warn`` flags a known
limitation that analyses must handle (duplicates, gaps, incomplete records).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

import polars as pl

from kryvanta.ingest.corpus import Corpus
from kryvanta.ingest.schema import ColorStatus, ConnectionStatus, ValueStatus

Status = Literal["pass", "warn", "fail"]


@dataclass(frozen=True)
class Check:
    id: str
    description: str
    status: Status
    observed: object
    expected: object | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _eq(cid: str, desc: str, observed: object, expected: object) -> Check:
    return Check(cid, desc, "pass" if observed == expected else "fail", observed, expected)


def _info(cid: str, desc: str, observed: int) -> Check:
    return Check(cid, desc, "warn" if observed else "pass", observed, 0)


def validate_corpus(c: Corpus) -> list[Check]:
    cords = c.cords
    checks: list[Check] = []

    # --- Documented counts (LEEME) ---
    checks.append(_eq("units.count", "Inventory has 600 QU units", c.quipus.height, 600))
    with_cords = cords["codigo_qu"].n_unique()
    checks.append(_eq("units.with_cords", "582 units have exportable pendants", with_cords, 582))
    checks.append(_eq("cords.count", "37,526 pendant cord rows", cords.height, 37526))
    checks.append(
        _eq("cords.level", "All cords are CORD_LEVEL=1", int((cords["nivel"] != 1).sum()), 0)
    )
    complete = cords.filter(
        pl.col("estado_color").is_in([s.value for s in ColorStatus if s.is_complete])
        & pl.col("valor").is_not_null()
        & (pl.col("posicion") > 0)
    ).height
    checks.append(
        _eq(
            "cords.complete_rows",
            "Rows with complete color, value and ordinal > 0",
            complete,
            24680,
        )
    )

    # --- Controlled vocabularies ---
    for col, enum in (
        ("estado_color", ColorStatus),
        ("estado_valor", ValueStatus),
        ("conexion_estado", ConnectionStatus),
    ):
        unknown = sorted(set(cords[col].unique().to_list()) - {e.value for e in enum})
        checks.append(_eq(f"vocab.{col}", f"{col} uses documented values", unknown, []))

    # --- NULL semantics ---
    bad_value = cords.filter(
        (pl.col("estado_valor") == ValueStatus.RECORDED_SUM) != pl.col("valor").is_not_null()
    ).height
    checks.append(
        _eq("value.null_semantics", "valor is set iff estado_valor is a recorded sum", bad_value, 0)
    )
    zero_values = int((cords["valor"] == 0).sum())
    checks.append(_eq("value.no_zero", "No complete value is 0 (NULL is not zero)", zero_values, 0))
    bad_color = cords.filter(
        pl.col("estado_color").is_in([ColorStatus.SINGLE, ColorStatus.MULTIPLE])
        & pl.col("color").is_null()
    ).height
    checks.append(_eq("color.complete_has_code", "Complete color status has a code", bad_color, 0))

    # --- Re-derivation: valor equals the sum of accepted knot contributions ---
    knot_sum = c.knots.group_by("cuerda_uid").agg(
        pl.col("valor_fuente").sum().alias("knot_sum"), pl.len().alias("knot_n")
    )
    derived = cords.filter(pl.col("valor").is_not_null()).join(
        knot_sum, on="cuerda_uid", how="left"
    )
    mismatch = derived.filter(pl.col("knot_sum") != pl.col("valor")).height
    checks.append(_eq("value.rederived", "valor equals Σ knot valor_fuente", mismatch, 0))
    n_mismatch = (
        cords.join(knot_sum, on="cuerda_uid", how="left")
        .filter(pl.col("knot_n").fill_null(0) != pl.col("n_nudos"))
        .height
    )
    checks.append(_eq("knots.count_matches", "n_nudos equals knot rows per cord", n_mismatch, 0))

    # --- Referential integrity ---
    cord_ids = cords["cuerda_uid"]
    for name, frame in (
        ("knots", c.knots),
        ("colors", c.colors),
        ("knot_clusters", c.knot_clusters),
    ):
        orphans = int((~frame["cuerda_uid"].is_in(cord_ids.implode())).sum())
        checks.append(_eq(f"ref.{name}", f"{name} reference existing cords", orphans, 0))
    per_unit = cords.group_by("codigo_qu").len()
    declared = c.quipus.select("codigo_qu", "cuerdas_colgantes").join(
        per_unit, on="codigo_qu", how="left"
    )
    unit_mismatch = declared.filter(
        pl.col("len").fill_null(0) != pl.col("cuerdas_colgantes")
    ).height
    checks.append(
        _eq("units.cord_counts", "quipus.cuerdas_colgantes matches cord rows", unit_mismatch, 0)
    )

    # --- Partition integrity: grupo_particion and QU unit are 1:1 ---
    # A partition may join several KH records (e.g. "KH0074+KH0075") of one unit.
    ordered = c.cords_ordered
    p2u = ordered.group_by("grupo_particion").agg(pl.col("codigo_qu").n_unique().alias("n"))
    u2p = ordered.group_by("codigo_qu").agg(pl.col("grupo_particion").n_unique().alias("n"))
    bad_partitions = int((p2u["n"] > 1).sum()) + int((u2p["n"] > 1).sum())
    checks.append(
        _eq("partition.unit_1to1", "grupo_particion and QU unit map 1:1", bad_partitions, 0)
    )
    multi_kh = int(
        (
            ordered.group_by("grupo_particion").agg(pl.col("codigo_kh").n_unique())["codigo_kh"] > 1
        ).sum()
    )
    checks.append(_info("partition.multi_kh", "Partitions joining several KH records", multi_kh))

    # --- Known limitations (warnings) ---
    dup = ordered.group_by("codigo_qu", "codigo_kh", "posicion").len().filter(pl.col("len") > 1)
    checks.append(_info("seq.duplicate_ordinals", "Repeated ordinals within a KH", dup.height))
    gaps = (
        ordered.group_by("codigo_kh")
        .agg(
            (
                pl.col("posicion").max()
                - pl.col("posicion").min()
                + 1
                - pl.col("posicion").n_unique()
            ).alias("gaps")
        )
        .filter(pl.col("gaps") > 0)
    )
    checks.append(_info("seq.ordinal_gaps", "KH records with gaps in ordinals", gaps.height))
    checks.append(
        _info(
            "cords.incidents",
            "Cords with technical incidents",
            int((ordered["incidencias"].list.len() > 0).sum()),
        )
    )
    checks.append(
        _info(
            "cords.unresolved_parent",
            "Cords whose primary connection is unresolved",
            int((cords["conexion_estado"] == ConnectionStatus.UNRESOLVED).sum()),
        )
    )
    return checks


def summarize(checks: list[Check]) -> dict[str, int]:
    out = {"pass": 0, "warn": 0, "fail": 0}
    for ch in checks:
        out[ch.status] += 1
    return out
