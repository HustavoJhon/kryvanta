# Arquitectura

KRYVANTA es una plataforma de investigación computacional de quipus: un motor
científico en Python, una API FastAPI, un asistente de IA con proveedor
intercambiable y una aplicación React.

## Capas

```
 dataset fuente (SQLite, sólo lectura, fuera de Git)   models/*.json (modelos de referencia)
        │ KRYVANTA_DATA_DIR                                   │
        ▼                                                     ▼
 ┌────────────┐   ┌──────────────────────────┐   ┌────────────────────┐
 │ ingest     │──▶│ core                     │◀──│ experiments        │
 │ carga +    │   │ model · values · colors  │   │ registro + runner  │
 │ validación │   │ sequences · patterns     │   │ E01–E08            │
 └────────────┘   │ compare · stats          │   └─────────┬──────────┘
                  │ reference · ranking      │             │ results/ (JSON + manifest)
                  └────────────┬─────────────┘             │
                               ▼                           ▼
                  ┌──────────────────────────────────────────────┐
                  │ services.Workspace (carga perezosa + caché    │
                  │ con clave = dataset + parámetros + motor)     │
                  └───────┬───────────────────────┬──────────────┘
                          ▼                       ▼
                  ┌──────────────┐        ┌──────────────────┐
                  │ api (FastAPI)│◀───────│ assistant         │
                  │ /api/*       │        │ tools · providers │
                  └──────┬───────┘        └──────────────────┘
                         ▼
                  ┌──────────────┐
                  │ web (React)  │
                  └──────────────┘
```

| Módulo | Responsabilidad |
|---|---|
| `ingest/` | Abre el SQLite en modo `ro&immutable`, comprueba el esquema, carga tablas con NULL preservados (`corpus.py`) y valida las garantías documentadas (`validate.py`). |
| `core/` | Funciones puras sin dependencias de web. Definiciones en `docs/METHODOLOGY.md`. |
| `experiments/` | Cada experimento declara pregunta, hipótesis, modelo nulo y parámetros. El runner guarda manifiesto y resultado. |
| `services/workspace.py` | Carga perezosa del corpus, registros y rasgos; caché en disco de artefactos derivados con clave = sha256 del dataset + parámetros + huella del código de `core/` y `models/`. |
| `assistant/` | Herramientas de sólo lectura con evidencia etiquetada, bucle agnóstico al proveedor y proveedores `anthropic` y `offline`. |
| `api/` | Rutas: `corpus`, `khipus`, `compare`, `patterns`, `models`, `ranking`, `experiments`, `jobs`, `docs-md`, `assistant`, `health`. Errores con formato uniforme. |
| `web/` | React 19 + TS + Vite + Tailwind v4. Visualización 2D (SVG) y 3D (three.js, carga diferida). |

## Formatos

- **Datos originales:** SQLite (no se modifica; abierto como inmutable).
- **Derivados:** JSON en `results/cache/` y `results/experiments/` (gitignored,
  regenerables). El manifiesto de cada run fija la procedencia.
- **Modelos de referencia:** JSON versionado en `models/`, validado con Pydantic.

## Decisiones

- **Polars** para tablas (NULL nativo); **NumPy** para secuencias (NaN = ausente).
- **Una secuencia por ficha KH**, nunca por unidad QU con varias fichas.
- **Monte Carlo con semilla explícita** y refinamiento en dos etapas para que los
  q‑valores tengan resolución.
- **Proveedor LLM desacoplado:** el bucle de herramientas es propio; cada
  proveedor sólo traduce turnos. Sin credenciales, el modo offline muestra la
  evidencia sin redactarla.
- **Caché basada en contenido:** cambiar un algoritmo invalida los artefactos;
  nunca se sirve un resultado de código anterior.
