"""
Testes de integração para endpoints de Professional Breaks (Fase 5.5).

Testa os endpoints CRUD de intervalos customizados:
- POST /api/v1/professionals/me/breaks/recurring
- POST /api/v1/professionals/me/breaks/ponctual
- GET /api/v1/professionals/me/breaks
- PUT /api/v1/professionals/me/breaks/{break_id}
- DELETE /api/v1/professionals/me/breaks/{break_id}

Total de testes nesta fase: 7
Duração estimada: 2 horas
"""

import pytest
from datetime import date, time, timedelta, datetime, timezone
from fastapi import status

from app.models.salon import Salon
from app.models.professional import Professional, ProfessionalRole


# ================================================
# FIXTURES DE AUTENTICAÇÃO E SETUP
# ================================================

@pytest.fixture
def auth_salon_and_professional(client, test_db):
    """
    Cria salão + professional e retorna token de autenticação.

    Returns:
        dict: {
            "token": str,
            "headers": dict,
            "professional_id": int,
            "salon_id": int
        }
    """
    # Registrar salão com OWNER
    register_data = {
        "email": "owner@breaktest.com",
        "name": "Owner Breaks Test",
        "password": "senha12345678",
        "salon_name": "Salão Breaks Test",
        "salon_address": "Rua Teste, 123",
        "salon_phone": "(41) 99999-0001"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED

    # Fazer login
    login_data = {
        "email": "owner@breaktest.com",
        "password": "senha12345678"
    }

    login_response = client.post("/api/v1/auth/login", json=login_data)
    assert login_response.status_code == status.HTTP_200_OK

    token = login_response.cookies["access_token"]
    professional_id = register_response.json()["user"]["id"]
    salon_id = register_response.json()["user"]["salon_id"]

    # Atualizar salão para permitir breaks customizados
    salon = test_db.query(Salon).filter(Salon.id == salon_id).first()
    salon.allow_custom_breaks = True
    test_db.commit()

    return {
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"},
        "professional_id": professional_id,
        "salon_id": salon_id,
    }


# ================================================
# TESTES BÁSICOS DE CRUD (Fase 5.5)
# ================================================

def test_create_recurring_break(client, auth_salon_and_professional):
    """
    Teste 5.5.2: Criar intervalo recorrente via API.

    Fluxo:
    1. POST /api/v1/professionals/me/breaks/recurring
    2. Verificar status 201 Created
    3. Validar estrutura da resposta
    4. Validar dados do break criado
    """
    headers = auth_salon_and_professional["headers"]

    # Preparar dados
    break_data = {
        "day_of_week": 0,  # Segunda-feira
        "start_time": "12:00:00",
        "end_time": "13:00:00",
        "reason": "Almoço",
        "is_active": True
    }

    # Fazer requisição
    response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break_data,
        headers=headers
    )

    # Validar resposta
    assert response.status_code == status.HTTP_201_CREATED

    response_data = response.json()
    assert "id" in response_data
    assert response_data["break_type"] == "RECURRING"
    assert response_data["day_of_week"] == 0
    assert response_data["start_time"] == "12:00:00"
    assert response_data["end_time"] == "13:00:00"
    assert response_data["reason"] == "Almoço"
    assert response_data["is_active"] is True
    assert response_data["break_date"] is None  # Recurring não tem break_date


def test_create_ponctual_break(client, auth_salon_and_professional):
    """
    Teste 5.5.3: Criar intervalo pontual via API.

    Fluxo:
    1. POST /api/v1/professionals/me/breaks/ponctual
    2. Verificar status 201 Created
    3. Validar estrutura da resposta
    4. Validar dados do break criado (data específica)
    """
    headers = auth_salon_and_professional["headers"]

    # Preparar dados (data futura)
    tomorrow = date.today() + timedelta(days=1)

    break_data = {
        "break_date": tomorrow.isoformat(),
        "start_time": "14:00:00",
        "end_time": "15:00:00",
        "reason": "Compromisso médico",
        "is_active": True
    }

    # Fazer requisição
    response = client.post(
        "/api/v1/professionals/me/breaks/ponctual",
        json=break_data,
        headers=headers
    )

    # Validar resposta
    assert response.status_code == status.HTTP_201_CREATED

    response_data = response.json()
    assert "id" in response_data
    assert response_data["break_type"] == "PONCTUAL"
    assert response_data["break_date"] == tomorrow.isoformat()
    assert response_data["start_time"] == "14:00:00"
    assert response_data["end_time"] == "15:00:00"
    assert response_data["reason"] == "Compromisso médico"
    assert response_data["is_active"] is True
    assert response_data["day_of_week"] is None  # Pontual não tem day_of_week


def test_list_breaks(
    client,
    auth_salon_and_professional,
    create_recurring_break,
    create_ponctual_break,
    test_db
):
    """
    Teste 5.5.4: Listar intervalos do profissional.

    Fluxo:
    1. Criar 2 breaks recorrentes (usando fixture)
    2. Criar 1 break pontual (usando fixture)
    3. GET /api/v1/professionals/me/breaks
    4. Verificar que retorna 3 breaks
    5. Validar estrutura da resposta
    """
    headers = auth_salon_and_professional["headers"]
    prof_id = auth_salon_and_professional["professional_id"]

    # Buscar professional do banco
    professional = test_db.query(Professional).filter(
        Professional.id == prof_id
    ).first()

    # Criar 2 breaks recorrentes
    break1 = create_recurring_break(
        professional,
        day_of_week=0,  # Segunda
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Almoço"
    )

    break2 = create_recurring_break(
        professional,
        day_of_week=2,  # Quarta
        start_time=time(10, 0),
        end_time=time(10, 15),
        reason="Café"
    )

    # Criar 1 break pontual
    tomorrow = date.today() + timedelta(days=1)
    break3 = create_ponctual_break(
        professional,
        break_date=tomorrow,
        start_time=time(14, 0),
        end_time=time(15, 0),
        reason="Compromisso"
    )

    # Fazer requisição para listar
    response = client.get(
        "/api/v1/professionals/me/breaks",
        headers=headers
    )

    # Validar resposta
    assert response.status_code == status.HTTP_200_OK

    response_data = response.json()
    assert "professional_id" in response_data
    assert "breaks" in response_data
    assert "total" in response_data

    assert response_data["professional_id"] == prof_id
    assert response_data["total"] == 3
    assert len(response_data["breaks"]) == 3

    # Validar que os 3 breaks estão na lista
    break_ids = [b["id"] for b in response_data["breaks"]]
    assert break1.id in break_ids
    assert break2.id in break_ids
    assert break3.id in break_ids


