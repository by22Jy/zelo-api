"""
Testes de integração para endpoints de Horários de Trabalho.

Cenário 1.5: Definição de horários de trabalho (ROTEIRO_TESTES_V1.md)

Testa o fluxo completo:
- Criar salão (via registro)
- Login como OWNER
- Criar horários de trabalho
- Validações de negócio
"""

from fastapi import status
from datetime import time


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

    token = login_response.json()["access_token"]
    professional_id = register_response.json()["professional_id"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ARRANGE - Preparar dados do horário
    # ============================================
    schedule_data = {
        "day_of_week": 0,  # Segunda-feira
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "break_start": "12:00:00",
        "break_end": "13:00:00",
        "is_available": True
    }

    # ============================================
    # ACT - Fazer requisição
    # ============================================

    # 🔍 DEBUG: Ver URL completa
    print("\n🔍 Fazendo POST para: /api/v1/work-schedules")
    print(f"🔍 Dados enviados: {schedule_data}")

    response = client.post(
        "/api/v1/work-schedules",
        json=schedule_data,
        headers=headers
    )

    # 🔍 DEBUG: Ver resposta
    print(f"🔍 Status Code: {response.status_code}")
    print(f"🔍 Resposta: {response.json()}")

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
    assert "break_start" in response_data
    assert "break_end" in response_data
    assert "is_available" in response_data
    assert "created_at" in response_data
    assert "updated_at" in response_data

    # 3. Dados devem corresponder ao enviado
    assert response_data["day_of_week"] == schedule_data["day_of_week"]
    assert response_data["start_time"] == schedule_data["start_time"]
    assert response_data["end_time"] == schedule_data["end_time"]
    assert response_data["break_start"] == schedule_data["break_start"]
    assert response_data["break_end"] == schedule_data["break_end"]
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
    assert schedule.break_start == time(12, 0, 0)
    assert schedule.break_end == time(13, 0, 0)
    assert schedule.is_available is True


def test_create_work_schedule_with_break(client, test_db):
    """
    Testa criação de horário com intervalo/almoço.

    Verifica que break_start e break_end são salvos corretamente.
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

    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ARRANGE - Horário com intervalo
    # ============================================
    schedule_data = {
        "day_of_week": 1,  # Terça-feira
        "start_time": "09:00:00",
        "end_time": "19:00:00",
        "break_start": "12:30:00",
        "break_end": "14:00:00",
        "is_available": True
    }

    # ============================================
    # ACT - Criar horário
    # ============================================
    response = client.post("/api/v1/work-schedules", json=schedule_data, headers=headers)

    # ============================================
    # ASSERT - Verificar intervalo salvo
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED

    response_data = response.json()
    assert response_data["break_start"] == "12:30:00"
    assert response_data["break_end"] == "14:00:00"

    # Verificar no banco
    from app.models import WorkSchedule

    schedule = test_db.query(WorkSchedule).filter(
        WorkSchedule.id == response_data["id"]
    ).first()

    assert schedule.break_start == time(12, 30, 0)
    assert schedule.break_end == time(14, 0, 0)


def test_create_work_schedule_without_break(client, test_db):
    """
    Testa criação de horário SEM intervalo.

    Verifica que break_start e break_end podem ser None.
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

    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ARRANGE - Horário SEM intervalo
    # ============================================
    schedule_data = {
        "day_of_week": 2,  # Quarta-feira
        "start_time": "08:00:00",
        "end_time": "12:00:00",
        "break_start": None,
        "break_end": None,
        "is_available": True
    }

    # ============================================
    # ACT - Criar horário
    # ============================================
    response = client.post("/api/v1/work-schedules", json=schedule_data, headers=headers)

    # ============================================
    # ASSERT - Verificar que funciona sem intervalo
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED

    response_data = response.json()
    assert response_data["break_start"] is None
    assert response_data["break_end"] is None

    # Verificar no banco
    from app.models import WorkSchedule

    schedule = test_db.query(WorkSchedule).filter(
        WorkSchedule.id == response_data["id"]
    ).first()

    assert schedule.break_start is None
    assert schedule.break_end is None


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
    professional_id = register_response.json()["professional_id"]

    login_response = client.post("/api/v1/auth/login", json={
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    })

    token = login_response.json()["access_token"]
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
                "break_start": "12:00:00",
                "break_end": "13:00:00",
                "is_available": True
            },
            {
                "day_of_week": 1,  # Terça
                "start_time": "08:00:00",
                "end_time": "18:00:00",
                "break_start": "12:00:00",
                "break_end": "13:00:00",
                "is_available": True
            },
            {
                "day_of_week": 2,  # Quarta
                "start_time": "08:00:00",
                "end_time": "18:00:00",
                "break_start": "12:00:00",
                "break_end": "13:00:00",
                "is_available": True
            },
            {
                "day_of_week": 3,  # Quinta
                "start_time": "08:00:00",
                "end_time": "18:00:00",
                "break_start": "12:00:00",
                "break_end": "13:00:00",
                "is_available": True
            },
            {
                "day_of_week": 4,  # Sexta
                "start_time": "08:00:00",
                "end_time": "18:00:00",
                "break_start": "12:00:00",
                "break_end": "13:00:00",
                "is_available": True
            }
        ]
    }

    # ============================================
    # ACT - Criar múltiplos horários
    # ============================================

    # 🔍 DEBUG
    print("\n🔍 Fazendo POST para: /api/v1/work-schedules/bulk")
    print(f"🔍 Criando {len(bulk_data['schedules'])} horários")

    response = client.post("/api/v1/work-schedules/bulk", json=bulk_data, headers=headers)

    # 🔍 DEBUG: Ver resposta
    print(f"🔍 Status Code: {response.status_code}")
    print(f"🔍 Quantidade retornada: {len(response.json())}")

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

    token = login_response.json()["access_token"]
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


