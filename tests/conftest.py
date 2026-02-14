"""
Configurações e fixtures compartilhadas para testes.
"""

import logging
import os
import pytest
from datetime import time, date, timedelta
from typing import Optional
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import get_db
from app.core.logging_config import get_logger
from app.core.rate_limit import limiter
from app.models.professional_break import ProfessionalBreak, BreakType
from app.models.appointment import Appointment, AppointmentStatus

# Configure test logging
logging.basicConfig(
    level=logging.DEBUG,
    format="%(message)s"  # Simple format for tests
)


# ================================================
# CONFIGURAÇÃO DO BANCO DE TESTE
# ================================================

# URL do banco de teste - lê de env var (CI usa porta 5432) com fallback local (porta 5433)
TEST_DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://salon_user:salon_password_dev@localhost:5433/salon_db_test"
)


# ================================================
# FIXTURE: Reset Rate Limiter entre testes
# ================================================

@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """
    Limpa contadores do rate limiter entre testes.

    autouse=True garante que roda automaticamente para CADA teste.
    """
    yield
    limiter.reset()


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
# FIXTURES: Helpers para ProfessionalBreak (Fase 5.4)
# ================================================

@pytest.fixture(scope="function")
def create_recurring_break(test_db: Session):
    """
    Fixture factory para criar intervalos recorrentes (semanais).

    Retorna uma função que pode ser chamada múltiplas vezes
    para criar vários breaks no mesmo teste.

    Args (da função retornada):
        professional: Objeto Professional ou professional_id (int)
        day_of_week: Dia da semana (0=Monday, 6=Sunday)
        start_time: Horário de início (time object ou string "HH:MM:SS")
        end_time: Horário de término (time object ou string "HH:MM:SS")
        **kwargs: Argumentos opcionais (reason, is_active)

    Returns:
        ProfessionalBreak criado e persistido

    Example:
        >>> def test_something(create_recurring_break, professional):
        ...     # Criar break de almoço toda segunda
        ...     lunch = create_recurring_break(
        ...         professional,
        ...         day_of_week=0,
        ...         start_time=time(12, 0),
        ...         end_time=time(13, 0),
        ...         reason="Almoço"
        ...     )
        ...     assert lunch.id is not None
    """
    def _create(
        professional,
        day_of_week: int,
        start_time,
        end_time,
        **kwargs
    ) -> ProfessionalBreak:
        # Extrair professional_id se passar objeto
        prof_id = professional.id if hasattr(professional, 'id') else professional

        # Converter strings para time se necessário
        if isinstance(start_time, str):
            start_time = time.fromisoformat(start_time)
        if isinstance(end_time, str):
            end_time = time.fromisoformat(end_time)

        # Criar objeto ProfessionalBreak
        break_obj = ProfessionalBreak(
            professional_id=prof_id,
            break_type=BreakType.RECURRING,
            start_time=start_time,
            end_time=end_time,
            day_of_week=day_of_week,
            break_date=None,
            reason=kwargs.get('reason'),
            is_active=kwargs.get('is_active', True)
        )

        test_db.add(break_obj)
        test_db.commit()
        test_db.refresh(break_obj)

        return break_obj

    return _create


@pytest.fixture(scope="function")
def create_ponctual_break(test_db: Session):
    """
    Fixture factory para criar intervalos pontuais (data específica).

    Retorna uma função que pode ser chamada múltiplas vezes
    para criar vários breaks no mesmo teste.

    Args (da função retornada):
        professional: Objeto Professional ou professional_id (int)
        break_date: Data do intervalo (date object ou string "YYYY-MM-DD")
        start_time: Horário de início (time object ou string "HH:MM:SS")
        end_time: Horário de término (time object ou string "HH:MM:SS")
        **kwargs: Argumentos opcionais (reason, is_active)

    Returns:
        ProfessionalBreak criado e persistido

    Example:
        >>> def test_something(create_ponctual_break, professional):
        ...     # Criar break pontual para amanhã
        ...     tomorrow = date.today() + timedelta(days=1)
        ...     break_obj = create_ponctual_break(
        ...         professional,
        ...         break_date=tomorrow,
        ...         start_time=time(14, 0),
        ...         end_time=time(15, 0),
        ...         reason="Compromisso médico"
        ...     )
        ...     assert break_obj.break_type == BreakType.PONCTUAL
    """
    def _create(
        professional,
        break_date,
        start_time,
        end_time,
        **kwargs
    ) -> ProfessionalBreak:
        # Extrair professional_id se passar objeto
        prof_id = professional.id if hasattr(professional, 'id') else professional

        # Converter strings para date/time se necessário
        if isinstance(break_date, str):
            break_date = date.fromisoformat(break_date)
        if isinstance(start_time, str):
            start_time = time.fromisoformat(start_time)
        if isinstance(end_time, str):
            end_time = time.fromisoformat(end_time)

        # Criar objeto ProfessionalBreak
        break_obj = ProfessionalBreak(
            professional_id=prof_id,
            break_type=BreakType.PONCTUAL,
            start_time=start_time,
            end_time=end_time,
            day_of_week=None,
            break_date=break_date,
            reason=kwargs.get('reason'),
            is_active=kwargs.get('is_active', True)
        )

        test_db.add(break_obj)
        test_db.commit()
        test_db.refresh(break_obj)

        return break_obj

    return _create