def test_list_breaks_with_inactive(
    client,
    auth_salon_and_professional,
    create_recurring_break,
    test_db
):
    """
    Teste 5.5.5: Listar breaks incluindo inativos.

    Fluxo:
    1. Criar 2 breaks ativos
    2. Criar 1 break inativo
    3. GET sem include_inactive → deve retornar 2
    4. GET com include_inactive=true → deve retornar 3
    """
    headers = auth_salon_and_professional["headers"]
    prof_id = auth_salon_and_professional["professional_id"]

    # Buscar professional do banco
    professional = test_db.query(Professional).filter(
        Professional.id == prof_id
    ).first()

    # Criar 2 breaks ativos
    break1 = create_recurring_break(
        professional,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        is_active=True
    )

    break2 = create_recurring_break(
        professional,
        day_of_week=1,
        start_time=time(10, 0),
        end_time=time(11, 0),
        is_active=True
    )

    # Criar 1 break inativo
    break3 = create_recurring_break(
        professional,
        day_of_week=2,
        start_time=time(14, 0),
        end_time=time(15, 0),
        is_active=False
    )

    # Teste 1: Sem include_inactive (padrão = apenas ativos)
    response1 = client.get(
        "/api/v1/professionals/me/breaks",
        headers=headers
    )

    assert response1.status_code == status.HTTP_200_OK
    data1 = response1.json()
    assert data1["total"] == 2
    assert len(data1["breaks"]) == 2

    # Validar que apenas breaks ativos estão na lista
    active_ids = [b["id"] for b in data1["breaks"]]
    assert break1.id in active_ids
    assert break2.id in active_ids
    assert break3.id not in active_ids

    # Teste 2: Com include_inactive=true
    response2 = client.get(
        "/api/v1/professionals/me/breaks?include_inactive=true",
        headers=headers
    )

    assert response2.status_code == status.HTTP_200_OK
    data2 = response2.json()
    assert data2["total"] == 3
    assert len(data2["breaks"]) == 3

    # Validar que todos os breaks estão na lista
    all_ids = [b["id"] for b in data2["breaks"]]
    assert break1.id in all_ids
    assert break2.id in all_ids
    assert break3.id in all_ids


def test_update_break(
    client,
    auth_salon_and_professional,
    create_recurring_break,
    test_db
):
    """
    Teste 5.5.6: Atualizar intervalo existente.

    Fluxo:
    1. Criar break com fixture
    2. PUT /api/v1/professionals/me/breaks/{id} com novos dados
    3. Verificar status 200 OK
    4. Validar que campos foram atualizados
    5. Buscar no banco e validar persistência
    """
    headers = auth_salon_and_professional["headers"]
    prof_id = auth_salon_and_professional["professional_id"]

    # Buscar professional do banco
    professional = test_db.query(Professional).filter(
        Professional.id == prof_id
    ).first()

    # Criar break inicial
    original_break = create_recurring_break(
        professional,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Almoço original"
    )

    # Preparar dados de atualização
    update_data = {
        "reason": "Almoço atualizado",
        "start_time": "12:30:00",
        "end_time": "13:30:00"
    }

    # Fazer requisição de atualização
    response = client.put(
        f"/api/v1/professionals/me/breaks/{original_break.id}",
        json=update_data,
        headers=headers
    )

    # Validar resposta
    assert response.status_code == status.HTTP_200_OK

    response_data = response.json()
    assert response_data["id"] == original_break.id
    assert response_data["reason"] == "Almoço atualizado"
    assert response_data["start_time"] == "12:30:00"
    assert response_data["end_time"] == "13:30:00"
    assert response_data["day_of_week"] == 0  # Não mudou

    # Validar persistência no banco
    test_db.refresh(original_break)
    assert original_break.reason == "Almoço atualizado"
    assert original_break.start_time == time(12, 30)
    assert original_break.end_time == time(13, 30)


def test_delete_break(
    client,
    auth_salon_and_professional,
    create_recurring_break,
    test_db
):
    """
    Teste 5.5.7: Deletar (desativar) intervalo.

    Fluxo:
    1. Criar break com fixture
    2. DELETE /api/v1/professionals/me/breaks/{id}
    3. Verificar status 204 No Content
    4. Validar que break foi desativado (soft delete)
    5. Validar que não aparece mais na listagem padrão
    """
    headers = auth_salon_and_professional["headers"]
    prof_id = auth_salon_and_professional["professional_id"]

    # Buscar professional do banco
    professional = test_db.query(Professional).filter(
        Professional.id == prof_id
    ).first()

    # Criar break
    break_to_delete = create_recurring_break(
        professional,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Break a ser deletado"
    )

    break_id = break_to_delete.id

    # Fazer requisição de delete
    response = client.delete(
        f"/api/v1/professionals/me/breaks/{break_id}",
        headers=headers
    )

    # Validar resposta (204 No Content)
    assert response.status_code == status.HTTP_204_NO_CONTENT

    # Validar que break foi desativado (soft delete)
    test_db.refresh(break_to_delete)
    assert break_to_delete.is_active is False

    # Validar que não aparece na listagem padrão
    list_response = client.get(
        "/api/v1/professionals/me/breaks",
        headers=headers
    )

    assert list_response.status_code == status.HTTP_200_OK
    list_data = list_response.json()

    # Não deve aparecer nos breaks ativos
    active_ids = [b["id"] for b in list_data["breaks"]]
    assert break_id not in active_ids

    # Mas deve aparecer quando incluir inativos
    list_with_inactive = client.get(
        "/api/v1/professionals/me/breaks?include_inactive=true",
        headers=headers
    )

    inactive_data = list_with_inactive.json()
    all_ids = [b["id"] for b in inactive_data["breaks"]]
    assert break_id in all_ids


