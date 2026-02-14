"""
Testes de integração para endpoints de Horários de Trabalho.

Cenário 1.5: Definição de horários de trabalho (ROTEIRO_TESTES_V1.md)

NOTA: Intervalos (breaks) agora são gerenciados via ProfessionalBreak.
      Estes testes focam apenas em horários de expediente (start_time/end_time).

Testa o fluxo completo:
- Criar salão (via registro)
- Login como OWNER
- Criar horários de trabalho
- Validações de negócio
"""

from fastapi import status
from datetime import time
from app.models.salon import Salon


# ============================================
# CENÁRIO 1.5: DEFINIÇÃO DE HORÁRIOS DE TRABALHO
# ============================================

def test_create_work_schedule(client, test_db):
    """
    Testa cadastro de novo horário de trabalho.

    Fluxo:
    1. Registrar salão + professional OWNER
    2. Fazer login
    3. POST /api/v1/work-schedules
    4. Verificar resposta 201 Created
    5. Verificar dados retornados
    6. Verificar se salvou no banco
    """

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Beleza Total",
        "salon_address": "Rua das Flores, 123",
        "salon_phone": "(41) 99999-9999"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED

    login_data = {
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    }

    login_response = client.post("/api/v1/auth/login", json=login_data)
    assert login_response.status_code == status.HTTP_200_OK

    token = login_response.cookies["access_token"]
    professional_id = register_response.json()["user"]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ARRANGE - Preparar dados do horário
    # ============================================
    schedule_data = {
        "day_of_week": 0,  # Segunda-feira
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "is_available": True
    }

    # ============================================
    # ACT - Fazer requisição
    # ============================================
    response = client.post(
        "/api/v1/work-schedules",
        json=schedule_data,
        headers=headers
    )

    # ============================================
    # ASSERT - Verificar resultados
    # ============================================

    # 1. Status code deve ser 201 (Created)
    assert response.status_code == status.HTTP_201_CREATED

    # 2. Resposta deve ter estrutura correta
    response_data = response.json()
    assert "id" in response_data
    assert "professional_id" in response_data
    assert "day_of_week" in response_data
    assert "start_time" in response_data
    assert "end_time" in response_data
    assert "is_available" in response_data
    assert "created_at" in response_data
    assert "updated_at" in response_data

    # 3. Dados devem corresponder ao enviado
    assert response_data["day_of_week"] == schedule_data["day_of_week"]
    assert response_data["start_time"] == schedule_data["start_time"]
    assert response_data["end_time"] == schedule_data["end_time"]
    assert response_data["is_available"] == schedule_data["is_available"]
    assert response_data["professional_id"] == professional_id

    # 4. ID deve ser número positivo
    assert response_data["id"] > 0

    # ============================================
    # VERIFICAR NO BANCO DE DADOS
    # ============================================

    from app.models import WorkSchedule

    # Verificar se horário foi criado
    schedule = test_db.query(WorkSchedule).filter(
        WorkSchedule.id == response_data["id"]
    ).first()

    assert schedule is not None
    assert schedule.professional_id == professional_id
    assert schedule.day_of_week == schedule_data["day_of_week"]
    assert schedule.start_time == time(8, 0, 0)
    assert schedule.end_time == time(18, 0, 0)
    assert schedule.is_available is True


