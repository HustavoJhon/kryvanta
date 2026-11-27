# Kryvanta — Work plan

Kickoff: 18:30. Before kickoff only environment preparation is allowed.

## Phase 0 — Pre-kickoff (done / allowed)
- Repo, branches (`main`, `dev`), gitignore, architecture proposal.
- Toolchain verified: Python, uv, SQLite, Node, pnpm, Docker.
- Official materials present locally; integrity verified, not analysed.
- Python 3.13 pinned via uv; backend infra (FastAPI, settings, logging,
  error envelope, health, read-only data layer) with pytest/ruff/mypy.
- Frontend shell (layout, navigation, UI kit, loading/error/empty states).
- Makefile (`install`, `dev`, `check`, `build`, `verify-clean`).

## Phase 1 — Kickoff + 1h: understand
- Read the challenge and rules; write `docs/CHALLENGE.md` with scope and
  evaluation criteria.
- Decide frontend depth (React vs Streamlit) according to the challenge.
- Set `KRYVANTA_DATA_DIR`; add dataset-specific dependencies (pandas/polars).

## Phase 2 — Data foundation
- Schema exploration and data dictionary (`docs/DATA.md`).
- Reproducible ingest into `data/processed/`.
- Tests for loaders.

## Phase 3 — Core solution
- Domain logic in `core`, one numbered experiment per idea in `experiments/`.
- Record every decision and result in `docs/`.

## Phase 4 — API + frontend
- FastAPI endpoints over `core`; frontend views.

## Phase 5 — Polish and delivery (last 2–3 h)
- `make reproduce` from clean checkout, README, demo, slides.
- Freeze: merge `dev` → `main`, tag release.

## Git workflow
- Work on `dev`, small validated commits, short English messages.
- Only the owner's Git identity; no AI attribution lines.
- Push, merge to `main`, tags and deploys only with explicit owner approval.
