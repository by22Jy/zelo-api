#!/bin/bash
# Script para resetar banco de testes completamente

echo "🔄 Resetando banco de testes..."

# Dropar e recriar banco
docker exec -it salon_postgres_test psql -U salon_user -d postgres -c "DROP DATABASE IF EXISTS salon_db_test;"
docker exec -it salon_postgres_test psql -U salon_user -d postgres -c "CREATE DATABASE salon_db_test OWNER salon_user;"

echo "✅ Banco recriado!"

# Aplicar migrations
echo "📦 Aplicando migrations..."
export DATABASE_URL="postgresql://salon_user:salon_password_dev@localhost:5433/salon_db_test"
alembic upgrade head

echo "✅ Banco de testes pronto!"