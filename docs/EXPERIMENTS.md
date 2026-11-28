# Experimentos y resultados

Todos los experimentos se ejecutan con `make experiments` (o
`uv run kryvanta experiments run <id> --set clave=valor`). Cada ejecución
guarda en `results/experiments/<id>/<run_id>/` un `manifest.json` (parámetros,
semilla, sha256 del dataset, versión, commit y huella del motor) y un
`result.json`. Los resultados no se versionan: se regeneran desde el dataset.

Valores de esta página: exportación 2026‑11‑22 (sha256 `d4bd55e2…`), semilla 0,
commits `80176cd` (E01–E06, E08, E09) y `c856f8a` (E07), árbol limpio. El
manifiesto de E07 registra `dff952c`: es el mismo árbol de código antes de
corregir sólo el texto de un mensaje de commit. Son resúmenes agregados.

> Ningún resultado de esta página constituye un desciframiento. "Significativo"
> significa "improbable bajo el modelo nulo indicado", no "con significado".

## Resumen de la auditoría (2026‑11‑28)

| Exp. | Antes | Ahora | Motivo del cambio |
|---|---|---|---|
| E02 sumas | 10 / 412 (BH) | **10 / 412 (BH), 7 con BY**; corpus z = 3.3 | Sin cambio sustantivo; se añade BY y z; se valida en E09 |
| E03 autocorrelación | 145 / 405 | 145 / 405 (119 con BY) | Sin cambio |
| E04 colores repetidos | 156 / 277 | **94 / 440** (79 con BY) | Nulo dentro de cada grupo; grupos monocromos excluidos; familia FDR completa |
| E05 color ↔ magnitud | 121 / 382 | **81 / 382** (63 con BY) | Nulo restringido a cada grupo |
| E06 agrupaciones | silueta "significativa" (p = 0.01) | **no significativa (p = 0.12)** | Nulo trivial sustituido por rasgos barajados |
| E07 Huánuco | KH0405, KH0491, KH0503 | **ningún candidato específico** | Modelo corregido con las bases; señuelos; corrección por selección |
| E08 procedencia | exactitud 0.37 | exactitud equilibrada 0.45 (azar 0.20) | Estandarización sólo en entrenamiento; nulo por unidades |
| E09 calibración | — | p ≤ 0.05 en 1.5 % con H₀; Jaccard entre semillas 0.91 | Nuevo |

## E01 · Calidad y completitud

Todas las invariantes documentadas se cumplen (18 pass, 5 warn, 0 fail). Las
advertencias son limitaciones conocidas (ordinales repetidos o con huecos,
incidencias técnicas, conexiones sin resolver, particiones con dos KH).

## E02 · Cuerdas suma frente a un modelo nulo

Nulo: permutación de valores dentro del registro (huecos fijos). B = 199, con
refinamiento a 9 999 si p ≤ 0.02 (procedimiento válido: METHODOLOGY §6.1).

- **Corpus:** 459 cuerdas suma frente a 392.8 ± 19.8 esperadas (z = 3.3). El
  p = 0.005 es el límite de resolución con B = 199: el valor real es menor.
- **Por registro:** 412 evaluables, 20 con p < 0.05 (≈ lo esperado por azar,
  20.6), pero **10 con q_BH < 0.05** y 7 con BY. Los significativos son
  KH0405, KH0491, KH0492, KH0503, KH0504, KH0506, KH0514, KH0447, KH0507 y
  KH0359 (mayoría de Incahuasi).
- **Lectura:** exceso global moderado, concentrado en un subconjunto pequeño.
- **Validez:** confirmada en E09 (calibración y estabilidad frente a la semilla).

## E03 · Dependencia secuencial de los valores

145 de 405 registros con dependencia lag‑1 tras BH (119 con BY): 124 positiva y
21 negativa. Compatible con organización por bloques de magnitud; no indica qué
representan. Limitación: la permutación global no separa la dependencia
dentro de los grupos de la que hay entre grupos.

## E04 · Repetición del orden de colores entre grupos

Pregunta reformulada: ¿se repite el **orden** de colores entre grupos
multicolores más de lo que explica la composición de cada grupo? Nulo:
permutación dentro de cada grupo; los grupos de un solo color no cuentan.

142 de 440 registros tienen algún par de grupos multicolores con la misma
secuencia; en **94** la repetición supera al nulo (q_BH < 0.05; 79 con BY).
La versión anterior (156 / 277) sobrestimaba el efecto: contaba grupos
monocromos y comparaba con un nulo que rompía las bandas de color.

## E05 · Asociación entre color y magnitud

η² de log10(valor) según el color. Con el nulo **restringido a cada grupo**,
81 de 382 registros (63 con BY); con el nulo global serían 121. La diferencia
(40 registros) corresponde a asociaciones explicadas por la organización en
grupos (p. ej., un grupo de un color con valores grandes). Asociación dentro de
un registro; no se generaliza a un "significado" del color.