def test_create_bulk_work_schedules(client, test_db):
    """
    Testa criação de múltiplos horários de uma vez (semana completa).

    Fluxo:
    1. Registrar e fazer login
    2. POST /api/v1/work-schedules/bulk com lista de horários
    3. Verificar que todos foram criados
    4. Verificar no banco
    """

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Teste",
        "salon_address": "Rua Teste, 123",
        "salon_phone": "(41) 99999-9999"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    professional_id = register_response.json()["user"]["id"]

    login_response = client.post("/api/v1/auth/login", json={
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    })

    token = login_response.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ARRANGE - Múltiplos horários (segunda a sexta)
    # ============================================
    bulk_data = {
        "schedules": [
            {
                "day_of_week": 0,  # Segunda
                "start_time": "08:00:00",
                "end_time": "18:00:00",
                "is_available": True
            },
            {
                "day_of_week": 1,  # Terça
                "start_time": "08:00:00",
                "end_time": "18:00:00",
                "is_available": True
            },
            {
                "day_of_week": 2,  # Quarta
                "start_time": "08:00:00",
                "end_time": "18:00:00",
                "is_available": True
            },
            {
                "day_of_week": 3,  # Quinta
                "start_time": "08:00:00",
                "end_time": "18:00:00",
                "is_available": True
            },
            {
                "day_of_week": 4,  # Sexta
                "start_time": "08:00:00",
                "end_time": "18:00:00",
                "is_available": True
            }
        ]
    }

    # ============================================
    # ACT - Criar múltiplos horários
    # ============================================
    response = client.post("/api/v1/work-schedules/bulk", json=bulk_data, headers=headers)

    # ============================================
    # ASSERT - Verificar que todos foram criados
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED

    response_data = response.json()
    assert isinstance(response_data, list)
    assert len(response_data) == 5  # Segunda a sexta

    # Verificar cada horário
    for i, schedule in enumerate(response_data):
        assert schedule["day_of_week"] == i  # 0, 1, 2, 3, 4
        assert schedule["professional_id"] == professional_id
        assert schedule["start_time"] == "08:00:00"
        assert schedule["end_time"] == "18:00:00"

    # ============================================
    # VERIFICAR NO BANCO: 5 horários criados
    # ============================================
    from app.models import WorkSchedule

    schedules = test_db.query(WorkSchedule).filter(
        WorkSchedule.professional_id == professional_id
    ).order_by(WorkSchedule.day_of_week).all()

    assert len(schedules) == 5
    for i, schedule in enumerate(schedules):
        assert schedule.day_of_week == i


def test_create_schedule_invalid_end_time(client, test_db):
    """
    Testa validação de horário de fim antes do início.

    Deve retornar erro 422.
    """

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Teste",
        "salon_address": "Rua Teste, 123",
        "salon_phone": "(41) 99999-9999"
    }

    client.post("/api/v1/auth/register", json=register_data)

    login_response = client.post("/api/v1/auth/login", json={
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    })

    token = login_response.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ACT & ASSERT: end_time <= start_time
    # ============================================
    schedule_data_same_time = {
        "day_of_week": 0,
        "start_time": "08:00:00",
        "end_time": "08:00:00",  # ← IGUAL ao início
        "is_available": True
    }

    response1 = client.post("/api/v1/work-schedules", json=schedule_data_same_time, headers=headers)
    assert response1.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    # Testar fim ANTES do início
    schedule_data_before = {
        "day_of_week": 1,
        "start_time": "18:00:00",
        "end_time": "08:00:00",  # ← ANTES do início
        "is_available": True
    }

    response2 = client.post("/api/v1/work-schedules", json=schedule_data_before, headers=headers)
    assert response2.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_create_duplicate_schedule_same_day(client, test_db):
    """
    Testa que não permite criar dois horários para o mesmo dia.

    Fluxo:
    1. Criar horário para segunda-feira
    2. Tentar criar outro horário para segunda-feira
    3. Deve retornar erro 409
    """

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Teste",
        "salon_address": "Rua Teste, 123",
        "salon_phone": "(41) 99999-9999"
    }

    client.post("/api/v1/auth/register", json=register_data)

    login_response = client.post("/api/v1/auth/login", json={
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    })

    token = login_response.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ARRANGE - Criar primeiro horário
    # ============================================
    first_schedule = {
        "day_of_week": 0,  # Segunda-feira
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "is_available": True
    }

    response1 = client.post("/api/v1/work-schedules", json=first_schedule, headers=headers)
    assert response1.status_code == status.HTTP_201_CREATED

    # ============================================
    # ACT - Tentar criar segundo horário para o MESMO dia
    # ============================================
    duplicate_schedule = {
        "day_of_week": 0,  # ← MESMA segunda-feira!
        "start_time": "09:00:00",
        "end_time": "19:00:00",
        "is_available": True
    }

    response2 = client.post("/api/v1/work-schedules", json=duplicate_schedule, headers=headers)

    # ============================================
    # ASSERT - Deve retornar erro
    # ============================================
    assert response2.status_code == status.HTTP_409_CONFLICT

    response_data = response2.json()
    assert "detail" in response_data
    # Verificar se mensagem menciona duplicidade ou dia
    detail_lower = response_data["detail"].lower()
    assert "já existe" in detail_lower or "segunda" in detail_lower


