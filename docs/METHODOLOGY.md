# Metodología

Este documento define cada medida, algoritmo y prueba que usa KRYVANTA. El
código de referencia está en `src/kryvanta/core/`; cada sección indica el módulo.

## 0. Principios

1. **Niveles de evidencia.** Toda salida se etiqueta como *observado* (copiado del
   dataset), *derivado* (cálculo determinista), *estadístico* (contraste con un
   modelo nulo), *hipótesis* (depende de un modelo de referencia) o
   *especulativo* (no demostrable con estos datos).
2. **NULL no es cero.** Un valor no derivable se representa como `None`/`NaN` y
   rompe cualquier ventana o suma que lo incluiría. Nunca se imputa.
3. **Colores verbatim.** El símbolo de color de una cuerda es su cadena
   `FULL_COLOR` exacta. `AB:W` (una expresión compuesta) ≠ `AB | W` (dos
   intervalos) ≠ `W:AB`. No se ordenan ni normalizan códigos.
4. **Posiciones separadas.** `posicion` (ordinal observado) y `posicion_cm`
   (posición física observada) son medidas distintas y no se sustituyen.
5. **Unidad de secuencia.** Las secuencias se construyen por ficha KH en el orden
   `codigo_qu, codigo_kh, posicion, cuerda_uid`. Una unidad QU con varias KH no
   tiene orden físico único entre ellas.
6. **Reproducibilidad.** Toda aleatoriedad usa semillas explícitas; los
   resultados registran parámetros, semilla, sha256 del dataset, versión del
   código y huella del motor científico.
7. **Ninguna coincidencia estadística es un desciframiento.**

## 1. Valores y estructura (`core/values.py`)

**Perfil de valores** sobre los valores completos `v`: n, completitud, suma,
máximo, mediana, `mean(log10 v)`, proporción de `v ≥ 10` múltiplos de 10, y
posición decimal del máximo `floor(log10 max v)`.

**Cuerda suma.** La cuerda `i` es cuerda suma si existe una ventana contigua
`W = [j, k]` con `2 ≤ |W| ≤ max_window`, `i ∉ W`, todos los valores de `W`
presentes y `Σ_{w∈W} v_w = v_i`.

- `mode="adjacent"`: `W` termina en `i−1` o empieza en `i+1`.
- `mode="anywhere"`: `W` en cualquier posición.
- Se ignoran objetivos con `v_i < min_target` (por defecto 10) para evitar
  coincidencias triviales (`1+1=2`).

Como los valores completos son enteros positivos, una ventana de longitud ≥ 2
que contenga `i` suma más que `v_i`, así que la exclusión es automática.

**Suma de grupo.** Una cuerda cuyo valor iguala el total completo de otro grupo
validado (todos sus valores presentes).

**Parámetros por defecto:** `max_window=12`, `min_target=10`, `mode="adjacent"`.

## 2. Secuencias y posiciones (`core/sequences.py`)

- **Concordancia ordinal–física:** ρ de Spearman entre `posicion` y
  `posicion_cm` en cuerdas con ambas; se reporta la proporción de posiciones
  iguales a 0 cm (observación válida, pero sin información posicional si es
  constante) y las inversiones consecutivas.
- **Autocorrelación de valores:** correlación de Pearson lag‑1 de `log10 v`
  sobre pares consecutivos con ambos valores presentes.
- **Estructura de grupos:** tamaños de los grupos validados y su coeficiente de
  variación. Las cuerdas sin grupo validado no se asignan a vecinos.

## 3. Patrones cromáticos (`core/colors.py`)

Sobre la secuencia de símbolos `s_1..s_n` (sólo colores completos):

- Entropía de Shannon `H = −Σ p_k log2 p_k` y normalizada `H / log2 K`.
- Rachas: bloques máximos de símbolos iguales consecutivos; `racha media = n / rachas`.
- Periodicidad: `P(p) = #{i : s_i = s_{i+p}} / (n − p)` sobre pares comparables;
  se informa el mejor `p ∈ [2, 12]` con al menos 6 pares. No se calcula si sólo
  hay un símbolo (cualquier periodo valdría 1).
- `parse_color` expone intervalos, códigos base y operadores
  (`:`, `-`, `*`, `%`, `_`, espacio) sólo como rasgos descriptivos; no se
  interpreta el significado de los operadores.

