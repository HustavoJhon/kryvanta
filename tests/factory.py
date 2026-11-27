"""Build small synthetic SQLite files with the source schema, for tests.

Values are invented purely to exercise code paths; they are not real data.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA = (Path(__file__).parent / "fixtures" / "schema.sql").read_text()


@dataclass
class CordSpec:
    posicion: int | None
    color: str | None = "W"
    valor: int | None = None
    knots: list[int] | None = None  # knot contributions; derived from valor if None
    posicion_cm: float | None = 0.0
    longitud_cm: float | None = 20.0
    group: int | None = 1
    estado_color: str | None = None
    estado_valor: str | None = None
    incidencias: list[str] = field(default_factory=list)


def _decimal_knots(value: int) -> list[int]:
    """Split a value into per-knot contributions, one long knot for the units digit."""
    out: list[int] = []
    place = 1
    while value:
        digit = value % 10
        if place == 1:
            if digit:
                out.append(digit)
        else:
            out.extend([place] * digit)
        value //= 10
        place *= 10
    return out


class SyntheticDB:
    def __init__(self) -> None:
        self.units: list[tuple[str, list[tuple[str, list[CordSpec]]]]] = []

    def add(
        self, qu: str, kh: str | list[str], cords: list[CordSpec] | list[list[CordSpec]]
    ) -> None:
        khs = [kh] if isinstance(kh, str) else kh
        groups = [cords] if khs == [kh] else cords
        self.units.append((qu, list(zip(khs, groups, strict=True))))  # type: ignore[arg-type]

    def write(self, path: Path) -> Path:
        conn = sqlite3.connect(path)
        conn.executescript(SCHEMA)
        cord_n = knot_n = color_n = 0
        for ordinal, (qu, records) in enumerate(self.units, start=1):
            total = sum(len(cs) for _, cs in records)
            khs = ",".join(kh for kh, _ in records)
            conn.execute(
                "INSERT INTO quipus VALUES (?,?,?,?,?,?,?,?)",
                (
                    qu,
                    ordinal,
                    khs,
                    f"AL{ordinal}",
                    "Museo",
                    "Lugar",
                    "Ficha y cuerdas disponibles",
                    total,
                ),
            )
            partition = "+".join(kh for kh, _ in records)
            for kh, cords in records:
                src = f"okr:khipu:{kh}"
                conn.execute(
                    "INSERT INTO fuentes_quipu VALUES (?,?,?,?,?)", (src, "okr", kh, 1, kh)
                )
                conn.execute("INSERT INTO unidad_fuente VALUES (?,?,?,?)", (qu, src, kh, kh))
                for c in cords:
                    cord_n += 1
                    uid = f"okr:cord:{cord_n}"
                    knots = (
                        c.knots
                        if c.knots is not None
                        else (_decimal_knots(c.valor) if c.valor else [])
                    )
                    estado_valor = c.estado_valor or (
                        "suma_de_valores_registrados"
                        if c.valor is not None
                        else "sin_nudos_registrados"
                    )
                    estado_color = c.estado_color or (
                        "un_codigo" if c.color else "sin_registro_color"
                    )
                    if c.color and "|" in c.color and c.estado_color is None:
                        estado_color = "varios_codigos"
                    group_uid = f"okr:cord_group:{kh}:{c.group}" if c.group is not None else None
                    conn.execute(
                        "INSERT INTO cuerdas VALUES (?,?,?,?,?,?,?,?,1,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            uid,
                            qu,
                            src,
                            cord_n,
                            c.posicion,
                            c.posicion,
                            c.posicion_cm,
                            c.longitud_cm,
                            group_uid,
                            c.group,
                            0.0 if c.group else None,
                            c.color,
                            estado_color,
                            c.valor,
                            sum(knots) if knots else None,
                            estado_valor,
                            len(knots),
                            len(knots),
                            1 if c.color else 0,
                            1 if c.color else 0,
                            "primary",
                            partition,
                            json.dumps(c.incidencias),
                        ),
                    )
                    if knots:
                        cluster = f"okr:knot_cluster:{cord_n}"
                        conn.execute(
                            "INSERT INTO grupos_nudos VALUES (?,?,?,?,?)",
                            (cluster, uid, 5.0, 10.0, len(knots)),
                        )
                    for i, k in enumerate(knots, start=1):
                        knot_n += 1
                        conn.execute(
                            "INSERT INTO nudos VALUES (?,?,?,?,?,?,?)",
                            (
                                f"okr:knot:{knot_n}",
                                uid,
                                cluster,
                                "S" if k >= 10 else "L",
                                k,
                                0.0,
                                i,
                            ),
                        )
                    if c.color:
                        for part in [p.strip() for p in c.color.split("|")]:
                            color_n += 1
                            conn.execute(
                                "INSERT INTO colores VALUES (?,?,?,?,?,?)",
                                (f"okr:color:{color_n}", uid, part, 0.0, 10.0, "{}"),
                            )
        conn.executemany(
            "INSERT INTO catalogo_colores VALUES (?,?,?,?,?)",
            [
                ("W", "white", 1.0, 1.0, 1.0),
                ("AB", "brown", 0.5, 0.3, 0.1),
                ("KB", "dark", 0.2, 0.1, 0.0),
            ],
        )
        conn.executemany(
            "INSERT INTO metadatos VALUES (?,?)",
            [("version", "synthetic"), ("version_okr", "test")],
        )
        conn.execute("INSERT INTO diccionario VALUES ('cuerdas','color','test')")
        conn.commit()
        conn.close()
        return path