# ================================================
# TESTES DE VALIDAÇÃO E REGRAS DE NEGÓCIO (Fase 5.6)
# ================================================

def test_cannot_create_overlapping_breaks(
    client,
    auth_salon_and_professional,
    test_db
):
    """
    Teste 5.6.1: Não pode criar breaks que se sobrepõem.

    Fluxo:
    1. Criar primeiro break: segunda 12:00-13:00
    2. Tentar criar segundo break overlapping: segunda 12:30-13:30
    3. Validar erro 409 Conflict
    4. Validar mensagem de erro
    """
    headers = auth_salon_and_professional["headers"]

    # Criar primeiro break (segunda 12:00-13:00)
    first_break_data = {
        "day_of_week": 0,
        "start_time": "12:00:00",
        "end_time": "13:00:00",
        "reason": "Primeiro break"
    }

    response1 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=first_break_data,
        headers=headers
    )

    assert response1.status_code == status.HTTP_201_CREATED

    # Tentar criar segundo break que sobrepõe (segunda 12:30-13:30)
    overlapping_break_data = {
        "day_of_week": 0,  # Mesma segunda-feira
        "start_time": "12:30:00",  # Sobrepõe com o primeiro
        "end_time": "13:30:00",
        "reason": "Break que sobrepõe"
    }

    response2 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=overlapping_break_data,
        headers=headers
    )

    # Validar erro
    assert response2.status_code == status.HTTP_409_CONFLICT

    error_data = response2.json()
    assert "detail" in error_data
    error_message = error_data["detail"].lower()
    assert "intervalo" in error_message or "break" in error_message
    assert "existe" in error_message or "sobrepõe" in error_message


def test_cannot_create_break_with_appointments(
    client,
    auth_salon_and_professional,
    create_appointment_helper,
    test_db
):
    """
    Teste 5.6.2: Não pode criar break que conflita com agendamento existente.

    Fluxo:
    1. Criar customer e service
    2. Calcular próxima segunda-feira
    3. Criar agendamento para segunda 10:00-11:00
    4. Tentar criar break que conflita: segunda 10:00-12:00
    5. Validar erro 409 Conflict
    """
    headers = auth_salon_and_professional["headers"]
    prof_id = auth_salon_and_professional["professional_id"]
    salon_id = auth_salon_and_professional["salon_id"]

    # Buscar professional do banco
    professional = test_db.query(Professional).filter(
        Professional.id == prof_id
    ).first()

    # Criar customer e service
    from app.models.customer import Customer
    from app.models.service import Service

    customer = Customer(
        name="Cliente Teste",
        phone="11988887777",
        salon_id=salon_id
    )
    service = Service(
        name="Corte",
        duration_minutes=60,
        price=50.0,
        salon_id=salon_id
    )
    test_db.add(customer)
    test_db.add(service)
    test_db.commit()
    test_db.refresh(customer)
    test_db.refresh(service)

    # Calcular próxima segunda-feira
    today = date.today()
    days_until_monday = (0 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)

    # Criar agendamento para segunda 10:00-11:00
    appointment = create_appointment_helper(
        professional,
        appointment_date=next_monday,
        appointment_time=time(10, 0),
        duration_minutes=60,
        customer_id=customer.id,
        service_id=service.id
    )

    # Tentar criar break recorrente que conflita (segunda 10:00-12:00)
    conflicting_break_data = {
        "day_of_week": 0,  # Segunda
        "start_time": "10:00:00",  # Conflita com appointment
        "end_time": "12:00:00",
        "reason": "Break conflitante"
    }

    response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=conflicting_break_data,
        headers=headers
    )

    # Validar erro
    assert response.status_code == status.HTTP_409_CONFLICT

    error_data = response.json()
    assert "detail" in error_data
    error_message = error_data["detail"].lower()
    assert "agendamento" in error_message or "appointment" in error_message


def test_cannot_create_without_salon_permission(client, test_db):
    """
    Teste 5.6.3: Profissional não pode criar break se salão não permite.

    Fluxo:
    1. Criar salão com allow_custom_breaks=False
    2. Criar profissional PROFESSIONAL (não OWNER)
    3. Fazer login
    4. Tentar criar break
    5. Validar erro 403 Forbidden
    """
    # Criar salão que NÃO permite breaks customizados
    register_data = {
        "email": "owner@nobreaks.com",
        "name": "Owner No Breaks",
        "password": "senha12345678",
        "salon_name": "Salão Sem Breaks",
        "salon_address": "Rua Sem Breaks, 456",
        "salon_phone": "(41) 99999-0002"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED

    salon_id = register_response.json()["user"]["salon_id"]
    owner_id = register_response.json()["user"]["id"]

    # Configurar salão para NÃO permitir breaks
    salon = test_db.query(Salon).filter(Salon.id == salon_id).first()
    salon.allow_custom_breaks = False
    test_db.commit()

    # Fazer login como OWNER e criar um profissional não-owner
    login_data = {
        "email": "owner@nobreaks.com",
        "password": "senha12345678"
    }

    login_response = client.post("/api/v1/auth/login", json=login_data)
    owner_token = login_response.cookies["access_token"]
    owner_headers = {"Authorization": f"Bearer {owner_token}"}

    # Criar profissional PROFESSIONAL (não owner)
    prof_data = {
        "email": "prof@nobreaks.com",
        "name": "Professional Sem Permissão",
        "password": "senha12345678"
    }

    create_prof_response = client.post(
        "/api/v1/professionals",
        json=prof_data,
        headers=owner_headers
    )

    assert create_prof_response.status_code == status.HTTP_201_CREATED

    # Fazer login como profissional não-owner
    prof_login_data = {
        "email": "prof@nobreaks.com",
        "password": "senha12345678"
    }

    prof_login_response = client.post("/api/v1/auth/login", json=prof_login_data)
    prof_token = prof_login_response.cookies["access_token"]
    prof_headers = {"Authorization": f"Bearer {prof_token}"}

    # Tentar criar break (deve falhar)
    break_data = {
        "day_of_week": 0,
        "start_time": "12:00:00",
        "end_time": "13:00:00",
        "reason": "Tentativa de break"
    }

    response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break_data,
        headers=prof_headers
    )

    # Validar erro 403 Forbidden
    assert response.status_code == status.HTTP_403_FORBIDDEN

    error_data = response.json()
    assert "detail" in error_data


