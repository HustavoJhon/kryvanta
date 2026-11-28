# Nomenclaturas de identificadores

Los quipus del corpus tienen varios identificadores que **no son
intercambiables**. Esta página documenta los esquemas observados en la
exportación curada (`quipus_hackathon.sqlite`) y en la publicación pública OKR
2.1.0 (`khipu.db`, `okr-kh-numbers.csv`), y el estado de la referencia
"QU10001". Ninguna equivalencia se infiere por parecido de formato.

## Esquemas observados

| Esquema | Formato | Dónde | Significado | Ejemplo |
|---|---|---|---|---|
| Unidad curada | `QU` + 4 dígitos (QU0001–QU0600) | exportación: `quipus.codigo_qu` | Unidad del proyecto Ecosistema del Quipu. El diccionario de la exportación advierte: "No es un alias histórico de Kylie Quave". Una unidad puede agrupar varias fichas KH. | QU0574 |
| Número OKR | `KH` + 4 dígitos (KH0001–KH0702) | OKR: `khipu_main.OKR_NUM`, `okr-kh-numbers.csv`; exportación: `codigo_kh` | Número estable del Open Khipu Repository. El catálogo tiene 702; `khipu.db` contiene 619 registros. | KH0589 |
| Id interno OKR | 7 dígitos (1000000–1000661) | OKR: `khipu_main.KHIPU_ID`; exportación: `fuentes_quipu.khipu_id_fuente` | Clave interna de la base; también aparecen ids de 8 dígitos sólo en comentarios de registros retirados (p. ej. 10001012). | 1000453 |
| Fuente con prefijo | `okr:khipu:<id>`, `as1_as9:khipu:<id>` | exportación: `fuente_uid` | Id interno con la base de origen, para evitar colisiones. | okr:khipu:1000453 |
| Alias de investigador | `AS###` (Ascher), `UR###`/`UR1###` (Urton), `HP###`, `JC###`, `LL##`, `MA###`, `PE###`, `N###`, `MM####` | OKR: `INVESTIGATOR_NUM`, "Other Names"; exportación: `quipus.alias` | Números de catálogo históricos de investigadores. | AS001, UR162 |
| Alias Quave | `QU` + 3 dígitos en el catálogo (QU001–QU025) y `QU` + **2** dígitos en `khipu_main.INVESTIGATOR_NUM` (QU01…) | OKR | Quipus registrados por Kylie Quave (Dallas Museum of Art, Beloit College, Michael C. Carlos Museum). | QU001 = QU01 = KH0589 |

Consecuencia práctica: `QU0001` (unidad curada, KH0002/AS001, NMAI) y `QU001`
(alias Quave, KH0589, Dallas Museum of Art, unidad curada QU0574) son objetos
**distintos** pese a su parecido.

## La referencia "QU10001"

Las bases oficiales indican que "la ficha QU10001 es una reproducción moderna,
no un candidato arqueológico".

**Búsqueda realizada (2026‑11‑28):**

| Fuente | Resultado |
|---|---|
| Exportación curada: `codigo_qu`, `codigos_kh`, `alias`, todos los textos | No aparece. Las unidades van de QU0001 a QU0600 (4 dígitos). |
| OKR `khipu_main` (619 registros): `KHIPU_ID`, `OKR_NUM`, `INVESTIGATOR_NUM`, `orig_inv_num`, notas | No aparece. No hay ids de 8 dígitos ni notas que describan un registro como réplica, reproducción, copia o falsificación (las coincidencias de "modern" se refieren a cuerdas o hilos añadidos, no a registros completos). |
| OKR `okr-kh-numbers.csv` (702 números): nombres y comentarios | No aparece. Los comentarios tratan duplicados (KH0140/KH0483, UR044), divisiones y correcciones de número de museo; ninguno identifica una reproducción moderna. |

**Lecturas posibles, ninguna verificada:**

1. Código de otra nomenclatura del proyecto Ecosistema (p. ej. una serie para
   piezas fuera del inventario arqueológico) que no está en esta exportación.
   Compatible con que la exportación, por diseño, no la incluya.
2. Errata de `QU0001` (KH0002/AS001). Nada en los datos lo respalda: es una ficha
   del suplemento AS1‑AS9 sin indicios de reproducción.
3. Relación con el alias Quave `QU001`/`QU01` (KH0589). Nada lo respalda; el OKR
   lo data en 1600 y no anota que sea moderno.
4. Relación con ids internos de 8 dígitos que empiezan por `10001` (p. ej.
   10001012, un duplicado retirado de AS031). Es un duplicado incompleto, no una
   reproducción.

**Decisión:** no se excluye ningún registro por analogía. La exclusión
`QU10001` se mantiene en `models/huanuco.json` y el ranking la informa como **no
resuelta**. Para aplicarla hace falta saber a qué identificador (y esquema)
corresponde. Las exclusiones admiten ahora un campo `scheme` (`unit`, `kh`,
`alias`, `any`) para que, cuando se aclare, la regla apunte a un esquema
concreto y no por coincidencia de texto.

Hasta entonces, como control, los resultados de E07 se informan también sin las
fichas de las lecturas 2 y 3 (`docs/EXPERIMENTS.md`). Eso no supone excluirlas,
sólo comprobar que la conclusión no depende de ellas.
