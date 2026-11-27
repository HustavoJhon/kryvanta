# Data

## Source, license and attribution

| Item | Value |
|------|-------|
| Local file | `quipus_hackathon_sqlite/quipus_hackathon.sqlite` (export version 2026-11-22), referenced via `KRYVANTA_DATA_DIR` |
| Underlying measurements | Open Khipu Repository (OKR) 2.1.0 — <https://doi.org/10.5281/zenodo.18025748> |
| Sources inside the export | `okr` (khipu.db) and `as1_as9` (supplement KH0002_0010/AS1-AS9.db, same publication) |
| License of the measurements | MIT License, © 2022 Open Khipu Repository Team (shipped as `LICENSE-OKR.txt` and in `metadatos.licencia_original`) |
| Curation / nomenclature | Alejo Rojas (Ecosistema del Quipu) |
| Export and technical controls | Anthony Cueva |

Measurements belong to the OKR authors and contributors. Kryvanta does not present
them as new observations.

**Usage policy in this repository**

- The dataset files are **versioned in this private repository** so the team
  can work from a single clone: `quipus_hackathon_sqlite/` (used by the code)
  and `quipus_hackathon_csv/`, each with its `LEEME.txt` and `LICENSE-OKR.txt`.
  They are byte-identical copies of the delivered files (sha256 below) and
  must never be edited; the code opens the SQLite as read-only and immutable.
- Do **not** make this repository public or redistribute the files outside the
  team without reviewing the terms of the curated export (the event rules were
  not reviewed here). The OKR measurements themselves are MIT-licensed and the
  license notice travels with the files.
- Derived outputs (`results/`) are gitignored and rebuilt with
  `make experiments`.

| File | sha256 |
|---|---|
| `quipus_hackathon_sqlite/quipus_hackathon.sqlite` | `d4bd55e2b070883e100d77360e2f617b40d9f9980c309a9ad2e99394f67fc15e` |
| `quipus_hackathon_csv/quipus_hackathon.csv` | `5b01b1a215c1461ac11863fb84028e6ca8e50ee46fd79c617be1caaab9ac6744` |

## Units of analysis

- **QU unit** (`quipus.codigo_qu`): curatorial unit; 600 in the inventory, 582
  with exportable pendants. A unit may join several KH records.
- **KH record** (`fuentes_quipu.codigo_kh`): one source khipu record. Cord
  sequences are built **per KH record**: when a unit joins several KH there is
  no single physical order across them.
- **Partition** (`cuerdas.grupo_particion`): maps 1:1 to the QU unit. All
  train/test or resampling splits keep a partition together.

## Field semantics enforced in code

| Rule | Where |
|------|-------|
| NULL is not zero. `valor` is set only when `estado_valor = suma_de_valores_registrados`. | `ingest.validate` (`value.null_semantics`, `value.no_zero`) |
| `valor = Σ nudos.valor_fuente` of the accepted knots; `TOTAL_VALUE` is never used; no re-reading of knots from type/turns. | `value.rederived` |
| Colors are kept verbatim (`AB:W`, `MB%W`, `DB :W`). Several expressions on one cord are separated by `|` in interval order; they are not sorted. A compound `YB:W` ≠ two separate intervals `YB | W`. | `core.colors` |
| `posicion` = observed `CORD_ORDINAL` (may repeat or skip). `posicion_cm` = observed `ATTACH_POS` (0 kept). `grupo_inicio_cm` is a group measure, never copied to cords. | `ingest.corpus`, `core.sequences` |
| Canonical order: `codigo_qu, codigo_kh, posicion, cuerda_uid`. | `ingest.corpus.CORD_ORDER` |
| Incomplete data is flagged, not imputed: `estado_color`, `estado_valor`, `conexion_estado`, `incidencias_json`. | everywhere |

## Validation (real dataset)

`make validate` runs `ingest.validate`. On export 2026-11-22 all documented
invariants pass, including the LEEME counts (600 units, 582 with cords,
37,526 cords, 24,680 rows with complete color + value + ordinal > 0) and the
re-derivation of every `valor` from knot contributions.

Known limitations reported as warnings: 9 repeated ordinals, 24 KH records
with ordinal gaps, 1,791 cords with technical incidents (`NONPOSITIVE_LENGTH`,
`UNRESOLVED_PARENT`), 21 unresolved primary connections, and 5 partitions
joining two KH records.

## Status distributions (observed)

| `estado_color` | cords |  | `estado_valor` | cords |
|---|---:|---|---|---:|
| un_codigo | 35,183 | | suma_de_valores_registrados | 24,802 |
| varios_codigos | 1,202 | | sin_nudos_registrados | 12,628 |
| sin_registro_color | 1,105 | | valor_de_nudo_cero_o_no_valido | 95 |
| sin_codigo_completo | 36 | | nudos_fuera_de_tabla_aceptada | 1 |