def test_create_schedule_invalid_break_times(client, test_db):
    """
    Testa validação de intervalo inválido (fim antes do início).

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

    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ACT & ASSERT: break_end <= break_start
    # ============================================
    schedule_data = {
        "day_of_week": 0,
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "break_start": "13:00:00",
        "break_end": "12:00:00",  # ← ANTES do início do intervalo
        "is_available": True
    }

    response = client.post("/api/v1/work-schedules", json=schedule_data, headers=headers)
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_create_schedule_break_outside_work_hours(client, test_db):
    """
    Testa validação de intervalo fora do horário de trabalho.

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

    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ACT & ASSERT: Intervalo ANTES do expediente
    # ============================================
    schedule_data_before = {
        "day_of_week": 0,
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "break_start": "07:00:00",  # ← ANTES do início do expediente
        "break_end": "07:30:00",
        "is_available": True
    }

    response1 = client.post("/api/v1/work-schedules", json=schedule_data_before, headers=headers)
    assert response1.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    # ============================================
    # ACT & ASSERT: Intervalo DEPOIS do expediente
    # ============================================
    schedule_data_after = {
        "day_of_week": 1,
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "break_start": "19:00:00",  # ← DEPOIS do fim do expediente
        "break_end": "20:00:00",
        "is_available": True
    }

    response2 = client.post("/api/v1/work-schedules", json=schedule_data_after, headers=headers)
    assert response2.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_create_schedule_incomplete_break(client, test_db):
    """
    Testa validação de intervalo incompleto.

    Deve ter AMBOS break_start e break_end, ou NENHUM.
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

    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ACT & ASSERT: Apenas break_start (sem break_end)
    # ============================================
    schedule_data_only_start = {
        "day_of_week": 0,
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "break_start": "12:00:00",  # ← Tem início
        "break_end": None,  # ← Mas não tem fim
        "is_available": True
    }

    response1 = client.post("/api/v1/work-schedules", json=schedule_data_only_start, headers=headers)
    assert response1.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    # ============================================
    # ACT & ASSERT: Apenas break_end (sem break_start)
    # ============================================
    schedule_data_only_end = {
        "day_of_week": 1,
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "break_start": None,  # ← Não tem início
        "break_end": "13:00:00",  # ← Mas tem fim
        "is_available": True
    }

    response2 = client.post("/api/v1/work-schedules", json=schedule_data_only_end, headers=headers)
    assert response2.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_create_duplicate_schedule_same_day(client, test_db):
    """
    Testa que não permite criar dois horários para o mesmo dia.

    Fluxo:
    1. Criar horário para segunda-feira
    2. Tentar criar outro horário para segunda-feira
    3. Deve retornar erro 400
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

    token = login_response.json()["access_token"]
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

    token = login_response.json()["access_token"]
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

    token_a = login_a.json()["access_token"]
    prof_a_id = register_a.json()["professional_id"]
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

    token_b = login_b.json()["access_token"]
    prof_b_id = register_b.json()["professional_id"]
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
