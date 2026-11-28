# Plan de trabajo

## Hecho

| Fase | Contenido |
|---|---|
| 0 · Infraestructura | uv + Python 3.13, FastAPI, configuración, logging, errores, Makefile, frontend base |
| 1 · Ingesta | Carga de sólo lectura, validación contra el LEEME (18 pass / 0 fail), `docs/DATA.md` |
| 2 · Motor científico | Valores y sumas, secuencias, color, motivos y grupos repetidos, clustering, similitud, estadística, modelo de referencia, ranking explicable |
| 3 · Experimentos | E01–E08 reproducibles con manifiesto; refinamiento de p‑valores; `docs/EXPERIMENTS.md` |
| 4 · API | Endpoints de corpus, registros, comparación, patrones, ranking, experimentos (con trabajos en segundo plano), documentación |
| 5 · Asistente | Herramientas con evidencia etiquetada, bucle agnóstico, proveedores Anthropic y offline |
| 6 · Interfaz | Panel, explorador, ficha con 2D/3D, comparador, patrones, ranking, experimentos, asistente, datos, metodología |
|## Pendiente / siguiente

1. **QU10001:** el código no existe en la exportación (QU0001–QU0600). Confirmar
   con las bases a qué ficha corresponde y actualizar `models/huanuco.json`.
2. **Condiciones de uso de la exportación curada:** leer las bases oficiales o
   consultar a los organizadores y al equipo OKR (okr-team@googlegroups.com).
3. **Ruta pública OKR:** con autorización para descargar el zip de Zenodo
   (79.8 MB), escribir `ingest/okr.py` y validarlo contra la exportación.
4. **Huánuco, siguiente paso científico:** un nulo que conserve la dependencia de
   valores dentro de cada registro (p. ej., remuestrear registros completos de
   magnitud comparable), y análisis de sensibilidad a `window` y a los pesos.
5. **E03/E05:** separar la dependencia dentro de los grupos de la que hay entre
   grupos.
6. **Asistente:** prueba con Claude real (requiere autorización de coste) y un
   conjunto de preguntas con respuestas verificables.
7. Interacción con teclado para seleccionar cuerdas en la vista 2D (hoy la
   tabla es la alternativa accesible).

puestas verificables.
4. Sensibilidad de E02 y del ranking a `max_window`, `min_target` y `mode`.
5. Estabilidad del clustering (bootstrap por grupos) y alternativas a k fijo.
6. Intervalos posicionales de color (`colores.inicio_cm/fin_cm`) en la
   visualización.

## Flujo Git

- Trabajo en `dev`, commits pequeños validados con `make check`, mensajes breves
  en inglés, sólo con la identidad del propietario y sin atribuciones de IA.
- Push, merge a `main`, tags y despliegues sólo con aprobación explícita.
