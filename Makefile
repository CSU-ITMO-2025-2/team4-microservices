COMPOSE_CMD ?= docker compose

.PHONY: up down logs test fmt

up:
	$(COMPOSE_CMD) up -d --build

down:
	$(COMPOSE_CMD) down -v

logs:
	$(COMPOSE_CMD) logs -f

test:
	pytest

fmt:
	@echo "No formatter configured"
