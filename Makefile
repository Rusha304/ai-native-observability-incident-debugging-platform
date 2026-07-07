.PHONY: setup infra-up infra-up-lite infra-down infra-clean db-init load-runbooks dev traffic inject-latency inject-errors inject-intermittent reset-failure ask test lint format smoke-test export-telemetry load-test load-test-throughput

PYTHON := .venv/bin/python
PIP := .venv/bin/pip
PYTEST := .venv/bin/pytest
RUFF := .venv/bin/ruff

setup:
	@PY=$$(command -v python3.12 || command -v python3.11 || command -v python3); \
	$$PY -c "import sys; assert sys.version_info >= (3, 11), 'Python 3.11+ required (see docs/MAC_SETUP.md)'"; \
	test -d .venv || $$PY -m venv .venv; \
	.venv/bin/pip install --upgrade pip; \
	.venv/bin/pip install -e ".[dev]"; \
	test -f .env || cp .env.example .env; \
	echo "Setup complete. Run: make infra-up-lite && make load-runbooks && make dev"

infra-up:
	docker compose up -d
	@echo "Waiting for infrastructure..."
	@sleep 5
	@$(MAKE) db-init

infra-up-lite:
	docker compose -f docker-compose.lite.yml up -d
	@echo "Waiting for infrastructure..."
	@sleep 5
	@$(MAKE) db-init

infra-down:
	docker compose down 2>/dev/null || true
	docker compose -f docker-compose.lite.yml down 2>/dev/null || true

infra-clean:
	@echo "WARNING: This removes Docker volumes and all local telemetry data."
	@read -p "Continue? [y/N] " confirm && [ "$$confirm" = "y" ] || exit 1
	docker compose down -v 2>/dev/null || true
	docker compose -f docker-compose.lite.yml down -v 2>/dev/null || true

db-init:
	$(PYTHON) -c "from obs_platform.storage.clickhouse import ensure_schema; ensure_schema()"

load-runbooks:
	$(PYTHON) scripts/load_runbooks.py

dev:
	$(PYTHON) scripts/run_dev.py

traffic:
	$(PYTHON) scripts/generate_traffic.py

inject-latency:
	$(PYTHON) scripts/inject_failure.py latency

inject-errors:
	$(PYTHON) scripts/inject_failure.py errors

inject-intermittent:
	$(PYTHON) scripts/inject_failure.py intermittent

reset-failure:
	$(PYTHON) scripts/reset_failure.py

ask:
	$(PYTHON) scripts/ask.py $(QUESTION)

test:
	$(PYTEST) tests/ -v

lint:
	$(RUFF) check .

format:
	$(RUFF) format .

smoke-test:
	$(PYTHON) scripts/smoke_test.py

export-telemetry:
	$(PYTHON) scripts/export_telemetry.py

load-test:
	k6 run load/k6/order_flow.js

load-test-throughput:
	k6 run load/k6/telemetry_throughput.js