def test_create_schedule_invalid_day_of_week(client, test_db):
    """
    Testa validação de day_of_week inválido.

    day_of_week deve estar entre 0 e 6.
    Deve retornar erro 422.
    """

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Teste",
        "salon_address": "Rua Teste, 123",
        "salon_phone": "(41) 99999-9999"
    }

    client.post("/api/v1/auth/register", json=register_data)

    login_response = client.post("/api/v1/auth/login", json={
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    })

    token = login_response.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ACT & ASSERT: day_of_week negativo
    # ============================================
    schedule_data_negative = {
        "day_of_week": -1,  # ← INVÁLIDO
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "is_available": True
    }

    response1 = client.post("/api/v1/work-schedules", json=schedule_data_negative, headers=headers)
    assert response1.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    # ============================================
    # ACT & ASSERT: day_of_week > 6
    # ============================================
    schedule_data_too_high = {
        "day_of_week": 7,  # ← INVÁLIDO (máximo é 6)
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "is_available": True
    }

    response2 = client.post("/api/v1/work-schedules", json=schedule_data_too_high, headers=headers)
    assert response2.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_create_work_schedule_without_authentication(client, test_db):
    """
    Testa que não é possível criar horário sem autenticação.

    Endpoint protegido deve retornar 401 Unauthorized.
    """

    # ============================================
    # ARRANGE - Dados do horário
    # ============================================
    schedule_data = {
        "day_of_week": 0,
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "is_available": True
    }

    # ============================================
    # ACT - Tentar criar sem token
    # ============================================
    response = client.post("/api/v1/work-schedules", json=schedule_data)

    # ============================================
    # ASSERT - Deve retornar não autorizado
    # ============================================
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_professional_can_only_see_own_schedules(client, test_db):
    """
    Testa que cada profissional vê apenas seus próprios horários.

    Fluxo:
    1. Criar dois profissionais (em salões diferentes)
    2. Cada um cria seus horários
    3. Verificar que cada um vê apenas seus próprios horários
    """

    # ============================================
    # SETUP: Criar Profissional A
    # ============================================
    prof_a_register = {
        "email": "profa@salaoa.com",
        "name": "Profissional A",
        "password": "senha12345678",
        "salon_name": "Salão A",
        "salon_address": "Rua A, 123",
        "salon_phone": "(41) 99999-1111"
    }

    register_a = client.post("/api/v1/auth/register", json=prof_a_register)
    assert register_a.status_code == status.HTTP_201_CREATED

    login_a = client.post("/api/v1/auth/login", json={
        "email": "profa@salaoa.com",
        "password": "senha12345678"
    })

    token_a = login_a.cookies["access_token"]
    prof_a_id = register_a.json()["user"]["id"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # ============================================
    # SETUP: Criar Profissional B
    # ============================================
    prof_b_register = {
        "email": "profb@salaob.com",
        "name": "Profissional B",
        "password": "senha12345678",
        "salon_name": "Salão B",
        "salon_address": "Rua B, 456",
        "salon_phone": "(41) 99999-2222"
    }

    register_b = client.post("/api/v1/auth/register", json=prof_b_register)
    assert register_b.status_code == status.HTTP_201_CREATED

    login_b = client.post("/api/v1/auth/login", json={
        "email": "profb@salaob.com",
        "password": "senha12345678"
    })

    token_b = login_b.cookies["access_token"]
    prof_b_id = register_b.json()["user"]["id"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # ============================================
    # ACT: Profissional A cria horário para segunda
    # ============================================
    schedule_a = {
        "day_of_week": 0,  # Segunda
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "is_available": True
    }

    response_a = client.post("/api/v1/work-schedules", json=schedule_a, headers=headers_a)
    assert response_a.status_code == status.HTTP_201_CREATED

    # ============================================
    # ACT: Profissional B cria horário para terça
    # ============================================
    schedule_b = {
        "day_of_week": 1,  # Terça
        "start_time": "09:00:00",
        "end_time": "19:00:00",
        "is_available": True
    }

    response_b = client.post("/api/v1/work-schedules", json=schedule_b, headers=headers_b)
    assert response_b.status_code == status.HTTP_201_CREATED

    # ============================================
    # ASSERT: Profissional A vê apenas seus horários
    # ============================================
    my_schedules_a = client.get("/api/v1/work-schedules/me", headers=headers_a)
    assert my_schedules_a.status_code == status.HTTP_200_OK

    schedules_a_data = my_schedules_a.json()
    assert len(schedules_a_data) == 1
    assert schedules_a_data[0]["professional_id"] == prof_a_id
    assert schedules_a_data[0]["day_of_week"] == 0  # Segunda

    # ============================================
    # ASSERT: Profissional B vê apenas seus horários
    # ============================================
    my_schedules_b = client.get("/api/v1/work-schedules/me", headers=headers_b)
    assert my_schedules_b.status_code == status.HTTP_200_OK

    schedules_b_data = my_schedules_b.json()
    assert len(schedules_b_data) == 1
    assert schedules_b_data[0]["professional_id"] == prof_b_id
    assert schedules_b_data[0]["day_of_week"] == 1  # Terça

    # ============================================
    # VERIFICAR NO BANCO: 2 horários distintos
    # ============================================
    from app.models import WorkSchedule

    all_schedules = test_db.query(WorkSchedule).all()
    assert len(all_schedules) == 2

    prof_ids = [s.professional_id for s in all_schedules]
    assert prof_a_id in prof_ids
    assert prof_b_id in prof_ids


# ============================================
# TESTES DE CACHE INVALIDATION (FASE 4)
# ============================================

def test_create_work_schedule_invalidates_cache(client, test_db):
    """
    Testa que criar schedule invalida cache de availability.

    Fase 4 - CACHE.1: Correção crítica de cache invalidation.

    Fluxo:
    1. Registrar salão + professional
    2. Criar schedule
    3. Verificar que cache foi invalidado
    """
    from app.core.cache import cache
    from app.models import Professional

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
    register_data = {
        "email": "cache@test.com",
        "name": "Cache Test",
        "password": "senha12345678",
        "salon_name": "Cache Test Salon",
        "salon_address": "Rua Cache, 123",
        "salon_phone": "(41) 99999-9999"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED
    professional_id = register_response.json()["user"]["id"]

    # Buscar salon_id do professional
    professional = test_db.query(Professional).filter(
        Professional.id == professional_id
    ).first()
    salon_id = professional.salon_id

    login_data = {
        "email": "cache@test.com",
        "password": "senha12345678"
    }

    login_response = client.post("/api/v1/auth/login", json=login_data)
    assert login_response.status_code == status.HTTP_200_OK
    token = login_response.cookies["access_token"]

    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # SETUP: Simular cache populado
    # ============================================
    cache_key = f"availability:{salon_id}:test"
    cache.set(cache_key, {"slots": ["10:00", "11:00"]}, ttl_seconds=300)

    # Verificar que cache está populado
    assert cache.get(cache_key) is not None

    # ============================================
    # AÇÃO: Criar work schedule
    # ============================================
    schedule_data = {
        "day_of_week": 0,
        "start_time": "08:00",
        "end_time": "18:00",
        "is_available": True
    }

    response = client.post("/api/v1/work-schedules/", json=schedule_data, headers=headers)
    assert response.status_code == status.HTTP_201_CREATED

    # ============================================
    # VERIFICAÇÃO: Cache foi invalidado
    # ============================================
    # Cache com prefix availability:{salon_id} deve ter sido deletado
    assert cache.get(cache_key) is None


def test_update_work_schedule_invalidates_cache(client, test_db):
    """
    Testa que atualizar schedule invalida cache de availability.

    Fase 4 - CACHE.1: Correção crítica de cache invalidation.

    Fluxo:
    1. Registrar salão + professional
    2. Criar schedule
    3. Atualizar schedule
    4. Verificar que cache foi invalidado
    """
    from app.core.cache import cache
    from app.models import Professional

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
    register_data = {
        "email": "cache2@test.com",
        "name": "Cache Test 2",
        "password": "senha12345678",
        "salon_name": "Cache Test Salon 2",
        "salon_address": "Rua Cache, 456",
        "salon_phone": "(41) 99999-8888"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED
    professional_id = register_response.json()["user"]["id"]

    # Buscar salon_id do professional
    professional = test_db.query(Professional).filter(
        Professional.id == professional_id
    ).first()
    salon_id = professional.salon_id

    login_data = {
        "email": "cache2@test.com",
        "password": "senha12345678"
    }

    login_response = client.post("/api/v1/auth/login", json=login_data)
    assert login_response.status_code == status.HTTP_200_OK
    token = login_response.cookies["access_token"]

    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # SETUP: Criar schedule inicial
    # ============================================
    schedule_data = {
        "day_of_week": 0,
        "start_time": "08:00",
        "end_time": "18:00",
        "is_available": True
    }

    create_response = client.post("/api/v1/work-schedules/", json=schedule_data, headers=headers)
    assert create_response.status_code == status.HTTP_201_CREATED
    schedule_id = create_response.json()["id"]

    # ============================================
    # SETUP: Simular cache populado
    # ============================================
    cache_key = f"availability:{salon_id}:test"
    cache.set(cache_key, {"slots": ["10:00", "11:00"]}, ttl_seconds=300)

    # Verificar que cache está populado
    assert cache.get(cache_key) is not None

    # ============================================
    # AÇÃO: Atualizar schedule
    # ============================================
    update_data = {
        "start_time": "09:00",
        "end_time": "17:00"
    }

    response = client.put(
        f"/api/v1/work-schedules/{schedule_id}",
        json=update_data,
        headers=headers
    )
    assert response.status_code == status.HTTP_200_OK

    # ============================================
    # VERIFICAÇÃO: Cache foi invalidado
    # ============================================
    assert cache.get(cache_key) is None


def test_delete_work_schedule_invalidates_cache(client, test_db):
    """
    Testa que deletar schedule invalida cache de availability.

    Fase 4 - CACHE.1: Correção crítica de cache invalidation.

    Fluxo:
    1. Registrar salão + professional
    2. Criar schedule
    3. Deletar schedule
    4. Verificar que cache foi invalidado
    """
    from app.core.cache import cache
    from app.models import Professional

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
    register_data = {
        "email": "cache3@test.com",
        "name": "Cache Test 3",
        "password": "senha12345678",
        "salon_name": "Cache Test Salon 3",
        "salon_address": "Rua Cache, 789",
        "salon_phone": "(41) 99999-7777"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED
    professional_id = register_response.json()["user"]["id"]

    # Buscar salon_id do professional
    professional = test_db.query(Professional).filter(
        Professional.id == professional_id
    ).first()
    salon_id = professional.salon_id

    login_data = {
        "email": "cache3@test.com",
        "password": "senha12345678"
    }

    login_response = client.post("/api/v1/auth/login", json=login_data)
    assert login_response.status_code == status.HTTP_200_OK
    token = login_response.cookies["access_token"]

    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # SETUP: Criar schedule inicial
    # ============================================
    schedule_data = {
        "day_of_week": 0,
        "start_time": "08:00",
        "end_time": "18:00",
        "is_available": True
    }

    create_response = client.post("/api/v1/work-schedules/", json=schedule_data, headers=headers)
    assert create_response.status_code == status.HTTP_201_CREATED
    schedule_id = create_response.json()["id"]

    # ============================================
    # SETUP: Simular cache populado
    # ============================================
    cache_key = f"availability:{salon_id}:test"
    cache.set(cache_key, {"slots": ["10:00", "11:00"]}, ttl_seconds=300)

    # Verificar que cache está populado
    assert cache.get(cache_key) is not None

    # ============================================
    # AÇÃO: Deletar schedule
    # ============================================
    response = client.delete(
        f"/api/v1/work-schedules/{schedule_id}",
        headers=headers
    )
    assert response.status_code == status.HTTP_204_NO_CONTENT

    # ============================================
    # VERIFICAÇÃO: Cache foi invalidado
    # ============================================
    assert cache.get(cache_key) is None


# ================================================
# TESTES ADICIONAIS: ENDPOINTS
# ================================================

def _ws_setup(client):
    """Helper: registra, loga, cria schedule segunda."""
    import uuid
    uid = str(uuid.uuid4())[:8]
    email = f"ws-{uid}@test.com"
    phone_digits = str(abs(hash(uid)))[:4].zfill(4)

    reg = client.post("/api/v1/auth/register", json={
        "email": email, "name": "WS Test",
        "password": "senha12345678",
        "salon_name": f"Salão WS {uid}",
        "salon_address": "Rua WS, 1",
        "salon_phone": f"(41) 96666-{phone_digits}"
    })
    assert reg.status_code == status.HTTP_201_CREATED

    login = client.post("/api/v1/auth/login", json={
        "email": email, "password": "senha12345678"
    })
    token = login.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Criar schedule segunda-feira
    sched = client.post("/api/v1/work-schedules/", json={
        "day_of_week": 0, "start_time": "08:00", "end_time": "18:00", "is_available": True
    }, headers=headers)
    assert sched.status_code == status.HTTP_201_CREATED

    return {
        "headers": headers,
        "schedule_id": sched.json()["id"],
        "professional_id": reg.json()["user"]["id"],
    }


def test_get_schedule_by_day(client, test_db):
    """GET /work-schedules/me/day/0 retorna schedule de segunda."""
    setup = _ws_setup(client)
    resp = client.get("/api/v1/work-schedules/me/day/0", headers=setup["headers"])
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["day_of_week"] == 0


def test_get_schedule_by_day_not_found(client, test_db):
    """GET /work-schedules/me/day/6 sem schedule de domingo."""
    setup = _ws_setup(client)
    resp = client.get("/api/v1/work-schedules/me/day/6", headers=setup["headers"])
    assert resp.status_code == 404


def test_get_available_slots(client, test_db):
    """GET /work-schedules/me/available-slots/0 retorna slots."""
    setup = _ws_setup(client)
    resp = client.get(
        "/api/v1/work-schedules/me/available-slots/0?slot_duration=30",
        headers=setup["headers"]
    )
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert "available_slots" in data
    assert data["total_slots"] > 0


def test_delete_specific_work_schedule(client, test_db):
    """DELETE /work-schedules/{id} deleta schedule."""
    setup = _ws_setup(client)
    resp = client.delete(
        f"/api/v1/work-schedules/{setup['schedule_id']}",
        headers=setup["headers"]
    )
    assert resp.status_code == status.HTTP_204_NO_CONTENT


def test_get_week_summary(client, test_db):
    """GET /work-schedules/me/summary retorna resumo da semana."""
    setup = _ws_setup(client)
    resp = client.get("/api/v1/work-schedules/me/summary", headers=setup["headers"])
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert "0" in data
