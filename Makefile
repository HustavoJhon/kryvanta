.DEFAULT_GOAL := help
SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c

UV   ?= uv
PNPM ?= pnpm
WEB  := web
PY_SRC := src tests

.PHONY: help
help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[33m%-14s\033[0m %s\n", $$1, $$2}'

## ---- Setup ----
.PHONY: install install-py install-web
install: install-py install-web ## Install all dependencies (locked)
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example")

install-py: ## Install Python 3.13 + backend deps with uv
	$(UV) python install 3.13
	$(UV) sync --locked

install-web: ## Install frontend deps with pnpm
	cd $(WEB) && $(PNPM) install --frozen-lockfile

## ---- Run ----
.PHONY: dev api web
dev: ## Run backend and frontend together (Ctrl+C stops both)
	./scripts/dev.sh

api: ## Run the API (http://127.0.0.1:8000/api/docs)
	$(UV) run kryvanta serve

## ---- Science ----
.PHONY: validate experiments experiments-list okr-fetch okr-compare
validate: ## Validate the dataset against its documented guarantees
	$(UV) run kryvanta validate

experiments: ## Run all experiments (E01-E08); results in results/
	$(UV) run kryvanta experiments run all

okr-fetch: ## Download and verify the public OKR 2.1.0 release (Zenodo)
	./scripts/fetch_okr.sh

okr-compare: ## Compare the OKR release with the curated export cord by cord
	$(UV) run kryvanta okr compare

experiments-list: ## List experiments
	$(UV) run kryvanta experiments list

web: ## Run the frontend dev server (http://localhost:5173)
	cd $(WEB) && $(PNPM) dev

## ---- Quality ----
.PHONY: test test-py test-web lint lint-py lint-web format typecheck typecheck-py typecheck-web check
test: test-py test-web ## Run all tests

test-py:
	$(UV) run pytest

test-web:
	cd $(WEB) && $(PNPM) test

lint: lint-py lint-web ## Lint everything

lint-py:
	$(UV) run ruff check $(PY_SRC)
	$(UV) run ruff format --check $(PY_SRC)

lint-web:
	cd $(WEB) && $(PNPM) lint --deny-warnings

format: ## Auto-format Python code
	$(UV) run ruff check --fix $(PY_SRC)
	$(UV) run ruff format $(PY_SRC)

typecheck: typecheck-py typecheck-web ## Type-check everything

typecheck-py:
	$(UV) run mypy

typecheck-web:
	cd $(WEB) && $(PNPM) typecheck

check: lint typecheck test ## Lint + typecheck + tests (run before every commit)

## ---- Build ----
.PHONY: build clean verify-clean
build: ## Build the frontend for production
	cd $(WEB) && $(PNPM) build

clean: ## Remove caches and build outputs
	rm -rf .pytest_cache .ruff_cache .mypy_cache $(WEB)/dist $(WEB)/node_modules/.tmp
	find src tests -name __pycache__ -type d -prune -exec rm -rf {} +

verify-clean: ## Clone HEAD into a temp dir and run install + check + build there
	@tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; \
	git clone -q . "$$tmp/kryvanta"; \
	$(MAKE) -C "$$tmp/kryvanta" install check build; \
	echo "verify-clean: OK"
