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

## Pendiente / siguiente

1. **Verificar el modelo de Huánuco** contra la edición de la Visita y la
   definición oficial; actualizar `models/huanuco.json` y marcar los parámetros
   como `verified_source`.
2. **Revisar las condiciones de uso** de la exportación curada fuera del evento;
   si es necesario, ingerir directamente la publicación pública OKR 2.1.0.
3. Prueba del asistente con un proveedor LLM real (requiere credenciales) y un
   conjunto de evaluación de preguntas con respuestas verificables.
4. Sensibilidad de E02 y del ranking a `max_window`, `min_target` y `mode`.
5. Estabilidad del clustering (bootstrap por grupos) y alternativas a k fijo.
6. Intervalos posicionales de color (`colores.inicio_cm/fin_cm`) en la
   visualización.

## Flujo Git

- Trabajo en `dev`, commits pequeños validados con `make check`, mensajes breves
  en inglés, sólo con la identidad del propietario y sin atribuciones de IA.
- Push, merge a `main`, tags y despliegues sólo con aprobación explícita.
