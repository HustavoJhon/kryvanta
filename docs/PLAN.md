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
| 7 · Rigor (fase 2 del producto) | Modelo de Huánuco corregido con las bases; auditoría E02–E08; E09 calibración; especificidad con señuelos; licencias; asistente sin fallback; rendimiento, accesibilidad AA y consistencia API |

## En curso (fase 3 del producto)

1. Nomenclaturas y QU10001 (`docs/NOMENCLATURE.md`).
2. Nulo de E07 que conserve la dependencia interna de cada registro.
3. Sensibilidad del modelo de Huánuco a ventanas, pesos y parámetros.
4. Presentación de resultados negativos.
5. Ingesta reproducible de la publicación pública OKR 2.1.0.
6. Accesibilidad del explorador 2D (teclado).
7. Pruebas de integración del asistente sin coste.
8. Trazabilidad de experimentos.

## Flujo Git

- Trabajo en `dev`, commits pequeños validados con `make check`, mensajes breves
  en inglés, sólo con la identidad del propietario y sin atribuciones de IA.
- Al terminar cada fase, si todas las validaciones pasan: merge de `dev` en
  `main` y push de ambas ramas. Despliegues sólo con aprobación explícita.
