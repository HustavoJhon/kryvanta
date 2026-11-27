"""Domain model: one ``KhipuRecord`` per KH source record, cords in canonical order.

Observed fields are copied as-is. Nothing here imputes, rounds or reinterprets
a value: ``value is None`` means "not derivable", never zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np
import numpy.typing as npt
import polars as pl

from kryvanta.ingest.corpus import Corpus
from kryvanta.ingest.schema import ColorStatus, ValueStatus

FloatArray = npt.NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class Cord:
    uid: str
    ordinal: int | None  # observed CORD_ORDINAL
    attach_cm: float | None  # observed ATTACH_POS (0 is a real observation)
    length_cm: float | None
    group_uid: str | None
    group_ordinal: int | None
    color: str | None  # verbatim FULL_COLOR (may contain " | " between intervals)
    color_status: ColorStatus
    value: int | None  # complete derived value or None
    value_status: ValueStatus
    n_knots: int
    incidents: tuple[str, ...]

    @property
    def has_value(self) -> bool:
        return self.value is not None

    @property
    def has_color(self) -> bool:
        return self.color is not None and self.color_status.is_complete


@dataclass(frozen=True)
class KhipuRecord:
    kh: str
    qu: str
    partition: str
    alias: str | None
    museum: str | None
    provenance: str | None
    source: str
    cords: tuple[Cord, ...]

    @property
    def n(self) -> int:
        return len(self.cords)

    @cached_property
    def values(self) -> FloatArray:
        """Values in cord order; NaN where not derivable (NaN ≠ 0)."""
        return np.array(
            [np.nan if c.value is None else float(c.value) for c in self.cords], dtype=np.float64
        )

    @cached_property
    def colors(self) -> tuple[str | None, ...]:
        """Verbatim color symbol per cord; None where color is not complete."""
        return tuple(c.color if c.has_color else None for c in self.cords)

    @cached_property
    def groups(self) -> tuple[tuple[int, ...], ...]:
        """Cord indices per validated group, in order of first appearance.

        Cords without a validated ``group_uid`` form no group (they are not
        silently merged into neighbours).
        """
        order: dict[str, list[int]] = {}
        for i, c in enumerate(self.cords):
            if c.group_uid is not None:
                order.setdefault(c.group_uid, []).append(i)
        return tuple(tuple(ix) for ix in order.values())

    @property
    def value_completeness(self) -> float:
        return 0.0 if self.n == 0 else sum(c.has_value for c in self.cords) / self.n

    @property
    def color_completeness(self) -> float:
        return 0.0 if self.n == 0 else sum(c.has_color for c in self.cords) / self.n

    @cached_property
    def duplicate_ordinals(self) -> int:
        seen: set[int] = set()
        dup = 0
        for c in self.cords:
            if c.ordinal is None:
                continue
            if c.ordinal in seen:
                dup += 1
            seen.add(c.ordinal)
        return dup

    @cached_property
    def ordinal_gaps(self) -> int:
        ords = sorted({c.ordinal for c in self.cords if c.ordinal is not None})
        return 0 if not ords else (ords[-1] - ords[0] + 1) - len(ords)

    @property
    def n_incidents(self) -> int:
        return sum(1 for c in self.cords if c.incidents)


def build_records(corpus: Corpus) -> dict[str, KhipuRecord]:
    """Group cords into KH records, preserving canonical order."""
    units = corpus.quipus.select("codigo_qu", "alias", "museo", "procedencia")
    src = corpus.sources.select("codigo_kh", "fuente")
    frame = corpus.cords_ordered.join(units, on="codigo_qu", how="left").join(
        src, on="codigo_kh", how="left"
    )
    records: dict[str, KhipuRecord] = {}
    for (kh,), part in frame.group_by(["codigo_kh"], maintain_order=True):
        rows = part.to_dicts()
        first = rows[0]
        cords = tuple(
            Cord(
                uid=r["cuerda_uid"],
                ordinal=r["posicion"],
                attach_cm=r["posicion_cm"],
                length_cm=r["longitud_cm"],
                group_uid=r["grupo_uid"],
                group_ordinal=r["grupo_ordinal"],
                color=r["color"],
                color_status=ColorStatus(r["estado_color"]),
                value=r["valor"],
                value_status=ValueStatus(r["estado_valor"]),
                n_knots=r["n_nudos"],
                incidents=tuple(r["incidencias"] or ()),
            )
            for r in rows
        )
        records[str(kh)] = KhipuRecord(
            kh=str(kh),
            qu=first["codigo_qu"],
            partition=first["grupo_particion"],
            alias=first["alias"],
            museum=first["museo"],
            provenance=first["procedencia"] or None,
            source=first["fuente"],
            cords=cords,
        )
    return records


def records_frame(records: dict[str, KhipuRecord]) -> pl.DataFrame:
    """One row per record with identification and data-quality fields."""
    return pl.DataFrame(
        [
            {
                "kh": r.kh,
                "qu": r.qu,
                "partition": r.partition,
                "alias": r.alias,
                "provenance": r.provenance,
                "museum": r.museum,
                "source": r.source,
                "n_cords": r.n,
                "n_groups": len(r.groups),
                "value_completeness": r.value_completeness,
                "color_completeness": r.color_completeness,
                "duplicate_ordinals": r.duplicate_ordinals,
                "ordinal_gaps": r.ordinal_gaps,
                "n_incidents": r.n_incidents,
            }
            for r in records.values()
        ]
    )
