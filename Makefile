# ============================================
# Makefile - Zelo API (Versão Simplificada)
# ============================================

.PHONY: help
help: ## Mostra comandos disponíveis
	@echo "======================================"
	@echo "📋 Comandos - Zelo API"
	@echo "======================================"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-25s\033[0m %s\n", $$1, $$2}'

# ============================================
# 🐳 DOCKER
# ============================================

.PHONY: docker-up
docker-up: ## Sobe containers
	@echo "🐳 Subindo containers..."
	docker compose up -d
	@echo "✅ Pronto!"

.PHONY: docker-down
docker-down: ## Para containers
	@echo "🛑 Parando containers..."
	docker compose down

.PHONY: docker-logs
docker-logs: ## Mostra logs
	docker compose logs -f

# ============================================
# 🗄️ BANCO DE DADOS - DESENVOLVIMENTO
# ============================================

.PHONY: db-upgrade
db-upgrade: ## Aplica migrations (dev)
	@echo "⬆️  Aplicando migrations (DEV)..."
	@set -a && . ./.env && alembic upgrade head
	@echo "✅ Feito!"

.PHONY: db-downgrade
db-downgrade: ## Desfaz última migration (dev)
	@echo "⬇️  Desfazendo migration..."
	@set -a && . ./.env && alembic downgrade -1

.PHONY: db-current
db-current: ## Mostra migration atual (dev)
	@set -a && . ./.env && alembic current

.PHONY: db-migrate
db-migrate: ## Cria nova migration (uso: make db-migrate msg="descrição")
	@if [ -z "$(msg)" ]; then \
		echo "❌ Use: make db-migrate msg=\"descricao\""; \
		exit 1; \
	fi
	@set -a && . ./.env && alembic revision --autogenerate -m "$(msg)"

.PHONY: db-shell
db-shell: ## Abre shell PostgreSQL (dev)
	docker exec -it salon_postgres psql -U salon_user -d salon_db

# ============================================
# 🧪 BANCO DE DADOS - TESTES
# ============================================

.PHONY: test-db-upgrade
test-db-upgrade: ## Aplica migrations (teste)
	@echo "⬆️  Aplicando migrations (TESTE)..."
	@set -a && . ./.env.test && alembic upgrade head
	@echo "✅ Feito!"

.PHONY: test-db-current
test-db-current: ## Mostra migration atual (teste)
	@set -a && . ./.env.test && alembic current

.PHONY: test-db-drop
test-db-drop: ## Dropa e recria banco de testes do zero
	@echo "🗑️  Dropando banco de testes..."
	@docker exec salon_postgres_test psql -U salon_user -d postgres -c "DROP DATABASE IF EXISTS salon_db_test;" 2>/dev/null || true
	@docker exec salon_postgres_test psql -U salon_user -d postgres -c "CREATE DATABASE salon_db_test OWNER salon_user;"
	@echo "✅ Banco recriado!"
	@make test-db-upgrade

.PHONY: test-db-reset
test-db-reset: ## Reseta banco de testes (tenta downgrade, se falhar, dropa)
	@echo "🔄 Resetando banco de testes..."
	@set -a && . ./.env.test && alembic downgrade base 2>/dev/null || make test-db-drop
	@set -a && . ./.env.test && alembic upgrade head
	@echo "✅ Feito!"	

.PHONY: test-db-shell
test-db-shell: ## Abre shell PostgreSQL (teste)
	docker exec -it salon_postgres_test psql -U salon_user -d salon_db_test

# ============================================
# 🧪 TESTES
# ============================================

.PHONY: test
test: ## Roda todos os testes
	@echo "🧪 Rodando testes..."
	pytest -v

.PHONY: test-cov
test-cov: ## Testes com cobertura
	pytest --cov=app --cov-report=html --cov-report=term

.PHONY: test-one
test-one: ## Roda um teste (uso: make test-one file=tests/test_x.py)
	@if [ -z "$(file)" ]; then \
		echo "❌ Use: make test-one file=tests/test_x.py"; \
		exit 1; \
	fi
	pytest $(file) -v

.PHONY: test-unit
test-unit: ## Roda apenas testes unitários (rápidos)
	@echo "🧪 Rodando testes unitários..."
	pytest tests/unit/ -v

.PHONY: test-integration
test-integration: ## Roda testes de integração (com DB)
	@echo "🧪 Rodando testes de integração..."
	pytest tests/integration/ -v

.PHONY: test-debug
test-debug: ## Roda todos os testes com logs DEBUG (output completo)
	@echo "🧪 Rodando testes com DEBUG..."
	pytest -v --log-cli-level=DEBUG

.PHONY: test-info
test-info: ## Roda todos os testes com logs INFO (progresso e métricas)
	@echo "🧪 Rodando testes com INFO..."
	pytest -v --log-cli-level=INFO

.PHONY: test-unit-debug
test-unit-debug: ## Roda testes unitários com logs DEBUG
	@echo "🧪 Rodando testes unitários com DEBUG..."
	pytest tests/unit/ -v --log-cli-level=DEBUG

.PHONY: test-integration-debug
test-integration-debug: ## Roda testes de integração com logs DEBUG
	@echo "🧪 Rodando testes de integração com DEBUG..."
	pytest tests/integration/ -v --log-cli-level=DEBUG

.PHONY: test-performance
test-performance: ## Roda benchmarks de performance (com métricas INFO)
	@echo "⚡ Rodando benchmarks de performance..."
	pytest tests/performance/ -v --log-cli-level=INFO -s

.PHONY: test-performance-debug
test-performance-debug: ## Roda benchmarks com logs DEBUG completos
	@echo "⚡ Rodando benchmarks com DEBUG..."
	pytest tests/performance/ -v --log-cli-level=DEBUG -s

.PHONY: db-seed
db-seed: ## Popula banco com dados de exemplo
	@echo "🌱 Populando banco..."
	python scripts/seed_database.py

# ============================================
# 🚀 DESENVOLVIMENTO
# ============================================

.PHONY: run
run: ## Inicia servidor
	uvicorn app.main:app --reload

.PHONY: setup
setup: ## Setup completo do ambiente
	@echo "🚀 Configurando ambiente..."
	@make docker-up
	@sleep 3
	@make db-upgrade
	@make test-db-upgrade
	@echo "✅ Ambiente pronto!"

# ============================================
# 🧹 LIMPEZA
# ============================================

.PHONY: clean
clean: ## Remove cache Python
	@echo "🧹 Limpando..."
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	@echo "✅ Limpo!"

.DEFAULT_GOAL := help