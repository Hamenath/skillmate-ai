.DEFAULT_GOAL := help
COMPOSE := docker compose
DEV := $(COMPOSE) -f docker-compose.yml -f docker-compose.dev.yml
BE := cd backend &&
FE := cd frontend &&

help: ## Show targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

install: ## Install backend + frontend dependencies locally
	$(BE) uv sync
	$(FE) npm ci

up: ## Start the full stack (production-like images)
	$(COMPOSE) up --build -d
	@echo "App: http://localhost:8080  API docs: http://localhost:8000/docs"

dev: ## Start the stack with hot reload (backend, worker, Vite)
	$(DEV) up --build

down: ## Stop the stack
	$(COMPOSE) down

migrate: ## Apply database migrations (uses the running backend container if available)
	@if $(COMPOSE) ps --status running backend >/dev/null 2>&1 && $(COMPOSE) ps --status running backend | grep -q backend; then \
		$(COMPOSE) exec backend python -m app.cli migrate; else $(BE) uv run python -m app.cli migrate; fi

seed: ## Load skills, roles, questions and sample jobs (idempotent)
	@if $(COMPOSE) ps --status running backend 2>/dev/null | grep -q backend; then \
		$(COMPOSE) exec backend python -m app.cli seed; else $(BE) uv run python -m app.cli seed; fi

lint: ## ruff + mypy (backend), eslint + tsc (frontend)
	$(BE) uv run ruff check . && uv run ruff format --check . && uv run mypy app
	$(FE) npm run lint && npm run typecheck

test: ## Backend tests with coverage gate + frontend unit tests
	$(BE) uv run pytest --cov=app --cov-fail-under=70 -q
	$(FE) npm run test

test-e2e: ## Playwright smoke test against a running stack (default http://localhost:8080)
	$(FE) npx playwright test --trace off

audit: ## Dependency vulnerability audit
	$(BE) uv export --no-dev --no-hashes --format requirements-txt > /tmp/skillmate-req.txt && uv run pip-audit -r /tmp/skillmate-req.txt --disable-pip
	$(FE) npm audit --omit=dev --audit-level=high

build: ## Build Docker images
	$(COMPOSE) build

.PHONY: help install up dev down migrate seed lint test test-e2e audit build