@pytest.fixture(scope="function")
def create_appointment_helper(test_db: Session):
    """
    Fixture factory para criar agendamentos em testes.

    Facilita a criação de appointments para testar conflitos
    com intervalos customizados.

    Args (da função retornada):
        professional: Objeto Professional ou professional_id (int)
        appointment_date: Data do agendamento (date object)
        appointment_time: Horário do agendamento (time object)
        duration_minutes: Duração em minutos (padrão: 60)
        **kwargs: Argumentos opcionais (customer_id, service_id, price, status)

    Returns:
        Appointment criado e persistido

    Example:
        >>> def test_something(create_appointment_helper, professional):
        ...     # Criar agendamento para próxima segunda às 10h
        ...     appt = create_appointment_helper(
        ...         professional,
        ...         appointment_date=date(2025, 11, 25),
        ...         appointment_time=time(10, 0),
        ...         duration_minutes=30
        ...     )
        ...     assert appt.id is not None

    Note:
        Se customer_id e service_id não forem fornecidos, valores padrão
        serão usados (1). Certifique-se de criar customer e service antes
        ou passe os IDs corretos.
    """
    def _create(
        professional,
        appointment_date: date,
        appointment_time: time,
        duration_minutes: int = 60,
        **kwargs
    ) -> Appointment:
        # Extrair professional_id e salon_id se passar objeto
        if hasattr(professional, 'id'):
            prof_id = professional.id
            salon_id = professional.salon_id
        else:
            prof_id = professional
            salon_id = kwargs.get('salon_id', 1)  # Fallback

        # Calcular end_time
        from datetime import datetime, timedelta as td
        start_datetime = datetime.combine(appointment_date, appointment_time)
        end_datetime = start_datetime + td(minutes=duration_minutes)
        end_time = end_datetime.time()

        # Criar appointment
        appointment = Appointment(
            professional_id=prof_id,
            salon_id=salon_id,
            customer_id=kwargs.get('customer_id', 1),  # Valor padrão
            service_id=kwargs.get('service_id', 1),    # Valor padrão
            appointment_date=appointment_date,
            appointment_time=appointment_time,
            end_time=end_time,
            duration_minutes=duration_minutes,
            price=kwargs.get('price', 50.0),
            status=kwargs.get('status', AppointmentStatus.CONFIRMED)
        )

        test_db.add(appointment)
        test_db.commit()
        test_db.refresh(appointment)

        return appointment

    return _create


# ================================================
# FIXTURE: Auth com Work Schedule (Fase 5.7)
# ================================================

@pytest.fixture(scope="function")
def auth_with_work_schedule(client, test_db):
    """
    Cria salão + professional com work_schedule configurado.

    Esta fixture estende a funcionalidade básica de autenticação
    adicionando work schedules padrão para o profissional.

    Work Schedule Padrão:
    - Segunda a Sexta (0-4)
    - Horário: 08:00 - 18:00

    Returns:
        dict: {
            "token": str,
            "headers": dict,
            "professional_id": int,
            "salon_id": int,
            "salon_slug": str,
            "work_schedule_ids": list[int]  # IDs dos work schedules criados
        }

    Exemplo de uso:
        def test_algo(client, auth_with_work_schedule):
            headers = auth_with_work_schedule["headers"]
            prof_id = auth_with_work_schedule["professional_id"]

            # Professional já tem work schedule segunda a sexta
            response = client.post(..., headers=headers)
    """
    from app.models.salon import Salon
    from app.models.work_schedule import WorkSchedule

    # 1. Registrar salão com OWNER
    register_data = {
        "email": "owner@scheduletest.com",
        "name": "Owner Schedule Test",
        "password": "senha12345678",
        "salon_name": "Salão Schedule Test",
        "salon_address": "Rua Teste Schedule, 123",
        "salon_phone": "(41) 99999-9999"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == 201

    # 2. Fazer login
    login_response = client.post("/api/v1/auth/login", json={
        "email": "owner@scheduletest.com",
        "password": "senha12345678"
    })
    assert login_response.status_code == 200

    token = login_response.cookies["access_token"]
    professional_id = register_response.json()["user"]["id"]
    salon_id = register_response.json()["user"]["salon_id"]

    # 3. Habilitar custom breaks no salão
    salon = test_db.query(Salon).filter(Salon.id == salon_id).first()
    salon.allow_custom_breaks = True
    salon_slug = salon.slug
    test_db.commit()

    # 4. Criar work schedules (Segunda a Sexta, 08:00-18:00)
    work_schedule_ids = []
    for day in range(5):  # 0=Segunda, 1=Terça, ..., 4=Sexta
        ws = WorkSchedule(
            professional_id=professional_id,
            day_of_week=day,
            start_time=time(8, 0),   # 08:00
            end_time=time(18, 0),    # 18:00
            is_available=True
        )
        test_db.add(ws)
        test_db.flush()
        work_schedule_ids.append(ws.id)

    test_db.commit()

    return {
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"},
        "professional_id": professional_id,
        "salon_id": salon_id,
        "salon_slug": salon_slug,
        "work_schedule_ids": work_schedule_ids
    }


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