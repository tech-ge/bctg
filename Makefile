.PHONY: up down logs build db-shell mongo-shell test e2e ai-run telemetry-run help

help:
	@echo "TechGeo FULL FUNCTIONAL Makefile"
	@echo "  make up / down / logs / build"
	@echo "  make db-shell / mongo-shell"
	@echo "  make e2e          - Run full end-to-end test suite"
	@echo "  make ai-run       - Local AI Orchestrator"
	@echo "  make telemetry-run"

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f

build:
	docker compose build

db-shell:
	docker exec -it techgeo_postgres psql -U techgeo_admin -d techgeo_db

mongo-shell:
	docker exec -it techgeo_mongodb mongosh -u techgeo_admin -p techgeo_secure_password_2026 --authenticationDatabase admin techgeo_logs

e2e:
	python3 scripts/e2e_test.py

ai-run:
	cd ai-orchestrator && python -m venv venv && . venv/bin/activate && pip install -r requirements.txt && uvicorn app.main:app --reload --port 8000

telemetry-run:
	cd telemetry-service && go run ./cmd/server
