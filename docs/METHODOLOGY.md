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
- **Modelos nulos:**
  - valores: permutación de los valores presentes dentro del registro, con las
    posiciones ausentes fijas (conserva multiconjunto y patrón de huecos);
  - colores: permutación de los colores presentes, fronteras de grupo fijas;
  - etiquetas: permutación de etiquetas (clasificación).
- **Monte Carlo adaptativo en dos etapas:** con B remuestreos el p mínimo es
  `1/(B+1)` (0.005 con B = 199), que **nunca** supera BH con cientos de tests.
  Los tests con `p ≤ 0.02` en la etapa 1 se repiten con 9 999 remuestreos
  nuevos (semilla independiente) y se informa ese p.
- **Comparaciones múltiples:** Benjamini–Hochberg (q‑valores) entre registros.
- **Tamaño del efecto:** `z = (T_obs − media_nula) / sd_nula` (sólo informativo).
- **Bootstrap:** intervalos percentiles; *bootstrap por grupos* (remuestrea
  particiones completas).
- **Particiones sin fuga:** `group_kfold` asigna cada `grupo_particion` entero a
  un pliegue; `assert_no_group_leak` lo verifica. `grupo_particion` ↔ unidad QU
  es 1:1 (comprobado en la validación).

## 7. Modelo de referencia y ranking (`core/reference.py`, `core/ranking.py`)

Un modelo (`models/<id>.json`) lista **expectativas** medibles, cada una con
puntuación en [0, 1], peso, justificación, fuente y estado de verificación
(`verified_concept`, `verified_source`, `unverified`).

| Tipo | Puntuación |
|---|---|
| `max_decimal_place` | `max(0, 1 − |m − objetivo| / (tolerancia + 1))` |
| `log_total_near` | `exp(−(|log10 T − log10 objetivo| / tol)²)` |
| `group_count_near` | `exp(−((n − objetivo) / escala)²)` |
| `share_multiple_of_10` | proporción de valores ≥ 10 múltiplos de 10 |
| `sum_cords_vs_null` | `clip(log10 p / log10(1/(B+1)), 0, 1)` |

La puntuación de sumas se basa en **p**, no en z: con nulos discretos y
escasos (media 0.07) una sola coincidencia da z > 3 con p no significativo.

**Ranking:** `score = Σ w_k s_k / Σ w_k` sobre expectativas computables;
`coverage = Σ w_k computables / Σ w`; `adjusted = score × coverage` (penaliza la
falta de evidencia). q‑valores BH entre registros para los componentes con p.

### Modelo de Huánuco (provisional)

Expectativas de un registro administrativo decimal inca del tipo descrito en las
visitas de Huánuco: magnitudes del orden de miles, total del orden de 4 000
unidades domésticas, ~4 bloques de primer nivel, cifras redondas y jerarquía de
sumas. **Los parámetros numéricos específicos de Huánuco están marcados como sin
verificar** y deben contrastarse con la edición de la fuente antes de
interpretar el ranking. El ranking mide compatibilidad estructural; no
identifica ni descifra ningún quipu.

## 8. Asistente de investigación (`assistant/`)

- Bucle de herramientas independiente del proveedor; cada proveedor conserva su
  transcripción nativa (p. ej., los bloques de razonamiento de Claude se
  devuelven sin cambios).
- Las herramientas sólo leen datos y resultados del sistema y etiquetan su salida
  como `observed`, `derived`, `statistical`, `model` y `caveats`.
- El prompt de sistema exige separar datos, resultados, inferencia y
  especulación, y prohíbe conocimiento externo sobre quipus concretos.
- Proveedores: `anthropic` (Claude Opus 5.5) y `offline` (sin LLM: muestra la
  evidencia sin redactarla). La respuesta incluye la traza completa de evidencia.