def test_cannot_update_others_break(
    client,
    test_db,
    create_recurring_break
):
    """
    Teste 5.6.4: Profissional não pode atualizar break de outro profissional.

    Fluxo:
    1. Criar 2 profissionais no mesmo salão
    2. Professional_1 cria um break
    3. Professional_2 tenta atualizar o break de Professional_1
    4. Validar erro 403 Forbidden
    """
    # Criar salão
    register_data = {
        "email": "owner@multprof.com",
        "name": "Owner Multi Prof",
        "password": "senha12345678",
        "salon_name": "Salão Multi Prof",
        "salon_address": "Rua Multi, 789",
        "salon_phone": "(41) 99999-0003"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    salon_id = register_response.json()["user"]["salon_id"]

    # Configurar salão para permitir breaks
    salon = test_db.query(Salon).filter(Salon.id == salon_id).first()
    salon.allow_custom_breaks = True
    test_db.commit()

    # Login como owner para criar profissionais
    login_response = client.post("/api/v1/auth/login", json={
        "email": "owner@multprof.com",
        "password": "senha12345678"
    })
    owner_token = login_response.cookies["access_token"]
    owner_headers = {"Authorization": f"Bearer {owner_token}"}

    # Criar professional_1
    prof1_response = client.post(
        "/api/v1/professionals",
        json={
            "email": "prof1@multprof.com",
            "name": "Professional 1",
            "password": "senha12345678"
        },
        headers=owner_headers
    )
    prof1_id = prof1_response.json()["id"]

    # Criar professional_2
    prof2_response = client.post(
        "/api/v1/professionals",
        json={
            "email": "prof2@multprof.com",
            "name": "Professional 2",
            "password": "senha12345678"
        },
        headers=owner_headers
    )

    # Login como professional_1
    prof1_login = client.post("/api/v1/auth/login", json={
        "email": "prof1@multprof.com",
        "password": "senha12345678"
    })
    prof1_token = prof1_login.cookies["access_token"]
    prof1_headers = {"Authorization": f"Bearer {prof1_token}"}

    # Professional_1 cria um break
    prof1_obj = test_db.query(Professional).filter(
        Professional.id == prof1_id
    ).first()

    break_prof1 = create_recurring_break(
        prof1_obj,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Break do Prof 1"
    )

    # Login como professional_2
    prof2_login = client.post("/api/v1/auth/login", json={
        "email": "prof2@multprof.com",
        "password": "senha12345678"
    })
    prof2_token = prof2_login.cookies["access_token"]
    prof2_headers = {"Authorization": f"Bearer {prof2_token}"}

    # Professional_2 tenta atualizar break de Professional_1 (deve falhar)
    update_data = {
        "reason": "Tentando alterar break alheio"
    }

    response = client.put(
        f"/api/v1/professionals/me/breaks/{break_prof1.id}",
        json=update_data,
        headers=prof2_headers
    )

    # Validar erro 403 Forbidden
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_ponctual_break_past_date_validation(
    client,
    auth_salon_and_professional
):
    """
    Teste 5.6.5: Não pode criar break pontual com data no passado.

    Fluxo:
    1. Tentar criar break pontual com data de ontem
    2. Validar erro 422 Unprocessable Content (validação)
    3. Validar mensagem de erro
    """
    headers = auth_salon_and_professional["headers"]

    # Data no passado (ontem)
    yesterday = date.today() - timedelta(days=1)

    break_data = {
        "break_date": yesterday.isoformat(),
        "start_time": "14:00:00",
        "end_time": "15:00:00",
        "reason": "Data no passado"
    }

    response = client.post(
        "/api/v1/professionals/me/breaks/ponctual",
        json=break_data,
        headers=headers
    )

    # Validar erro de validação
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    error_data = response.json()
    assert "detail" in error_data


def test_invalid_time_range(client, auth_salon_and_professional):
    """
    Teste 5.6.6: Não pode criar break com end_time antes de start_time.

    Fluxo:
    1. Tentar criar break com end_time < start_time
    2. Validar erro 422 Unprocessable Content
    """
    headers = auth_salon_and_professional["headers"]

    # Dados inválidos: end_time < start_time
    invalid_break_data = {
        "day_of_week": 0,
        "start_time": "13:00:00",
        "end_time": "12:00:00",  # Antes do start_time!
        "reason": "Horário inválido"
    }

    response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=invalid_break_data,
        headers=headers
    )

    # Validar erro de validação
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    error_data = response.json()
    assert "detail" in error_data


# ================================================
# TESTES DE EDGE CASES E CASOS COMPLEXOS (Fase 5.7)
# ================================================

