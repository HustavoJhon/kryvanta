# Kryvanta — Architecture proposal (pre-kickoff)

Status: **proposal only**. Nothing here is implemented yet. Challenge-specific
logic starts after the official kickoff.

## Principles

- The official dataset is **read-only**: never modified, copied into the repo
  or redistributed. It is referenced by path through an environment variable.
- Every result must be reproducible from a clean checkout with one command.
- Small, independent layers so work can proceed in parallel.

## Layers

```
 official dataset (read-only, outside repo)
        │  KRYVANTA_DATA_DIR
        ▼
 ┌──────────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
 │  ingest      │──▶│  core        │──▶│  api         │──▶│  web         │
 │ SQLite (ro)  │   │ pure Python  │   │ FastAPI      │   │ Vite + React │
 │ loaders      │   │ domain logic │   │ JSON + docs  │   │ TypeScript   │
 └──────────────┘   └──────────────┘   └──────────────┘   └──────────────┘
        │                  │
        ▼                  ▼
 data/processed/      experiments/ + reports/
 (derived, ignored)   (scripts, documented outputs)
```

- **ingest**: opens the SQLite file with `?mode=ro` / `immutable=1` URIs,
  exposes typed loaders. Derived tables go to `data/processed/` (gitignored,
  rebuilt by script).
- **core**: framework-free functions, unit-tested with pytest.
- **api**: thin FastAPI layer over `core`.
- **web**: Vite + React + TypeScript, consuming the API. Fallback if time is
  short: Streamlit app on top of `core`.

## Proposed layout

```
kryvanta/
├── src/kryvanta/{ingest,core,api}/
├── tests/
├── experiments/        # numbered, reproducible scripts
├── web/                # frontend
├── data/{raw,processed}/  # gitignored
├── docs/
├── pyproject.toml      # managed with uv
└── Makefile            # setup / test / run / reproduce
```

## Tooling

| Area      | Choice                                   |
|-----------|------------------------------------------|
| Python    | 3.13 via `uv` (pinned with `.python-version`) |
| Deps      | `uv` lockfile                            |
| Data      | stdlib `sqlite3`, pandas or polars       |
| API       | FastAPI + uvicorn                        |
| Quality   | ruff, pytest                             |
| Frontend  | pnpm + Vite + React + TS                 |
