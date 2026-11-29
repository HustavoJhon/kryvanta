# Kryvanta

Plataforma de investigación computacional de quipus (khipus): ciencia de datos,
estadística, IA y visualización interactiva sobre el Open Khipu Repository.

KRYVANTA separa explícitamente **datos observados**, **resultados derivados**,
**resultados estadísticos** (frente a modelos nulos), **hipótesis** (modelos de
referencia como el de Huánuco) y **especulación**. Ninguna coincidencia
estadística se presenta como un desciframiento.

- Backend: Python 3.13, FastAPI, Pydantic, Polars, NumPy, SciPy (gestionado con `uv`)
- Frontend: React 19, TypeScript, Vite, Tailwind CSS v4, three.js (gestionado con `pnpm`)
- Datos: SQLite de sólo lectura fuera de Git (`KRYVANTA_DATA_DIR`)
- IA: asistente con herramientas sobre los datos del sistema; proveedor intercambiable (Claude u offline)

Documentación: [metodología](docs/METHODOLOGY.md) ·
[experimentos y resultados](docs/EXPERIMENTS.md) · [datos y licencia](docs/DATA.md) ·
[arquitectura](docs/ARCHITECTURE.md) · [nomenclaturas](docs/NOMENCLATURE.md) · [plan](docs/PLAN.md)

## Requirements

| Tool  | Version |
|-------|---------|
| uv    | ≥ 0.11 (installs Python 3.13 itself) |
| Node  | ≥ 22    |
| pnpm  | ≥ 11    |
| make  | GNU Make |

You do **not** need a system Python 3.13 or `pip`: `uv` downloads and pins the
interpreter declared in `.python-version`. Always run Python through `uv run`
(or `source .venv/bin/activate`), never the system `python`/`pip`.

## Setup

```bash
make install          # Python 3.13 + deps + pnpm install; creates .env if missing
```

The dataset is included in this private repository (`quipus_hackathon_sqlite/`,
`quipus_hackathon_csv/`); `make install` creates `.env` pointing to it. The files
are never modified: SQLite is opened with `mode=ro&immutable=1`. Do not
redistribute them outside the team (see [docs/DATA.md](docs/DATA.md)).

## Science

```bash
make validate      # validate the dataset (documented invariants)
make experiments   # run E01–E10; results + manifests in results/
uv run kryvanta experiments run E02_sum_relations --set n_resamples=999
uv run kryvanta experiments verify   # check stored results against their manifest hash
make okr-fetch     # download + verify the public OKR 2.1.0 release (Zenodo, MD5)
make okr-compare   # cord-by-cord comparison OKR vs curated export
KRYVANTA_DATA_SOURCE=okr make experiments   # analyse the public release instead
```

## Research assistant

Set `ANTHROPIC_API_KEY` (or run `ant auth login`) to use Claude
(`claude-opus-5-5`). Without credentials the assistant runs in **offline**
mode: it routes the question to the same tools and shows the evidence
without writing prose. Choose with `KRYVANTA_LLM_PROVIDER=auto|anthropic|offline`.

## Run

```bash
make dev   # API on :8000 + frontend on :5173 (Ctrl+C stops both)
make api   # API only      → http://127.0.0.1:8000/api/docs
make web   # frontend only → http://localhost:5173 (proxies /api to :8000)
```

## Quality

```bash
make check         # lint + typecheck + tests (backend and frontend)
make test          # pytest + vitest
make lint          # ruff + oxlint
make typecheck     # mypy --strict + tsc
make format        # ruff autofix + format
make build         # production frontend build
make verify-clean  # clone HEAD to a temp dir and run install + check + build
```

Run `make check` before every commit.

## Configuration

All settings are environment variables with prefix `KRYVANTA_` (see
[.env.example](.env.example)):

| Variable | Default | Purpose |
|----------|---------|---------|
| `KRYVANTA_ENV` | `development` | `development` enables auto-reload |
| `KRYVANTA_LOG_LEVEL` | `INFO` | Root log level |
| `KRYVANTA_LOG_JSON` | `false` | JSON-lines logs |
| `KRYVANTA_API_HOST` / `KRYVANTA_API_PORT` | `127.0.0.1` / `8000` | API bind address |
| `KRYVANTA_CORS_ORIGINS` | Vite dev origins | JSON list of allowed origins |
| `KRYVANTA_DATA_DIR` | unset | Local dataset directory (read-only) |
| `KRYVANTA_RESULTS_DIR` | `results` | Experiment runs and cache (gitignored) |
| `KRYVANTA_DATA_SOURCE` | `export` | `export` (curated SQLite) or `okr` (public release in `KRYVANTA_OKR_DIR`) |
| `KRYVANTA_LLM_PROVIDER` | `auto` | `auto`, `anthropic` or `offline` |
| `KRYVANTA_LLM_MODEL` / `KRYVANTA_LLM_EFFORT` | `claude-opus-5-5` / `medium` | Assistant model settings |

Frontend: `VITE_API_BASE_URL` (default `/api`), `KRYVANTA_API_URL` for the dev
proxy target (default `http://127.0.0.1:8000`).

## Layout

```
src/kryvanta/
  ingest/          read-only loading + validation of the source SQLite
  core/            scientific engine (values, colors, sequences, patterns,
                   compare, stats, reference models, ranking)
  experiments/     registry, runner and E01–E08 definitions
  services/        workspace: lazy corpus + content-addressed cache
  assistant/       tools, provider-neutral loop, providers
  api/             FastAPI app, routes, error envelope, middleware
models/            reference models (e.g. huanuco.json, provisional)
tests/             pytest (synthetic fixtures + real-data tests if configured)
web/src/           React app: pages, khipu 2D/3D views, UI kit
docs/              methodology, experiments, data, architecture, plan
```

Tests marked `realdata` run only when `KRYVANTA_DATA_DIR` points to the dataset.

## API conventions

- All endpoints live under `/api`. OpenAPI docs at `/api/docs`.
- Errors always return `{"error": {"code", "message", "details", "request_id"}}`.
- Every response carries an `x-request-id` header (echoed if the client sends one).
