# Data

## Source and attribution

| Item | Value |
|------|-------|
| Local file | `quipus_hackathon_sqlite/quipus_hackathon.sqlite` (export version 2026-11-22), referenced via `KRYVANTA_DATA_DIR` |
| Underlying measurements | Open Khipu Repository (OKR) v2.1.0, Zenodo, "OKR Team", 2025-12-22 — <https://doi.org/10.5281/zenodo.18025748> |
| Sources inside the export | `okr` (khipu.db) and `as1_as9` (supplement KH0002_0010/AS1-AS9.db, same publication) |
| Curation / nomenclature | Alejo Rojas (Ecosistema del Quipu) |
| Export and technical controls | Anthony Cueva |

Measurements belong to the OKR authors and contributors. Kryvanta does not present
them as new observations. Cite the OKR with its Zenodo DOI.

## License and conditions of use (checked 2026-11-28)

| Layer | What we could verify | Status |
|---|---|---|
| **OKR code repository** (GitHub `khipulab/open-khipu-repository`) | `LICENSE`: MIT, "Copyright (c) 2022 Open Khipu Repository Team". The grant covers "this software and associated documentation files". | Verified |
| **OKR data release** (Zenodo record 18025748) | License field `other-open` ("Other (Open)", "No further description"), `access_right: open`. The README states no separate data license or terms; it asks to cite the DOI. | Verified that **no explicit data license is stated** |
| **OKR release archive** (`open-khipu-repository-2.1.0.zip`, MD5 `c741d4d3…` as published) | Ships the same MIT `LICENSE` at its root, next to `data/`. The MIT grant names "software and associated documentation files"; whether the data files are meant to be covered is not stated. | Verified (wording ambiguous for data) |
| **Curated hackathon export** (this SQLite/CSV) | Ships `LICENSE-OKR.txt` (the MIT text) and attribution in `LEEME.txt`. Its own conditions of use are defined by the event rules (`bases-y-reglas.md`), which could **not** be read in this project. | **Not verified** |

Consequences:

1. The MIT license must **not** be assumed to cover the curated export: it is
   the license of the OKR *software repository*; the OKR data release itself
   is only marked "Other (Open)". The export adds a selection, nomenclature and
   derived fields (`valor`, `estado_*`, `grupo_particion`, …) by third parties.
2. **Redistribution:** keep the export inside the team (private repository)
   until the event rules or the curators confirm the terms. Do not publish it,
   the CSV, or row-level extracts.
3. **Derived data:** aggregated statistics (counts, test results, rankings by
   record code) are kept in `results/` (gitignored) and summarized in docs.
   Row-level derived tables are not published.
4. **Alternative route (implemented):** the public OKR release is downloaded
   and verified with `make okr-fetch` and analysed with
   `KRYVANTA_DATA_SOURCE=okr`; it reproduces the export exactly (see *Public OKR
   release* below). Its use rests on the public release's own terms (MIT
   `LICENSE` in the archive, "Other (Open)" on Zenodo, citation of the DOI), not
   on the curated export's. The archive and extracted files stay in
   `data/raw/okr/` (gitignored) and are not redistributed.
5. To obtain a definitive data license, contact the OKR team
   (okr-team@googlegroups.com) and the hackathon organizers.

**Usage policy in this repository**

- The dataset files are **versioned in this private repository** so the team
  can work from a single clone: `quipus_hackathon_sqlite/` (used by the code)
  and `quipus_hackathon_csv/`, each with its `LEEME.txt` and `LICENSE-OKR.txt`.
  They are byte-identical copies of the delivered files (sha256 below) and
  must never be edited; the code opens the SQLite as read-only and immutable.
- Do **not** make this repository public or redistribute the files outside the
  team (see the table above).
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

## Public OKR release: provenance and reproducible ingestion

**Provenance verified (2026‑11‑29).** The curated export declares the SHA‑256 of
its inputs in `metadatos.sha256_entradas`. The files of the public release match
them exactly:

| File in `open-khipu-repository-2.1.0.zip` | SHA‑256 | Export input |
|---|---|---|
| `data/khipu.db` | `607913034a0f478c…` | `okr` ✔ |
| `data/KH0002_0010/AS1-AS9.db` | `2e0c6197a5946563…` | `as1_as9` ✔ |

The export was therefore built from this public release.

**Ingestion.** `make okr-fetch` downloads the archive from Zenodo, checks the
published MD5, rejects unsafe paths and extracts only `khipu.db`,
`AS1-AS9.db`, `okr-kh-numbers.csv`, `LICENSE`, `README.md` and `contributors`
into `data/raw/okr/` (gitignored), writing `SHA256SUMS`. `ingest/okr.py`
builds the same `Corpus` the engine uses. Select it with
`KRYVANTA_DATA_SOURCE=okr` (default `export`).

Rules reproduced from the export (each verified cord by cord):

| Field | Rule |
|---|---|
| cords | `CORD_LEVEL = 1` |
| `posicion`, `posicion_cm` | `CORD_ORDINAL`, `ATTACH_POS` (0 kept) |
| accepted knots | knots whose `CLUSTER_ID` is a `knot_cluster` of the same cord; orphans → `nudos_fuera_de_tabla_aceptada` |
| `valor` | Σ `knot_value_type` of accepted knots if all are positive integers; never `TOTAL_VALUE` |
| `color` | distinct `FULL_COLOR` of `PCORD_FLAG = 0` rows in interval order, ends trimmed, inner spaces kept, joined by `" | "`; missing expressions keep the rest and set `sin_codigo_completo` |
| loose types | numeric cells holding text are parsed; unparseable text becomes NULL, never 0 |

**Reproduction result** (`make okr-compare`, also a `realdata` test): the 595
KH records and **all 37,526 cords** of the export are present in the OKR
corpus, and `posicion`, `posicion_cm`, `valor`, `estado_valor`, `color`,
`estado_color`, `n_nudos`, `n_nudos_fuente` and `valor_parcial` agree on
**100 %** of them. The OKR corpus has 33 more KH records and 1,856 more cords
(outside the curatorial selection).

**Not reproducible from the public release:** the selection of 600 units, the
QU unit codes and multi-KH units (`grupo_particion`), the group-ownership
controls and the inferred primary connections (`primary_inferred_zero_sentinel`).
With the OKR source, each KH record is its own unit and partition.
