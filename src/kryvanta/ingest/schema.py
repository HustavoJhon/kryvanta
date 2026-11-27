"""Expected structure and controlled vocabularies of the source SQLite.

These mirror the dataset's own ``diccionario`` table and LEEME. They are used to
validate that the file we load is the one the analysis code was written for.
"""

from __future__ import annotations

from enum import StrEnum

DEFAULT_SQLITE_NAME = "quipus_hackathon.sqlite"

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "quipus": (
        "codigo_qu",
        "ordinal",
        "codigos_kh",
        "alias",
        "museo",
        "procedencia",
        "disponibilidad_origen",
        "cuerdas_colgantes",
    ),
    "fuentes_quipu": ("fuente_uid", "fuente", "codigo_kh", "khipu_id_fuente", "alias_fuente"),
    "unidad_fuente": ("codigo_qu", "fuente_uid", "codigo_kh", "etiqueta"),
    "cuerdas": (
        "cuerda_uid",
        "codigo_qu",
        "fuente_uid",
        "cord_id_fuente",
        "posicion",
        "numero_investigador",
        "posicion_cm",
        "longitud_cm",
        "nivel",
        "grupo_uid",
        "grupo_ordinal",
        "grupo_inicio_cm",
        "color",
        "estado_color",
        "valor",
        "valor_parcial",
        "estado_valor",
        "n_nudos",
        "n_nudos_fuente",
        "n_registros_color",
        "n_registros_color_fuente",
        "conexion_estado",
        "grupo_particion",
        "incidencias_json",
    ),
    "grupos_nudos": ("grupo_nudos_uid", "cuerda_uid", "inicio_cm", "fin_cm", "n_nudos_fuente"),
    "nudos": (
        "nudo_uid",
        "cuerda_uid",
        "grupo_nudos_uid",
        "tipo",
        "valor_fuente",
        "vueltas",
        "ordinal",
    ),
    "colores": ("color_uid", "cuerda_uid", "codigo", "inicio_cm", "fin_cm", "componentes_json"),
    "catalogo_colores": ("codigo", "descripcion", "r", "g", "b"),
    "metadatos": ("clave", "valor"),
    "diccionario": ("tabla", "campo", "descripcion"),
}


class ColorStatus(StrEnum):
    SINGLE = "un_codigo"
    MULTIPLE = "varios_codigos"
    INCOMPLETE = "sin_codigo_completo"
    NO_RECORD = "sin_registro_color"
    NOT_ACCEPTED = "registros_color_no_aceptados"

    @property
    def is_complete(self) -> bool:
        return self in (ColorStatus.SINGLE, ColorStatus.MULTIPLE)


class ValueStatus(StrEnum):
    RECORDED_SUM = "suma_de_valores_registrados"
    NO_KNOTS = "sin_nudos_registrados"
    KNOTS_OUTSIDE_ACCEPTED = "nudos_fuera_de_tabla_aceptada"
    ZERO_OR_INVALID_KNOT = "valor_de_nudo_cero_o_no_valido"

    @property
    def is_complete(self) -> bool:
        return self is ValueStatus.RECORDED_SUM


class ConnectionStatus(StrEnum):
    PRIMARY = "primary"
    PRIMARY_INFERRED = "primary_inferred_zero_sentinel"
    UNRESOLVED = "unresolved"