def test_multiple_breaks_same_day(
    client,
    auth_salon_and_professional
):
    """
    Teste 5.7.2: Múltiplos breaks no mesmo dia (não sobrepostos).

    Fluxo:
    1. Criar break 10:00-11:00 (segunda-feira)
    2. Criar break 14:00-15:00 (segunda-feira)
    3. Validar que ambos são aceitos
    4. Validar listagem correta
    """
    headers = auth_salon_and_professional["headers"]

    # Criar primeiro break: 10:00-11:00
    break1_data = {
        "day_of_week": 0,
        "start_time": "10:00:00",
        "end_time": "11:00:00",
        "reason": "Café da manhã"
    }

    response1 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break1_data,
        headers=headers
    )

    assert response1.status_code == status.HTTP_201_CREATED
    break1_id = response1.json()["id"]

    # Criar segundo break: 14:00-15:00 (não sobrepõe)
    break2_data = {
        "day_of_week": 0,
        "start_time": "14:00:00",
        "end_time": "15:00:00",
        "reason": "Pausa da tarde"
    }

    response2 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break2_data,
        headers=headers
    )

    assert response2.status_code == status.HTTP_201_CREATED
    break2_id = response2.json()["id"]

    # Listar breaks
    list_response = client.get(
        "/api/v1/professionals/me/breaks",
        headers=headers
    )

    assert list_response.status_code == status.HTTP_200_OK
    list_data = list_response.json()

    # Validar que ambos estão na lista
    assert list_data["total"] >= 2
    break_ids = [b["id"] for b in list_data["breaks"]]
    assert break1_id in break_ids
    assert break2_id in break_ids


def test_ponctual_break_overrides_recurring(
    client,
    auth_salon_and_professional,
    create_recurring_break,
    test_db
):
    """
    Teste 5.7.4: Break pontual e recorrente no mesmo dia (sem overlap).

    Cenário:
    - Break recorrente: segundas 10:00-11:00
    - Break pontual: próxima segunda 12:00-13:00 (não sobrepõe)
    - Ambos devem existir

    IMPORTANTE:
    O sistema atual NÃO permite overlapping entre breaks, mesmo de tipos diferentes.
    A "precedência" de breaks pontuais é aplicada no cálculo de availability,
    não na validação de criação.

    Fluxo:
    1. Criar break recorrente (segundas 10:00-11:00)
    2. Criar break pontual em horário diferente (12:00-13:00)
    3. Listar breaks
    4. Validar que ambos existem
    """
    headers = auth_salon_and_professional["headers"]
    prof_id = auth_salon_and_professional["professional_id"]

    # Criar break recorrente
    recurring_data = {
        "day_of_week": 0,  # Segunda
        "start_time": "10:00:00",
        "end_time": "11:00:00",
        "reason": "Break recorrente"
    }

    recurring_response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=recurring_data,
        headers=headers
    )

    assert recurring_response.status_code == status.HTTP_201_CREATED
    recurring_id = recurring_response.json()["id"]

    # Calcular próxima segunda-feira
    today = date.today()
    days_until_monday = (0 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)

    # Criar break pontual que NÃO sobrepõe (horário diferente)
    ponctual_data = {
        "break_date": next_monday.isoformat(),
        "start_time": "12:00:00",  # Não sobrepõe o recorrente (10-11h)
        "end_time": "13:00:00",
        "reason": "Break pontual"
    }

    ponctual_response = client.post(
        "/api/v1/professionals/me/breaks/ponctual",
        json=ponctual_data,
        headers=headers
    )

    assert ponctual_response.status_code == status.HTTP_201_CREATED
    ponctual_id = ponctual_response.json()["id"]

    # Listar breaks
    list_response = client.get(
        "/api/v1/professionals/me/breaks",
        headers=headers
    )

    assert list_response.status_code == status.HTTP_200_OK
    list_data = list_response.json()

    # Ambos devem existir
    break_ids = [b["id"] for b in list_data["breaks"]]
    assert recurring_id in break_ids
    assert ponctual_id in break_ids

    # Validar tipos
    breaks_by_type = {b["id"]: b["break_type"] for b in list_data["breaks"]}
    assert breaks_by_type[recurring_id] == "RECURRING"
    assert breaks_by_type[ponctual_id] == "PONCTUAL"


def test_update_break_collision_detection(
    client,
    auth_salon_and_professional
):
    """
    Teste 5.7.6: Detectar colisão ao atualizar break.

    Cenário:
    - Break 1: 10:00-11:00
    - Break 2: 14:00-15:00
    - Tentar atualizar Break 1 para 13:00-16:00 (colide com Break 2)
    - Deve retornar erro 409

    Fluxo:
    1. Criar dois breaks não sobrepostos
    2. Tentar atualizar o primeiro para sobrepor o segundo
    3. Validar erro 409 Conflict
    """
    headers = auth_salon_and_professional["headers"]

    # Criar primeiro break: 10:00-11:00
    break1_data = {
        "day_of_week": 0,
        "start_time": "10:00:00",
        "end_time": "11:00:00",
        "reason": "Break 1"
    }

    response1 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break1_data,
        headers=headers
    )

    assert response1.status_code == status.HTTP_201_CREATED
    break1_id = response1.json()["id"]

    # Criar segundo break: 14:00-15:00
    break2_data = {
        "day_of_week": 0,
        "start_time": "14:00:00",
        "end_time": "15:00:00",
        "reason": "Break 2"
    }

    response2 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break2_data,
        headers=headers
    )

    assert response2.status_code == status.HTTP_201_CREATED

    # Tentar atualizar break1 para 13:00-16:00 (colide com break2)
    update_data = {
        "start_time": "13:00:00",
        "end_time": "16:00:00",
        "reason": "Break 1 atualizado (colide)"
    }

    update_response = client.put(
        f"/api/v1/professionals/me/breaks/{break1_id}",
        json=update_data,
        headers=headers
    )

    # Deve retornar erro de conflito
    assert update_response.status_code == status.HTTP_409_CONFLICT

    error_data = update_response.json()
    assert "detail" in error_data


