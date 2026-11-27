# Experimentos y resultados

Todos los experimentos se ejecutan con `make experiments` (o
`uv run kryvanta experiments run <id> --set clave=valor`). Cada ejecución
guarda en `results/experiments/<id>/<run_id>/` un `manifest.json` (parámetros,
semilla, sha256 del dataset, versión del código, commit y huella del motor) y un
`result.json`. Los resultados no se versionan: se regeneran desde el dataset.

Los valores citados aquí corresponden a la exportación 2026‑11‑22 (sha256
`d4bd55e2…`), semilla 0. Son resúmenes agregados; no reproducen datos del
dataset.

> Ningún resultado de esta página constituye un desciframiento. "Significativo"
> significa "improbable bajo el modelo nulo indicado", no "con significado".

## E01 · Calidad y completitud

Todas las invariantes documentadas se cumplen (18 pass, 5 warn, 0 fail): conteos
del LEEME, `valor` = Σ contribuciones de nudos en cada cuerda, NULL ≠ 0, integridad
referencial y relación 1:1 entre `grupo_particion` y la unidad QU. Las
advertencias son limitaciones conocidas (ordinales repetidos o con huecos,
incidencias técnicas, conexiones sin resolver, particiones con dos KH).

## E02 · Cuerdas suma frente a un modelo nulo

*H1:* hay más cuerdas que igualan la suma de un bloque contiguo adyacente que si
el orden de los valores fuera aleatorio. Nulo: permutación de valores dentro del
registro con huecos fijos. B = 199, con refinamiento a 9 999 si p ≤ 0.02.

- **Corpus:** 459 cuerdas suma observadas frente a 392.8 esperadas (×1.17;
  p = 0.005 con B = 199, el mínimo posible).
- **Por registro:** 412 registros evaluables. 20 tienen p < 0.05, prácticamente
  lo esperado por azar (20.6). Tras BH, **10 registros mantienen q < 0.05**, con
  p = 1·10⁻⁴ tras el refinamiento; muchos son de Incahuasi.
- **Lectura:** el exceso global es moderado. La estructura de sumas adyacentes
  no es un rasgo general del corpus: se concentra en un subconjunto pequeño de
  registros.
- **Corrección metodológica:** la primera versión (sólo B = 199) no podía
  declarar significativo ningún registro con FDR (p mínimo 0.005 × 412 tests
  > 0.05). El refinamiento en dos etapas lo resolvió.

## E03 · Dependencia secuencial de los valores

Correlación lag‑1 de log10(valor), prueba bilateral contra permutación.
145 de 405 registros con dependencia tras FDR: 124 positiva (valores vecinos
parecidos) y 21 negativa (alternancia). Compatible con organización por bloques
de magnitud; no indica qué representan.

## E04 · Grupos con secuencias de color repetidas

Pares de grupos con secuencias de color idénticas frente a permutación de
colores con fronteras fijas. 156 de 277 registros con ≥ 3 grupos superan el nulo
tras FDR. La repetición de patrones de color entre grupos es frecuente y no
aleatoria.

## E05 · Asociación entre color y magnitud

η² de log10(valor) según el símbolo de color, frente a permutación de colores.
En 121 de 382 registros el color se asocia con la magnitud tras FDR. Es una
asociación dentro de cada registro; no se generaliza a un "significado" del
color entre quipus.

## E06 · Agrupaciones estructurales

Enlace medio sobre 12 rasgos estandarizados (496 registros con ≥ 10 cuerdas),
k = 6. Silueta 0.22 frente a −0.19 con etiquetas permutadas (p = 0.01). Los
tamaños están muy desequilibrados (400 / 78 / 9 / 6 / 2 / 1): la separación la
dominan pocos registros atípicos (p. ej., muy grandes o con muchos grupos). Son
agrupaciones descriptivas; no se proponen como tipologías.

## E07 · Ranking de compatibilidad con el modelo de Huánuco

Modelo **provisional** (`models/huanuco.json`); varios parámetros están sin
verificar. 421 registros elegibles y 166 excluidos por tamaño o completitud.

- Controles de sesgo: Spearman entre el score y el nº de cuerdas = 0.22; entre el
  score y la completitud de valores = −0.04. El ranking no es un simple
  indicador de tamaño, aunque lo favorece levemente.
- 11 registros tienen una estructura de sumas significativa tras FDR.
- Los primeros puestos mezclan perfiles distintos: registros con sumas
  significativas pero magnitudes alejadas del total esperado, registros con
  magnitudes y cifras redondas compatibles pero sin estructura de sumas, y sólo
  **tres** (KH0405, KH0491, KH0503) que combinan sumas significativas (q ≈ 0.011)
  con un total del orden esperado (puntuación ≥ 0.76). Esos tres son los
  candidatos más coherentes con el modelo **tal como está parametrizado**; esto
  depende de parámetros sin verificar.
- **Interpretación permitida:** "estos registros comparten rasgos medibles con
  las expectativas del modelo". **No permitida:** "este quipu es el registro de
  Huánuco".

## E08 · Predicción de procedencia con control de fuga

Clasificador de centroide más cercano sobre los rasgos, con validación cruzada
por grupos (5 pliegues por `grupo_particion`) y procedencias con ≥ 15 registros.
Exactitud 0.37 frente a 0.19 con etiquetas permutadas (p = 0.005), pero
**inferior a predecir siempre la clase mayoritaria (0.43)**. Los rasgos tienen
algo de señal de procedencia, pero este clasificador no sirve para predecirla.
El experimento sirve sobre todo como plantilla de evaluación sin fuga.

## Reproducir

```bash
make validate      # comprobaciones del dataset
make experiments   # E01–E08 (~15 min en un portátil)
uv run kryvanta experiments run E02_sum_relations --set n_resamples=999 --set seed=1
```
