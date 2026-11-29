.DEFAULT_GOAL := help

COMPOSE_FILE    = infra/docker-compose.yml
BACKEND_DIR     = backend
FRONTEND_DIR    = frontend
VENV_DIR        = $(BACKEND_DIR)/.venv
VENV_BIN        = $(VENV_DIR)/bin
PYTHON_BIN      = $(VENV_BIN)/python
BACKEND_PORT    = 8000
FRONTEND_PORT   = 3000

VENV_STAMP      = $(VENV_DIR)/.bootstrap-stamp
DEPS_STAMP      = $(VENV_DIR)/.deps-stamp
FE_DEPS_STAMP   = $(FRONTEND_DIR)/node_modules/.install-stamp

# ── Help ──────────────────────────────────────────────────

.PHONY: help
help: ## Show available Make targets
	@awk 'BEGIN {FS = ":.*## "; printf "\nAvailable targets:\n\n"} /^[a-zA-Z0-9_.-]+:.*## / {printf "  %-20s %s\n", $$1, $$2} END {printf "\n"}' $(MAKEFILE_LIST)

# ── Docker ────────────────────────────────────────────────

.PHONY: up down logs ps clean-docker

up: ## Build and start the full Docker stack
	docker compose -f $(COMPOSE_FILE) up -d --build --remove-orphans

down: ## Stop the Docker stack and remove orphans
	docker compose -f $(COMPOSE_FILE) down --remove-orphans

logs: ## Follow Docker logs for the full stack
	docker compose -f $(COMPOSE_FILE) logs -f --tail=200

ps: ## Show Docker service status
	docker compose -f $(COMPOSE_FILE) ps

clean-docker: ## Stop stack and remove volumes (destroys data)
	docker compose -f $(COMPOSE_FILE) down --remove-orphans -v

# ── Backend (local dev) ──────────────────────────────────

PYTHON3 := $(shell command -v python3.12 2>/dev/null || echo python3)

$(VENV_STAMP): Makefile
	cd $(BACKEND_DIR) && $(PYTHON3) -m venv .venv
	$(VENV_BIN)/pip install --upgrade pip setuptools wheel
	touch $(VENV_STAMP)

.PHONY: backend-venv
backend-venv: $(VENV_STAMP) ## Create the backend virtualenv

$(DEPS_STAMP): $(BACKEND_DIR)/requirements.txt Makefile | $(VENV_STAMP)
	$(VENV_BIN)/pip install -r $(BACKEND_DIR)/requirements.txt
	touch $(DEPS_STAMP)

.PHONY: backend-sync
backend-sync: $(DEPS_STAMP) ## Install backend dependencies into the virtualenv

.PHONY: backend-dev
backend-dev: backend-sync ## Run the backend locally with auto-reload
	cd $(BACKEND_DIR) && .venv/bin/python -m uvicorn app.main:app --reload --host 0.0.0.0 --port $(BACKEND_PORT)

# ── Frontend (local dev) ─────────────────────────────────

$(FE_DEPS_STAMP): $(FRONTEND_DIR)/package.json $(FRONTEND_DIR)/package-lock.json
	cd $(FRONTEND_DIR) && npm ci
	touch $(FE_DEPS_STAMP)

.PHONY: frontend-install
frontend-install: $(FE_DEPS_STAMP) ## Install frontend dependencies

.PHONY: frontend-dev
frontend-dev: frontend-install ## Run the frontend dev server (port 3000)
	cd $(FRONTEND_DIR) && npm run dev

.PHONY: frontend-build
frontend-build: frontend-install ## Build the frontend for production
	cd $(FRONTEND_DIR) && npm run build

# ── Database ──────────────────────────────────────────────

.PHONY: migrate migration seed resetdb docker-migrate docker-seed docker-resetdb

migrate: backend-sync ## Apply Alembic migrations (local venv)
	cd $(BACKEND_DIR) && $(CURDIR)/$(VENV_BIN)/python -m alembic upgrade head

migration: backend-sync ## Create a new Alembic migration (name="<message>")
	cd $(BACKEND_DIR) && $(CURDIR)/$(VENV_BIN)/python -m alembic revision --autogenerate -m "$(name)"

seed: backend-sync migrate ## Seed the database (local venv)
	cd $(BACKEND_DIR) && $(CURDIR)/$(VENV_BIN)/python -m scripts.seed

resetdb: backend-sync ## Drop/recreate DB, migrate, and seed (local venv)
	@echo "Dropping and recreating the sigauth database..."
	docker compose -f $(COMPOSE_FILE) exec -T postgres psql -U sigauth -d postgres \
		-c "DROP DATABASE IF EXISTS sigauth WITH (FORCE);" \
		-c "CREATE DATABASE sigauth OWNER sigauth;"
	cd $(BACKEND_DIR) && $(CURDIR)/$(VENV_BIN)/python -m alembic upgrade head
	cd $(BACKEND_DIR) && $(CURDIR)/$(VENV_BIN)/python -m scripts.seed

docker-migrate: ## Apply Alembic migrations inside Docker backend
	docker compose -f $(COMPOSE_FILE) exec -T backend python -m alembic upgrade head

docker-seed: docker-migrate ## Seed the database inside Docker backend
	docker compose -f $(COMPOSE_FILE) exec -T backend python -m scripts.seed

docker-resetdb: ## Drop/recreate DB, migrate, and seed (all via Docker)
	@echo "Dropping and recreating the sigauth database..."
	docker compose -f $(COMPOSE_FILE) exec -T postgres psql -U sigauth -d postgres \
		-c "DROP DATABASE IF EXISTS sigauth WITH (FORCE);" \
		-c "CREATE DATABASE sigauth OWNER sigauth;"
	docker compose -f $(COMPOSE_FILE) exec -T backend python -m alembic upgrade head
	docker compose -f $(COMPOSE_FILE) exec -T backend python -m scripts.seed
	docker compose -f $(COMPOSE_FILE) restart backend

# ── Quality ───────────────────────────────────────────────

.PHONY: lint format

lint: backend-sync ## Run backend linter (ruff)
	cd $(BACKEND_DIR) && $(CURDIR)/$(VENV_BIN)/python -m ruff check .

format: backend-sync ## Format backend code (ruff)
	cd $(BACKEND_DIR) && $(CURDIR)/$(VENV_BIN)/python -m ruff format .

# ── Housekeeping ──────────────────────────────────────────

.PHONY: clean env-setup

clean: ## Remove local dependency installs and caches
	rm -rf $(VENV_DIR) $(FRONTEND_DIR)/node_modules .cache

env-setup: ## Copy .env.example to .env if .env doesn't exist
	@if [ ! -f .env ]; then cp .env.example .env && echo "Created .env from .env.example"; else echo ".env already exists, skipping"; fi