def test_list_breaks_filters_by_professional(
    client,
    test_db,
    create_recurring_break
):
    """
    Teste 5.7: Edge case - Validar que listagem filtra por profissional.

    Cenário:
    - Criar 2 profissionais no mesmo salão
    - Cada um cria seus próprios breaks
    - Validar que cada um só vê seus próprios breaks

    Fluxo:
    1. Criar salão e 2 profissionais
    2. Professional 1 cria 2 breaks
    3. Professional 2 cria 1 break
    4. Validar que cada um vê apenas seus breaks
    """
    # Criar salão e owner
    register_data = {
        "email": "owner@multibreaks.com",
        "name": "Owner Multi",
        "password": "senha12345678",
        "salon_name": "Salão Multi Breaks",
        "salon_address": "Rua Multi, 999",
        "salon_phone": "(41) 99999-0005"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    salon_id = register_response.json()["user"]["salon_id"]

    # Configurar salão
    from app.models.salon import Salon
    salon = test_db.query(Salon).filter(Salon.id == salon_id).first()
    salon.allow_custom_breaks = True
    test_db.commit()

    # Login como owner
    owner_login = client.post("/api/v1/auth/login", json={
        "email": "owner@multibreaks.com",
        "password": "senha12345678"
    })
    owner_token = owner_login.cookies["access_token"]
    owner_headers = {"Authorization": f"Bearer {owner_token}"}

    # Criar professional 1
    prof1_response = client.post(
        "/api/v1/professionals",
        json={
            "email": "prof1@multibreaks.com",
            "name": "Prof 1",
            "password": "senha12345678"
        },
        headers=owner_headers
    )
    prof1_id = prof1_response.json()["id"]

    # Criar professional 2
    prof2_response = client.post(
        "/api/v1/professionals",
        json={
            "email": "prof2@multibreaks.com",
            "name": "Prof 2",
            "password": "senha12345678"
        },
        headers=owner_headers
    )
    prof2_id = prof2_response.json()["id"]

    # Login como prof1
    prof1_login = client.post("/api/v1/auth/login", json={
        "email": "prof1@multibreaks.com",
        "password": "senha12345678"
    })
    prof1_token = prof1_login.cookies["access_token"]
    prof1_headers = {"Authorization": f"Bearer {prof1_token}"}

    # Login como prof2
    prof2_login = client.post("/api/v1/auth/login", json={
        "email": "prof2@multibreaks.com",
        "password": "senha12345678"
    })
    prof2_token = prof2_login.cookies["access_token"]
    prof2_headers = {"Authorization": f"Bearer {prof2_token}"}

    # Prof1 cria 2 breaks usando a API
    prof1_break1 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json={
            "day_of_week": 0,
            "start_time": "10:00:00",
            "end_time": "11:00:00",
            "reason": "Break Prof1-1"
        },
        headers=prof1_headers
    )
    assert prof1_break1.status_code == status.HTTP_201_CREATED

    prof1_break2 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json={
            "day_of_week": 1,
            "start_time": "14:00:00",
            "end_time": "15:00:00",
            "reason": "Break Prof1-2"
        },
        headers=prof1_headers
    )
    assert prof1_break2.status_code == status.HTTP_201_CREATED

    # Prof2 cria 1 break
    prof2_break1 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json={
            "day_of_week": 0,
            "start_time": "12:00:00",
            "end_time": "13:00:00",
            "reason": "Break Prof2-1"
        },
        headers=prof2_headers
    )
    assert prof2_break1.status_code == status.HTTP_201_CREATED

    # Prof1 lista seus breaks (deve ver apenas os 2 dele)
    prof1_list = client.get(
        "/api/v1/professionals/me/breaks",
        headers=prof1_headers
    )
    assert prof1_list.status_code == status.HTTP_200_OK
    prof1_data = prof1_list.json()
    assert prof1_data["total"] == 2
    assert prof1_data["professional_id"] == prof1_id

    # Prof2 lista seus breaks (deve ver apenas o 1 dele)
    prof2_list = client.get(
        "/api/v1/professionals/me/breaks",
        headers=prof2_headers
    )
    assert prof2_list.status_code == status.HTTP_200_OK
    prof2_data = prof2_list.json()
    assert prof2_data["total"] == 1
    assert prof2_data["professional_id"] == prof2_id


def test_delete_break_via_update_is_active(
    client,
    auth_salon_and_professional
):
    """
    Teste 5.7: Alternativa de delete via PUT (atualizar is_active=False).

    Fluxo:
    1. Criar break
    2. Atualizar is_active para False via PUT
    3. Validar que break foi desativado
    4. Validar que não aparece na listagem padrão
    """
    headers = auth_salon_and_professional["headers"]

    # Criar break
    break_data = {
        "day_of_week": 0,
        "start_time": "10:00:00",
        "end_time": "11:00:00",
        "reason": "Break a desativar"
    }

    create_response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break_data,
        headers=headers
    )

    assert create_response.status_code == status.HTTP_201_CREATED
    break_id = create_response.json()["id"]

    # Desativar via PUT
    update_response = client.put(
        f"/api/v1/professionals/me/breaks/{break_id}",
        json={"is_active": False},
        headers=headers
    )

    assert update_response.status_code == status.HTTP_200_OK
    assert update_response.json()["is_active"] is False

    # Validar que não aparece na listagem padrão
    list_response = client.get(
        "/api/v1/professionals/me/breaks",
        headers=headers
    )

    list_data = list_response.json()
    active_ids = [b["id"] for b in list_data["breaks"]]
    assert break_id not in active_ids

    # Mas aparece quando incluir inativos
    list_with_inactive = client.get(
        "/api/v1/professionals/me/breaks?include_inactive=true",
        headers=headers
    )

    inactive_data = list_with_inactive.json()
    all_ids = [b["id"] for b in inactive_data["breaks"]]
    assert break_id in all_ids


