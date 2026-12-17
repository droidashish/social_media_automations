.PHONY: up down logs test migrate

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f app

test:
	pytest

migrate:
	alembic upgrade head