## 4. Agrupaciones y estructuras repetitivas (`core/patterns.py`)

- **Motivos:** n‑gramas de colores consecutivos todos presentes (las ventanas con
  un color ausente se descartan, no se puentean). Se repite si aparece ≥ 2
  veces sin solapamiento. Los n‑gramas de un único símbolo (`W W W`) se excluyen
  porque los explica la dominancia de un color.
- **Grupos repetidos:** dos grupos validados (≥ 2 cuerdas) se repiten en color si
  sus secuencias de color son idénticas y completas; en valor si sus secuencias
  de valores son idénticas y completas.
- **Clustering:** enlace medio (average linkage), distancia euclídea sobre rasgos
  estandarizados de forma robusta.

## 5. Comparación entre unidades (`core/compare.py`)

**Rasgos estructurales** (12; ver `FEATURE_DOCS`). Estandarización robusta:
`z = (x − mediana) / (IQR / 1.349)`, con desviación típica o 1 como respaldo;
los rasgos ausentes se imputan con la mediana (z = 0) **sólo** para distancias y
se informa en las notas; `z` se recorta a ±6.

**Componentes de similitud** (en [0, 1]):

| Componente | Definición | Peso |
|---|---|---|
| estructura | `1 / (1 + ‖z_a − z_b‖ / √d)` | 0.35 |
| secuencia de color | `1 − Lev(a, b) / max(|a|, |b|)` sobre símbolos exactos (hasta 600) | 0.25 |
| valores comunes | índice de Jaccard de los conjuntos de valores completos | 0.25 |
| forma de grupos | `1 − Lev(tamaños_a, tamaños_b) / max(len)` | 0.15 |

La combinada es la media ponderada de los componentes disponibles,
renormalizando los pesos. `nearest` preselecciona 60 candidatos por distancia de
rasgos y calcula la similitud completa sobre ellos.

## 6. Validación estadística (`core/stats.py`)

- **p‑valor de Monte Carlo:** `p = (1 + #{T_b ≥ T_obs}) / (B + 1)` (unilateral;
  bilateral = 2·mín de colas, acotado a 1).
- **Modelos nulos** (cada experimento declara el suyo; ver §6.3).
- **Comparaciones múltiples:** Benjamini–Hochberg (BH) dentro de cada
  experimento; además Benjamini–Yekutieli (BY), válido bajo **cualquier**
  dependencia entre tests, como control de robustez. La familia de tests se fija
  *antes* de ver los resultados: los registros sin coincidencias se incluyen con
  p = 1 en lugar de descartarse (descartarlos sería selección por resultado).
- **Tamaño del efecto:** `z = (T_obs − media_nula) / sd_nula` (sólo informativo).
- **Bootstrap:** intervalos percentiles; *bootstrap por grupos* (remuestrea
  particiones completas).
- **Particiones sin fuga:** `group_kfold` asigna cada `grupo_particion` entero a
  un pliegue; `assert_no_group_leak` lo verifica. Toda transformación ajustada a
  datos (p. ej. la estandarización) se ajusta sólo con el pliegue de
  entrenamiento.

### 6.1 Monte Carlo adaptativo en dos etapas

Con B remuestreos el p mínimo es `1/(B+1)` (0.005 con B = 199): con cientos de
tests, BH nunca podría declarar nada. Los tests con `p₁ ≤ c` (c = 0.02) se
repiten con remuestreos **nuevos e independientes** (B₂ = 9 999) y se informa
`p₂`; el resto conserva `p₁`.

**Validez.** Bajo H₀, para `α < c`: `P(p ≤ α) = P(p₁ ≤ c, p₂ ≤ α) ≤ P(p₂ ≤ α) ≤ α`.
Para `α ≥ c`: `P(p ≤ α) ≤ P(p₁ ≤ c) + P(c < p₁ ≤ α) = P(p₁ ≤ α) ≤ α`. El
procedimiento es por tanto conservador (super‑uniforme) para todo α; no
introduce sesgo hacia la significación. Se comprueba además por simulación
(`tests/test_stats.py`) y sobre los datos reales con H₀ impuesta (E09).

### 6.2 Dependencia entre registros

Las unidades QU con varias fichas KH (5 particiones) pueden producir tests
dependientes. BH es válido bajo independencia o dependencia positiva (PRDS);
BY lo es bajo dependencia arbitraria y se informa siempre junto a BH. Los nulos
de remuestreo del corpus (modelo de Huánuco) excluyen la propia unidad.

