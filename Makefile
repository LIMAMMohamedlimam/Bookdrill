.PHONY: dev api web test lint typecheck e2e format build

API_PORT ?= 8000

dev:  ## API with reload + Vite, both on 0.0.0.0; Vite prints the LAN URL for your phone
	@trap 'kill 0' INT TERM EXIT; \
	uv run bookdrill serve --host 0.0.0.0 --port $(API_PORT) --reload & \
	pnpm --dir web dev & \
	wait

api:
	uv run bookdrill serve --host 0.0.0.0 --port $(API_PORT) --reload

web:
	pnpm --dir web dev

test:
	uv run pytest
	pnpm --dir web test

lint:
	uv run ruff check .
	uv run ruff format --check .
	pnpm --dir web lint

typecheck:
	uv run mypy
	pnpm --dir web typecheck

e2e:
	pnpm --dir web e2e

format:
	uv run ruff check --fix .
	uv run ruff format .
	pnpm --dir web format

build:
	pnpm --dir web build