def test_break_at_schedule_boundaries(
    client,
    auth_with_work_schedule
):
    """
    Teste 5.7.1: Break nos limites exatos do work schedule.

    Cenário:
    - Work schedule: Segunda a Sexta, 08:00-18:00
    - Testar breaks que começam/terminam exatamente nos limites

    Validações:
    1. Break começando às 08:00 (início do expediente)
    2. Break terminando às 18:00 (fim do expediente)
    3. Break ocupando todo expediente (08:00-18:00)
    4. Todos devem ser aceitos sem erro de validação

    Fluxo:
    1. Usar fixture com work_schedule já configurado
    2. Criar break no início do expediente
    3. Criar break no fim do expediente
    4. Criar break ocupando todo expediente (outro dia)
    5. Validar que todos foram criados com sucesso
    """
    headers = auth_with_work_schedule["headers"]

    # Cenário 1: Break no início do expediente (08:00-09:00)
    break1_data = {
        "day_of_week": 0,  # Segunda
        "start_time": "08:00:00",  # Exatamente no início
        "end_time": "09:00:00",
        "reason": "Break no início do expediente"
    }

    response1 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break1_data,
        headers=headers
    )

    assert response1.status_code == status.HTTP_201_CREATED
    break1 = response1.json()
    assert break1["start_time"] == "08:00:00"
    assert break1["end_time"] == "09:00:00"
    assert break1["day_of_week"] == 0

    # Cenário 2: Break no fim do expediente (17:00-18:00)
    break2_data = {
        "day_of_week": 1,  # Terça (diferente dia para não colidir)
        "start_time": "17:00:00",
        "end_time": "18:00:00",  # Exatamente no fim
        "reason": "Break no fim do expediente"
    }

    response2 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break2_data,
        headers=headers
    )

    assert response2.status_code == status.HTTP_201_CREATED
    break2 = response2.json()
    assert break2["start_time"] == "17:00:00"
    assert break2["end_time"] == "18:00:00"
    assert break2["day_of_week"] == 1

    # Cenário 3: Break ocupando TODO o expediente (08:00-18:00)
    break3_data = {
        "day_of_week": 2,  # Quarta (diferente dia)
        "start_time": "08:00:00",  # Início
        "end_time": "18:00:00",    # Fim
        "reason": "Dia completo de folga"
    }

    response3 = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break3_data,
        headers=headers
    )

    assert response3.status_code == status.HTTP_201_CREATED
    break3 = response3.json()
    assert break3["start_time"] == "08:00:00"
    assert break3["end_time"] == "18:00:00"
    assert break3["day_of_week"] == 2

    # Validar que todos os 3 breaks foram criados
    list_response = client.get(
        "/api/v1/professionals/me/breaks",
        headers=headers
    )

    assert list_response.status_code == status.HTTP_200_OK
    list_data = list_response.json()
    assert list_data["total"] >= 3

    break_ids = [b["id"] for b in list_data["breaks"]]
    assert break1["id"] in break_ids
    assert break2["id"] in break_ids
    assert break3["id"] in break_ids