### 6.3 Nulos por experimento

| Exp. | Estadístico | Nulo | Qué controla |
|---|---|---|---|
| E02 | nº de cuerdas suma adyacentes | permutación de valores dentro del registro, huecos fijos | orden de los valores |
| E03 | correlación lag‑1 de log10 v | ídem, bilateral | orden de los valores |
| E04 | pares de grupos **multicolores** con la misma secuencia | permutación **dentro de cada grupo** | orden dentro de grupos, dada su composición |
| E05 | η² de log10 v por color | permutación **restringida a cada grupo** (también se informa el nulo global) | estructura por grupos |
| E06 | silueta | rasgos barajados columna a columna y reagrupados | estructura conjunta de los rasgos |
| E07 | nº de valores de los bloques presentes | **estructuras señuelo por registro** (el registro no se altera); registros reales emparejados; estadístico máximo | especificidad, conservando las dependencias internas de cada registro; selección |
| E10 | ranking y especificidad por configuración | igual que E07 en cada configuración | sensibilidad a ventana, pesos, combinación, umbral, margen de señuelos y tolerancias |
| E08 | exactitud equilibrada (CV por grupos) | etiquetas permutadas **por unidad** | fuga entre fichas de una unidad |
| E09 | p‑valores de E02 con H₀ impuesta | — | calibración y estabilidad frente a la semilla |

Cambios respecto a la primera versión (auditoría 2026‑11‑28): E04 usaba una
permutación global de colores que rompía las bandas de color y contaba grupos
monocromos como repeticiones (nulo demasiado liberal); E05 no controlaba la
organización por grupos; E06 comparaba con etiquetas permutadas (nulo trivial);
E08 estandarizaba con todos los datos y permutaba etiquetas sin respetar las
unidades.

## 7. Modelo de referencia y ranking (`core/reference.py`, `core/ranking.py`)

Un modelo (`models/<id>.json`) declara:

- **estructura**: bloques aritméticos de la fuente (relaciones `operandos → resultado`,
  verificadas al cargar);
- **exclusiones**: registros que nunca se puntúan (con motivo y fuente). Un
  código que no existe en el dataset se informa como *no resuelto*;
- **expectativas**: rasgo medible, puntuación en [0, 1], peso, justificación,
  fuente y estado: `verified_source` (lo dice la fuente), `verified_concept`
  (literatura general), `interpretation` (operacionalización de este proyecto),
  `unverified`.

| Tipo | Puntuación |
|---|---|
| `block_values` | media por bloque de la proporción de valores del bloque presentes; p frente a **estructuras señuelo** (`null: decoy`, §7.1) o, como control liberal, frente a registros simulados con valores de otras unidades (`null: pool`) |
| `block_relations` | proporción de relaciones con sus tres valores presentes **y** sus cuerdas en un mismo grupo validado o a < `window` cuerdas |
| `share_multiple_of_10` | proporción de valores ≥ 10 múltiplos de 10 |
| `sum_cords_vs_null` | `clip(log10 p / log10(1/(B+1)), 0, 1)` |

**Ranking:** `score = Σ w_k s_k / Σ w_k` sobre expectativas computables;
`coverage = Σ w_k computables / Σ w`; `adjusted = score × coverage`. q‑valores
BH entre registros para los componentes con p.

### Modelo de Huánuco (v0.3.0)

| Elemento | Contenido | Estado |
|---|---|---|
| Servicios estatales | (800 + 700) + 500 = 2000 | **Confirmado** (bases oficiales) |
| Servicios locales | (800 + 580) + 500 = 1880 | **Confirmado** (bases oficiales) |
| 4000 | cuatro waranqas, referencia administrativa; **no** son 4000 unidades domésticas ni un total que deba aparecer en las cuerdas; no puntúa | **Confirmado** |
| Simetría entre bloques | no se exige (cada bloque se evalúa por separado) | **Confirmado** |
| QU10001 | reproducción moderna, excluida | Confirmado como regla; **el código no aparece** ni en la exportación ni en la publicación OKR (ver `docs/NOMENCLATURE.md`); la exclusión queda *no resuelta* y no se aplica por analogía |
| Proximidad de las cuerdas de una relación (mismo grupo o ventana de 12) | — | Interpretación |
| Pesos (0.5 / 0.3 / 0.1 / 0.1) | — | Interpretación |
| Cifras redondas, sumas adyacentes genéricas | — | Interpretación (débiles, no específicas de Huánuco) |

