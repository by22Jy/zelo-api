"""
Configurações e fixtures compartilhadas para testes.
"""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import get_db


# ================================================
# CONFIGURAÇÃO DO BANCO DE TESTE
# ================================================

# URL do banco de teste - DEVE apontar para porta 5433
TEST_DATABASE_URL = "postgresql://salon_user:salon_password_dev@localhost:5433/salon_db_test"


# ================================================
# FIXTURE: Engine de Teste (criada UMA vez)
# ================================================

@pytest.fixture(scope="session")
def test_engine():
    """
    Cria engine de teste.
    
    'scope="session"' = Cria UMA VEZ para TODOS os testes.
    
    IMPORTANTE: 
    - O banco já deve existir (Docker)
    - As tabelas já devem estar criadas (via Alembic)
    """
    engine = create_engine(
        TEST_DATABASE_URL,
        echo=False,  # Mude para True se quiser ver SQL no terminal
    )
    
    yield engine
    
    # Cleanup ao final de TODOS os testes
    engine.dispose()


# ================================================
# FIXTURE: Sessão de Teste (limpa para cada teste)
# ================================================

@pytest.fixture(scope="function")
def test_db(test_engine):
    """
    Cria sessão de banco limpa para CADA teste.
    
    Estratégia de Limpeza:
    1. Inicia TRANSAÇÃO
    2. Roda o teste (insere, atualiza, deleta...)
    3. Faz ROLLBACK (desfaz TUDO)
    
    Resultado: Próximo teste começa com banco limpo! 🧹
    
    Metáfora: É como escrever com lápis e apagar tudo depois.
    """
    # Criar conexão
    connection = test_engine.connect()
    
    # Iniciar transação
    transaction = connection.begin()
    
    # Criar sessão atrelada a esta transação
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=connection
    )
    db = TestingSessionLocal()
    
    # "Emprestar" sessão para o teste
    yield db
    
    # Após teste terminar:
    db.close()
    transaction.rollback()  # ← MÁGICA: Desfaz tudo! 🔄
    connection.close()


# ================================================
# FIXTURE: Cliente HTTP de Teste
# ================================================

@pytest.fixture(scope="function")
def client(test_db):
    """
    Cliente HTTP para fazer requisições à API.
    
    Substitui o get_db() real pelo banco de teste.
    É como fazer requisições Postman automatizadas!
    """
    def override_get_db():
        try:
            yield test_db
        finally:
            pass
    
    # Substituir dependência
    app.dependency_overrides[get_db] = override_get_db
    
    # Criar cliente de teste
    with TestClient(app) as test_client:
        yield test_client
    
    # Limpar override
    app.dependency_overrides.clear()


# ================================================
# FIXTURE: Limpar Tabelas (opcional, para debug)
# ================================================

@pytest.fixture(scope="function")
def clean_database(test_db):
    """
    ALTERNATIVA: Limpa tabelas manualmente.
    
    Use esta fixture se o ROLLBACK não estiver funcionando.
    Exemplo: pytest tests/test_algo.py --fixtures
    """
    yield
    
    # Limpar todas as tabelas
    test_db.execute(text("TRUNCATE TABLE appointments CASCADE"))
    test_db.execute(text("TRUNCATE TABLE work_schedules CASCADE"))
    test_db.execute(text("TRUNCATE TABLE professional_services CASCADE"))
    test_db.execute(text("TRUNCATE TABLE customers CASCADE"))
    test_db.execute(text("TRUNCATE TABLE services CASCADE"))
    test_db.execute(text("TRUNCATE TABLE professionals CASCADE"))
    test_db.execute(text("TRUNCATE TABLE salons CASCADE"))
    test_db.commit()