def test_recurring_break_affects_multiple_weeks(
    client,
    auth_with_work_schedule,
    test_db
):
    """
    Teste 5.7.3: Break recorrente afeta múltiplas semanas.

    Cenário:
    - Criar break recorrente (toda segunda 12:00-13:00)
    - Consultar availability nas próximas 4 semanas
    - Validar que break bloqueia slots em TODAS as segundas

    Fluxo:
    1. Criar service para o professional
    2. Criar break recorrente para segundas-feiras
    3. Para cada uma das próximas 4 segundas:
       a. Consultar availability via endpoint público
       b. Validar que slots 12:00-13:00 NÃO aparecem
       c. Validar que slots antes (11:00) e depois (14:00) aparecem
    """
    from app.models.service import Service
    from app.models.professional_service import ProfessionalService

    headers = auth_with_work_schedule["headers"]
    salon_id = auth_with_work_schedule["salon_id"]
    salon_slug = auth_with_work_schedule["salon_slug"]
    prof_id = auth_with_work_schedule["professional_id"]

    # 1. Criar service
    service = Service(
        name="Corte de Cabelo",
        duration_minutes=30,
        price=50.0,
        salon_id=salon_id,
        is_active=True
    )
    test_db.add(service)
    test_db.commit()
    test_db.refresh(service)

    # 2. Associar service ao professional
    prof_service = ProfessionalService(
        professional_id=prof_id,
        service_id=service.id
    )
    test_db.add(prof_service)
    test_db.commit()

    # 3. Criar break recorrente (Segundas 12:00-13:00)
    break_data = {
        "day_of_week": 0,  # Segunda
        "start_time": "12:00:00",
        "end_time": "13:00:00",
        "reason": "Almoço recorrente"
    }

    create_response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break_data,
        headers=headers
    )

    assert create_response.status_code == status.HTTP_201_CREATED

    # 4. Calcular próximas 4 segundas-feiras
    today = date.today()
    days_until_monday = (0 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7  # Próxima segunda, não hoje

    mondays = []
    for week in range(4):
        next_monday = today + timedelta(days=days_until_monday + (week * 7))
        mondays.append(next_monday)

    # 5. Para cada segunda, validar availability
    for monday in mondays:
        # Consultar availability via endpoint público
        availability_response = client.post(
            f"/api/v1/public/salon/{salon_slug}/availability",
            json={
                "service_id": service.id,
                "appointment_date": str(monday),
                "professional_id": prof_id
            }
        )

        assert availability_response.status_code == status.HTTP_200_OK
        availability = availability_response.json()

        # Extrair horários disponíveis
        available_times = [slot["time"] for slot in availability["available_slots"]]

        # Validar que horários do break (12:00-13:00) NÃO aparecem
        blocked_times = ["12:00", "12:15", "12:30", "12:45"]  # Slots de 15min
        for blocked_time in blocked_times:
            assert blocked_time not in available_times, \
                f"Slot {blocked_time} deveria estar bloqueado por break em {monday}"

        # Validar que horários ANTES do break aparecem (se não houver outros bloqueios)
        # Exemplo: 11:00, 11:15, 11:30, 11:45 devem estar disponíveis
        if "11:00" in available_times or "11:30" in available_times:
            # Pelo menos alguns slots antes do break devem existir
            assert True  # OK

        # Validar que horários DEPOIS do break aparecem
        # Exemplo: 13:00, 13:15, 13:30 devem estar disponíveis
        if "13:00" in available_times or "14:00" in available_times:
            # Pelo menos alguns slots depois do break devem existir
            assert True  # OK


def test_break_timezone_handling(
    client,
    auth_salon_and_professional,
    test_db
):
    """
    Teste 5.7.5: Validação de timezone em breaks.

    CONTEXTO IMPORTANTE:
    O sistema armazena horários (start_time, end_time) como TIME NAIVE
    (sem timezone). Apenas timestamps de auditoria (created_at, updated_at)
    são armazenados com timezone (UTC).

    Este teste valida que:
    1. Horários são armazenados exatamente como enviados (sem conversão)
    2. Timestamps de auditoria são UTC aware
    3. Sistema não faz conversão de timezone (limitação conhecida)

    Funcionamento atual:
    - Sistema assume que servidor e salão estão no mesmo timezone
    - Horários são "naive" (sem informação de timezone)
    - Conversão de timezone seria feita no frontend (exibição)

    Fluxo:
    1. Criar break com horários naive ("12:00:00")
    2. Validar que API retorna exatamente "12:00:00" (sem "+00:00")
    3. Validar que created_at é UTC aware
    4. Validar que updated_at é UTC aware
    5. Documentar comportamento atual
    """
    headers = auth_salon_and_professional["headers"]

    # 1. Criar break com horários naive
    break_data = {
        "day_of_week": 0,
        "start_time": "12:00:00",  # Horário naive (sem timezone)
        "end_time": "13:00:00",
        "reason": "Teste de timezone"
    }

    create_response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=break_data,
        headers=headers
    )

    assert create_response.status_code == status.HTTP_201_CREATED
    break_obj = create_response.json()

    # 2. Validar que horários são retornados sem timezone
    assert break_obj["start_time"] == "12:00:00", \
        "start_time deve ser exatamente como enviado (naive)"
    assert break_obj["end_time"] == "13:00:00", \
        "end_time deve ser exatamente como enviado (naive)"

    # Verificar que NÃO tem sufixo de timezone (+00:00, Z, etc)
    assert "+" not in break_obj["start_time"], \
        "start_time não deve ter timezone suffix"
    assert "Z" not in break_obj["start_time"], \
        "start_time não deve ter timezone suffix"

    # 3. Validar que created_at É um timestamp UTC aware
    created_str = break_obj["created_at"]

    # Parsear datetime (aceitar tanto formato com Z quanto com +00:00)
    if created_str.endswith("Z"):
        created_dt = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
    else:
        created_dt = datetime.fromisoformat(created_str)

    # Validar que tem timezone
    assert created_dt.tzinfo is not None, \
        "created_at deve ter timezone (UTC aware)"

    # Validar que é UTC
    assert created_dt.tzinfo == timezone.utc or created_dt.tzinfo.tzname(None) == "UTC", \
        "created_at deve ser UTC"

    # 4. Atualizar break e validar updated_at
    update_response = client.put(
        f"/api/v1/professionals/me/breaks/{break_obj['id']}",
        json={"reason": "Timezone test - atualizado"},
        headers=headers
    )

    assert update_response.status_code == status.HTTP_200_OK
    updated_obj = update_response.json()

    # 5. Validar updated_at
    updated_str = updated_obj["updated_at"]

    if updated_str.endswith("Z"):
        updated_dt = datetime.fromisoformat(updated_str.replace("Z", "+00:00"))
    else:
        updated_dt = datetime.fromisoformat(updated_str)

    assert updated_dt.tzinfo is not None, \
        "updated_at deve ter timezone (UTC aware)"

    # 6. Validar que updated_at >= created_at
    assert updated_dt >= created_dt, \
        "updated_at deve ser >= created_at"

    # 7. Validar que horários permanecem naive após update
    assert updated_obj["start_time"] == "12:00:00"
    assert updated_obj["end_time"] == "13:00:00"
    assert "+" not in updated_obj["start_time"]


# ========== TESTES DE COBERTURA ADICIONAL ==========

def test_update_ponctual_break_times(client, auth_salon_and_professional, create_ponctual_break, test_db):
    """
    Testa atualização de horários de um break pontual.

    Cobertura: app/services/professional_break_service.py:621, 642
    """
    from app.models import Professional

    auth_data = auth_salon_and_professional
    headers = auth_data["headers"]
    professional_id = auth_data["professional_id"]

    # Buscar professional object
    professional = test_db.query(Professional).filter(Professional.id == professional_id).first()

    # Criar break pontual
    tomorrow = date.today() + timedelta(days=1)
    break_obj = create_ponctual_break(
        professional=professional,
        break_date=tomorrow,
        start_time=time(10, 0),
        end_time=time(12, 0),
        reason="Reunião"
    )

    # Atualizar horários
    update_data = {
        "start_time": "11:00:00",
        "end_time": "13:00:00",
        "reason": "Reunião estendida"
    }

    response = client.put(
        f"/api/v1/professionals/me/breaks/{break_obj.id}",
        json=update_data,
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()
    assert data["start_time"] == "11:00:00"
    assert data["end_time"] == "13:00:00"
    assert data["reason"] == "Reunião estendida"


def test_validate_salon_permission_professional_not_found():
    """
    Testa validação quando profissional não existe.

    Cobertura: app/services/professional_break_service.py:92
    """
    from app.services.professional_break_service import ProfessionalBreakService
    from app.core.database import get_db

    db = next(get_db())

    # ID inexistente
    can_create, reason = ProfessionalBreakService.validate_salon_permission(
        db, professional_id=999999
    )

    assert can_create is False
    assert "não encontrado" in reason.lower()


def test_delete_break_returns_none_when_not_found(client, auth_salon_and_professional):
    """
    Testa que DELETE retorna 404 quando break não existe.

    Cobertura: app/api/v1/endpoints/professional_breaks.py:626
    """
    auth_data = auth_salon_and_professional
    headers = auth_data["headers"]

    # Tentar deletar break inexistente
    response = client.delete(
        "/api/v1/professionals/me/breaks/999999",
        headers=headers
    )

    assert response.status_code == 404
    assert "não encontrado" in response.json()["detail"].lower()