**Rechazado de la v0.1:** "total ≈ 4000 unidades domésticas", "≈ 4 grupos" y
"magnitud del orden de miles", que derivaban de leer 4000 como un recuento.

### 7.1 Nulos que conservan cada registro (`core/specificity.py`)

Un nulo que muestrea valores sueltos del corpus rompe la estructura interna de
los registros: uno rico en centenas redondas contiene *cualquier* centena
redonda con más facilidad. Por eso el nulo principal **no altera el registro**:

- **Estructuras señuelo (por registro).** Se generan K estructuras con la misma
  aritmética que los bloques oficiales, el mismo redondeo de cada operando
  (múltiplo de 10 o de 100), los operandos compartidos entre bloques (800, 500)
  también compartidos, ningún valor oficial, y operandos en `[(1−s)v, (1+s)v]`
  (margen s = 0.5 por defecto; ±25 % es inviable porque 700 en centenas sólo
  admite 600). Estadístico `S(r, B)` = nº de valores de los bloques presentes.
  `p(r) = (1 + #{k : S(r, D_k) ≥ S(r, B)}) / (K + 1)`. Bajo H₀ "la estructura
  oficial no está más presente que una arbitraria de la misma forma", la oficial
  es intercambiable con los señuelos y el p es válido (comprobado por simulación
  en `tests/test_specificity.py`).
- **Refinamiento:** K = 999; si `p ≤ 0.02`, se repite con 99 999 señuelos nuevos
  e independientes (mismo argumento de validez que §6.1).
- **Familia FDR fijada a priori:** los registros con al menos un valor completo
  (uno sin valores no puede contener ninguno). Se corrige con BH y BY.
- **Registros emparejados (control):** compara con registros reales de otras
  unidades de tamaño (razón ≤ 1.5) y magnitud (|Δ mediana log10 v| ≤ 0.25)
  parecidos. Conserva todas sus dependencias, pero tiene poca resolución cuando
  hay pocos registros comparables.
- **Estadístico máximo (selección):** compara el mejor registro con la
  estructura oficial con el mejor registro con cada señuelo.

Errores corregidos en esta fase: (1) las familias FDR de E07 (563, con los
registros sin valores a p = 1) y del ranking (539) diferían, lo que movía q en
torno a 0.05; (2) once registros estaban en el suelo de resolución p = 1/1000;
(3) una etiqueta llamaba "nulo de tamaño" a un resultado que ya venía del nulo
de señuelos.

### 7.2 Sensibilidad (E10)

Se varían sólo los elementos interpretativos, nunca los valores de las bases:
ventana de proximidad (4, 8, 12, 20, 40 cuerdas y sin límite), pesos (modelo,
iguales, sólo bloques, sólo valores), combinación de bloques (media o máximo,
ninguna fuerza simetría), umbral mínimo de cuerdas (5, 10, 20), margen de los
señuelos (±50, ±75, ±100 %) y tolerancias de emparejamiento (tres niveles). Se
informa la estabilidad del ranking (Spearman con la configuración base, top‑1,
top‑5) y si alguna configuración de nulos produce una coincidencia específica.

## 8. Asistente de investigación (`assistant/`)

- Bucle de herramientas independiente del proveedor; cada proveedor conserva su
  transcripción nativa (los bloques de razonamiento de Claude se devuelven sin
  cambios).
- **Sin fallback de modelo:** si Claude declina responder, la respuesta lo dice y
  no se regenera con otro modelo. Cada respuesta registra los modelos que
  realmente respondieron (`models_used`).
- Ante rechazo, error o respuesta vacía no se muestra texto parcial del modelo.
- Las herramientas sólo leen datos y resultados del sistema y etiquetan su salida
  como `observed`, `derived`, `statistical`, `model` y `caveats`.
- **Referencias no respaldadas:** todo código KH citado en la respuesta que no
  aparezca en la evidencia consultada se marca explícitamente.
- Proveedores: `anthropic` (Claude Opus 5.5, configurable) y `offline` (sin LLM:
  muestra la evidencia sin redactarla). Sin credenciales, el error se informa y
  no se inventa una respuesta.
