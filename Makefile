.PHONY: help build up down restart logs deploy test smoke

help:
	@echo "Themis VietLegal GraphRAG — Available Commands:"
	@echo "  make deploy   - Rebuild Docker images with --no-cache and start services"
	@echo "  make build    - Build Docker images"
	@echo "  make up       - Start Docker containers in detached mode"
	@echo "  make down     - Stop and remove Docker containers"
	@echo "  make restart  - Restart Docker containers"
	@echo "  make logs     - Stream real-time logs from all containers"
	@echo "  make test     - Run pytest suite"
	@echo "  make smoke    - Run integration smoke test"

deploy:
	docker compose down
	docker compose build --no-cache
	docker compose up -d
	docker compose ps

build:
	docker compose build

up:
	docker compose up -d

down:
	docker compose down

restart:
	docker compose restart

logs:
	docker compose logs -f

test:
	pytest -v

smoke:
	python -m scripts.smoke_test
