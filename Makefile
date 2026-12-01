# AulaVision: comandos de desarrollo. `make install` una vez, luego `make dev`.
PY ?= python3
VENV := backend/.venv
BIN := $(VENV)/bin
BACKEND_PORT ?= 8000

.PHONY: install dev dev-backend dev-frontend test lint types samples check

$(BIN)/python:
	$(PY) -m venv $(VENV)

install: $(BIN)/python
	$(BIN)/pip install -q -e 'backend[dev,scan]'
	cd frontend && npm install

# Levanta backend (:8000) y frontend (:5173) en paralelo; Ctrl+C detiene ambos.
# Si el 8000 está ocupado: make dev BACKEND_PORT=8010
dev:
	$(MAKE) -j2 dev-backend dev-frontend

dev-backend:
	cd backend && .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port $(BACKEND_PORT)

dev-frontend:
	cd frontend && BACKEND_URL=http://localhost:$(BACKEND_PORT) npm run dev

test:
	cd backend && .venv/bin/pytest -q
	cd frontend && npm run typecheck && npm test

lint:
	cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy app scripts
	cd frontend && npm run lint

# Regenera el JSON Schema y los tipos TS desde el modelo Pydantic.
types:
	cd backend && .venv/bin/python -m scripts.export_schema
	cd frontend && npm run types

samples:
	cd backend && .venv/bin/python -m scripts.make_samples

check: lint test