## E06 · Agrupaciones estructurales

Enlace medio sobre 12 rasgos (496 registros, k = 6). Silueta 0.22 frente a 0.19
en datos con rasgos barajados (p = 0.12): **no hay evidencia de estructura de
grupos más allá de las distribuciones marginales de los rasgos**. Una
agrupación reúne el 81 % de los registros y otra tiene un solo registro. Las
agrupaciones de la interfaz son sólo descriptivas.

## E07 · Modelo de Huánuco (v0.2.0)

Modelo corregido con las bases oficiales: bloques estatal
(800 + 700) + 500 = 2000 y local (800 + 580) + 500 = 1880, evaluados por
separado; 4000 = cuatro waranqas, sin uso para puntuar; exclusión de QU10001.

| Control | Resultado |
|---|---|
| Registros elegibles | 563 (24 con < 5 cuerdas) |
| Exclusiones | QU10001 **no existe** en esta exportación (códigos QU0001–QU0600) |
| Presencia de valores frente a nulo de tamaño (BH) | KH0402 (q = 0.003), KH0473 (q = 0.046) |
| Robustez frente a la semilla | ρ = 0.999; 9/10 del top‑10 coinciden; mismos significativos |
| Sesgo por tamaño | Spearman score vs nº de cuerdas = 0.23; vs completitud = 0.07 |
| Registros con ≥ 3 valores de un bloque | 1 (oficial) frente a 3.1 de media con 200 señuelos (p = 0.98) |
| Mejor registro frente al mejor con señuelos (estadístico máximo) | KH0402, **p = 0.51** |

**KH0402** (UR162, Valle de Ica, Hacienda Callango Ocucaje) contiene 800, 1500,
500 y 2000 (falta 700); la relación 1500 + 500 = 2000 aparece dentro de una
ventana de 12 cuerdas, en grupos distintos. Ningún registro contiene 580, 1380 ni
1880.

**Lectura:** frente a registros simulados del mismo tamaño, KH0402 contiene más
valores del bloque estatal de lo esperable. Sin embargo, con estructuras señuelo
de igual forma y redondeo, el mejor registro del corpus coincide tanto como
KH0402 en la mitad de los casos, y los valores oficiales no aparecen más que los
señuelos en el conjunto del corpus. El nulo de tamaño es demasiado liberal porque
trata los valores como independientes, cuando los registros ricos en centenas y
millares redondos los acumulan. **Conclusión: no hay ningún candidato cuya
coincidencia sea específica del modelo de Huánuco.** KH0402 es el registro más
compatible, no un candidato respaldado.

**Candidatos anteriores (KH0405, KH0491, KH0503):** no contienen **ningún**
valor de los bloques. Su posición venía de rasgos genéricos (magnitud, nº de
grupos, sumas adyacentes) y de leer 4000 como un recuento. Quedan descartados
como candidatos de Huánuco; siguen siendo registros con estructura de sumas
significativa (E02).

## E08 · Predicción de procedencia con control de fuga

Centroide más cercano, 5 pliegues por unidad, estandarización ajustada sólo en
entrenamiento, procedencias con ≥ 15 registros (5 clases, 209 registros, 208
unidades). Exactitud equilibrada 0.45 frente a 0.20 de azar y 0.20 con
etiquetas permutadas por unidad (p = 0.005): los rasgos **sí** discriminan
procedencias por encima del azar. La exactitud simple (0.37) no supera a
predecir siempre la clase mayoritaria (0.43): el clasificador es inútil como
predictor, aunque la señal existe.

## E09 · Calibración y robustez de E02

- **Con H₀ impuesta** (valores de cada registro permutados una vez, mismo
  procedimiento de dos etapas): p ≤ 0.01 en 0 %, p ≤ 0.05 en 1.5 % y
  p ≤ 0.1 en 2.9 % de 412 registros; **0 descubrimientos** tras BH y BY. La
  prueba es conservadora (los estadísticos discretos concentran masa en p = 1);
  no produce falsos positivos.
- **Semillas 0 y 1:** 10 y 11 registros significativos; Jaccard 0.91.

## Limitaciones pendientes

- QU10001 no se encuentra en esta exportación; hace falta saber a qué ficha
  corresponde para aplicar la exclusión.
- El nulo de remuestreo de E07 ignora la dependencia de valores dentro de un
  registro; se usa junto con los señuelos, que sí la respetan.
- E03 y E05 no separan la dependencia entre grupos de la interna.
- Comparaciones múltiples corregidas dentro de cada experimento, no entre
  experimentos.
- La licencia de la exportación curada no está verificada (docs/DATA.md).

## Reproducir

```bash
make validate
make experiments            # E01–E09 (~35 min en un portátil)
uv run kryvanta experiments run E09_null_calibration --set robustness_seed=2
```
