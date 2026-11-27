# Kryvanta

Project for the Hackatón Global del Quipu 2026.

- Backend: Python 3.13, FastAPI, Pydantic (managed with `uv`)
- Frontend: React 19, TypeScript, Vite, Tailwind CSS v4 (managed with `pnpm`)
- Data: read-only SQLite access to a local dataset kept outside Git

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/PLAN.md](docs/PLAN.md).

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
make install          # uv python install 3.13 + uv sync --locked + pnpm install
cp .env.example .env  # optional; adjust settings
```

To enable data access, point `KRYVANTA_DATA_DIR` to your local copy of the
official dataset (absolute path, outside this repository). The dataset is never
committed, modified or redistributed; SQLite files are opened with
`mode=ro&immutable=1`.

## Run

```bash
make dev   # API on :8000 + frontend on :5173 (Ctrl+C stops both)
make api   # API only    → http://127.0.0.1:8000/api/docs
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

Frontend: `VITE_API_BASE_URL` (default `/api`), `KRYVANTA_API_URL` for the dev
proxy target (default `http://127.0.0.1:8000`).

## Layout

```
src/kryvanta/
  config.py        settings from env
  log.py           logging setup (text / JSON)
  errors.py        app exceptions with code + HTTP status
  data/            DataLocator + read-only SQLite
  api/             FastAPI app factory, error envelope, middleware, routes
tests/             pytest
web/src/
  components/ui    Button, Card, Badge, Spinner, Loading/Error/Empty states
  components/layout  AppShell, Sidebar, Header, API status
  lib/             API client, useAsync hook
  pages/           route pages
scripts/dev.sh     runs API + web together
```

## API conventions

- All endpoints live under `/api`. OpenAPI docs at `/api/docs`.
- Errors always return `{"error": {"code", "message", "details", "request_id"}}`.
- Every response carries an `x-request-id` header (echoed if the client sends one).
