# AutoFix Agent — developer ergonomics.
# Run `make help` for the available targets.

.DEFAULT_GOAL := help
SHELL := /bin/bash

PY_IMAGE := autofix/sandbox-python:latest
NODE_IMAGE := autofix/sandbox-node:latest

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'

# ---- Sandbox images (build once; required before running real jobs) ----
.PHONY: sandbox-images
sandbox-images: ## Build the Python + Node sandbox execution images
	docker build -t $(PY_IMAGE) sandbox-images/python
	docker build -t $(NODE_IMAGE) sandbox-images/node

# ---- Docker Compose stack ----
.PHONY: up
up: ## Build and start the full stack (api + frontend)
	docker compose up --build

.PHONY: up-d
up-d: ## Start the stack in the background
	docker compose up --build -d

.PHONY: down
down: ## Stop the stack
	docker compose down

.PHONY: logs
logs: ## Tail stack logs
	docker compose logs -f

.PHONY: images
images: ## Build sandbox images via compose profile
	docker compose --profile images build

# ---- Backend (local, no Docker) ----
.PHONY: backend-install
backend-install: ## Create venv and install backend (dev extras)
	cd backend && python3.12 -m venv .venv && . .venv/bin/activate && \
		pip install -U pip && pip install -e ".[dev]"

.PHONY: backend-dev
backend-dev: ## Run the API locally with autoreload
	cd backend && . .venv/bin/activate && \
		PYTHONPATH="$$(pwd)" uvicorn app.main:app --reload --port 8000

.PHONY: backend-test
backend-test: ## Run the backend test suite
	cd backend && . .venv/bin/activate && PYTHONPATH="$$(pwd)" pytest -q

.PHONY: backend-lint
backend-lint: ## Lint the backend
	cd backend && . .venv/bin/activate && ruff check app tests

# ---- Frontend (local) ----
.PHONY: frontend-install
frontend-install: ## Install frontend dependencies
	cd frontend && npm install

.PHONY: frontend-dev
frontend-dev: ## Run the dashboard locally
	cd frontend && npm run dev

.PHONY: frontend-build
frontend-build: ## Production build of the dashboard
	cd frontend && npm run build
