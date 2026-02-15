"""
Testes de integração para Auto-cadastro de Clientes.

Cenário 2.1: Auto-cadastro de cliente (ROTEIRO_TESTES_V1.md)

Testa o fluxo completo:
- Cliente acessa link público do salão
- Faz agendamento (auto-cadastro automático)
- Verificação de cliente existente
- Validações de negócio
"""

from fastapi import status
from datetime import date, time, datetime, timedelta
from app.core.logging_config import get_logger

logger = get_logger(__name__)


# ============================================
# HELPER FUNCTION
# ============================================


def create_salon_with_service_and_schedule(client, test_db):
    """
    Helper para criar estrutura básica para testes de agendamento público.

    Cria:
    - Salão com slug
    - Profissional OWNER
    - Serviço
    - Horário de trabalho

    Returns:
        dict com salon_id, salon_slug, service_id, professional_id, token
    """
    # ============================================
    # 1. Registrar salão
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Beleza Total",
        "salon_address": "Rua das Flores, 123",
        "salon_phone": "(41) 99999-9999",
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED

    register_result = register_response.json()
    salon_id = register_result["user"]["salon_id"]
    professional_id = register_result["user"]["id"]

    # ============================================
    # 2. Login
    # ============================================
    login_response = client.post(
        "/api/v1/auth/login", json={"email": "dono@salaoteste.com", "password": "senha12345678"}
    )
    assert login_response.status_code == status.HTTP_200_OK
    token = login_response.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # 3. Buscar slug do salão
    # ============================================
    salon_response = client.get("/api/v1/salons/my-salon", headers=headers)
    assert salon_response.status_code == status.HTTP_200_OK
    salon_slug = salon_response.json()["slug"]

    # ============================================
    # 4. Criar serviço
    # ============================================
    service_data = {
        "name": "Corte Masculino",
        "description": "Corte tradicional",
        "price": "50.00",
        "duration_minutes": 30,
    }

    service_response = client.post("/api/v1/services", json=service_data, headers=headers)
    assert service_response.status_code == status.HTTP_201_CREATED
    service_id = service_response.json()["id"]

    # ============================================
    # 4.1. Associar profissional ao serviço (direto no banco)
    # ============================================
    from app.models import ProfessionalService

    prof_service_link = ProfessionalService(professional_id=professional_id, service_id=service_id)
    test_db.add(prof_service_link)
    test_db.commit()

    # ============================================
    # 5. Criar horário de trabalho (próxima segunda-feira)
    # ============================================
    # Calcular próxima segunda (day_of_week=0)
    today = date.today()
    days_ahead = (0 - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7  # Próxima segunda, não hoje
    next_monday = today + timedelta(days=days_ahead)

    schedule_data = {
        "day_of_week": 0,  # Segunda-feira
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "is_available": True,
    }

    schedule_response = client.post("/api/v1/work-schedules", json=schedule_data, headers=headers)
    assert schedule_response.status_code == status.HTTP_201_CREATED

    return {
        "salon_id": salon_id,
        "salon_slug": salon_slug,
        "service_id": service_id,
        "professional_id": professional_id,
        "token": token,
        "next_monday": next_monday,
    }


# ============================================
# CENÁRIO 2.1: AUTO-CADASTRO DE CLIENTE
# ============================================

# ============================================
# GRUPO 1: AUTO-CADASTRO BÁSICO
# ============================================


def test_auto_register_customer_via_public_appointment(client, test_db):
    """
    Testa auto-cadastro de cliente através de agendamento público.

    Fluxo:
    1. Criar salão com serviço e horário
    2. Fazer agendamento público com dados do cliente
    3. Verificar que cliente foi criado automaticamente
    4. Verificar dados no banco
    5. Verificar que agendamento foi criado
    """

    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_salon_with_service_and_schedule(client, test_db)

    # ============================================
    # ARRANGE - Preparar dados do agendamento
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["next_monday"]),
        "appointment_time": "10:00:00",
        "customer": {"name": "Maria Santos", "phone": "(41) 98765-4321", "email": "maria@email.com"},
    }

    # ============================================
    # ACT - Fazer agendamento público
    # ============================================

    # 🔍 DEBUG: Ver URL completa
    logger.debug(f"\n🔍 Fazendo POST para: /api/v1/public/salon/{setup['salon_slug']}/appointments")
    logger.debug(f"🔍 Dados enviados: {appointment_data}")

    response = client.post(f"/api/v1/public/salon/{setup['salon_slug']}/appointments", json=appointment_data)

    # 🔍 DEBUG: Ver resposta
    logger.debug(f"🔍 Status Code: {response.status_code}")
    logger.debug(f"🔍 Resposta: {response.json()}")

    # ============================================
    # ASSERT - Verificar resultados
    # ============================================

    # 1. Status code deve ser 201 (Created)
    assert response.status_code == status.HTTP_201_CREATED

    # 2. Resposta deve ter estrutura correta
    response_data = response.json()
    assert "id" in response_data
    assert "customer" in response_data
    assert "service" in response_data
    assert "appointment_date" in response_data
    assert "appointment_time" in response_data
    assert "status" in response_data

    # 3. Dados do cliente na resposta
    customer_data = response_data["customer"]
    assert customer_data["name"] == appointment_data["customer"]["name"]
    assert customer_data["phone"] == appointment_data["customer"]["phone"]
    assert "id" in customer_data

    # ============================================
    # VERIFICAR NO BANCO DE DADOS - CLIENTE
    # ============================================

    from app.models import Customer

    # Verificar se cliente foi criado
    customer = (
        test_db.query(Customer)
        .filter(Customer.phone == appointment_data["customer"]["phone"], Customer.salon_id == setup["salon_id"])
        .first()
    )

    assert customer is not None
    assert customer.name == appointment_data["customer"]["name"]
    assert customer.phone == appointment_data["customer"]["phone"]
    assert customer.email == appointment_data["customer"]["email"]
    assert customer.salon_id == setup["salon_id"]
    assert customer.created_by_professional_id is None  # Auto-cadastro = None
    assert customer.is_active is True

    # ============================================
    # VERIFICAR NO BANCO DE DADOS - AGENDAMENTO
    # ============================================

    from app.models import Appointment

    appointment = test_db.query(Appointment).filter(Appointment.id == response_data["id"]).first()

    assert appointment is not None
    assert appointment.customer_id == customer.id
    assert appointment.service_id == setup["service_id"]
    assert appointment.salon_id == setup["salon_id"]


def test_auto_register_customer_with_minimal_data(client, test_db):
    """
    Testa auto-cadastro com dados mínimos (sem email).

    Cliente pode se cadastrar apenas com nome e telefone.
    """

    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_salon_with_service_and_schedule(client, test_db)

    # ============================================
    # ARRANGE - Dados mínimos (sem email)
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["next_monday"]),
        "appointment_time": "14:00:00",
        "customer": {
            "name": "Carlos Oliveira",
            "phone": "(41) 98888-7777",
            # ← SEM email
        },
    }

    # ============================================
    # ACT - Fazer agendamento
    # ============================================
    response = client.post(f"/api/v1/public/salon/{setup['salon_slug']}/appointments", json=appointment_data)

    # ============================================
    # ASSERT - Deve criar normalmente
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED

    # ============================================
    # VERIFICAR NO BANCO: email deve ser None
    # ============================================
    from app.models import Customer

    customer = test_db.query(Customer).filter(Customer.phone == appointment_data["customer"]["phone"]).first()

    assert customer is not None
    assert customer.name == "Carlos Oliveira"
    assert customer.email is None  # ✅ Email opcional


def test_auto_register_customer_with_complete_data(client, test_db):
    """
    Testa auto-cadastro com todos os dados.

    Verifica que todos os campos são salvos corretamente.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_salon_with_service_and_schedule(client, test_db)

    # ============================================
    # ARRANGE - Dados completos
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["next_monday"]),
        "appointment_time": "16:00:00",
        "customer": {"name": "Ana Paula Silva", "phone": "(41) 99999-1111", "email": "ana.paula@email.com"},
    }

    # ============================================
    # ACT
    # ============================================
    response = client.post(f"/api/v1/public/salon/{setup['salon_slug']}/appointments", json=appointment_data)

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED

    from app.models import Customer

    customer = test_db.query(Customer).filter(Customer.phone == "(41) 99999-1111").first()

    assert customer is not None
    assert customer.name == "Ana Paula Silva"
    assert customer.phone == "(41) 99999-1111"
    assert customer.email == "ana.paula@email.com"
    assert customer.is_active is True
    assert customer.created_by_professional_id is None


# ============================================
# GRUPO 2: VERIFICAÇÃO DE CLIENTE EXISTENTE
# ============================================


def test_check_customer_exists_returns_true(client, test_db):
    """
    Testa endpoint de verificação quando cliente JÁ existe.

    Fluxo:
    1. Criar cliente via primeiro agendamento
    2. Verificar se cliente existe
    3. Deve retornar exists=True + dados do cliente
    """

    # ============================================
    # SETUP: Criar cliente via agendamento
    # ============================================
    setup = create_salon_with_service_and_schedule(client, test_db)

    # Criar primeiro agendamento (auto-cadastra cliente)
    first_appointment = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["next_monday"]),
        "appointment_time": "09:00:00",
        "customer": {"name": "Pedro Souza", "phone": "(41) 97777-6666", "email": "pedro@email.com"},
    }

    response1 = client.post(f"/api/v1/public/salon/{setup['salon_slug']}/appointments", json=first_appointment)
    assert response1.status_code == status.HTTP_201_CREATED

    # ============================================
    # ACT - Verificar se cliente existe
    # ============================================

    # 🔍 DEBUG
    logger.debug(f"\n🔍 Verificando cliente: (41) 97777-6666")

    check_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/check-customer", json={"phone": "(41) 97777-6666"}
    )

    logger.debug(f"🔍 Resposta check-customer: {check_response.json()}")

    # ============================================
    # ASSERT - Deve retornar exists=True
    # ============================================
    assert check_response.status_code == status.HTTP_200_OK

    check_data = check_response.json()
    assert check_data["exists"] is True
    assert check_data["customer"] is not None
    assert check_data["customer"]["name"] == "Pedro Souza"
    assert check_data["customer"]["phone"] == "(41) 97777-6666"
    assert check_data["customer"]["email"] == "pedro@email.com"


def test_check_customer_not_exists_returns_false(client, test_db):
    """
    Testa endpoint de verificação quando cliente NÃO existe.

    Deve retornar exists=False.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_salon_with_service_and_schedule(client, test_db)

    # ============================================
    # ACT - Verificar telefone que não existe
    # ============================================
    check_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/check-customer",
        json={"phone": "(41) 95555-4444"},  # ← Telefone novo
    )

    # ============================================
    # ASSERT - Deve retornar exists=False
    # ============================================
    assert check_response.status_code == status.HTTP_200_OK

    check_data = check_response.json()
    assert check_data["exists"] is False
    assert check_data["customer"] is None


# ============================================
# GRUPO 3: PREVENÇÃO DE DUPLICIDADE
# ============================================


def test_reuse_existing_customer_on_new_appointment(client, test_db):
    """
    Testa que sistema reutiliza cliente existente em vez de criar duplicata.

    Fluxo:
    1. Criar primeiro agendamento (auto-cadastra cliente)
    2. Criar segundo agendamento com MESMO telefone
    3. Verificar que NÃO criou novo cliente
    4. Verificar que há 2 agendamentos para 1 cliente
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_salon_with_service_and_schedule(client, test_db)

    # ============================================
    # ACT 1: Primeiro agendamento
    # ============================================
    first_appointment = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["next_monday"]),
        "appointment_time": "10:00:00",
        "customer": {"name": "Roberto Lima", "phone": "(41) 96666-5555", "email": "roberto@email.com"},
    }

    response1 = client.post(f"/api/v1/public/salon/{setup['salon_slug']}/appointments", json=first_appointment)
    assert response1.status_code == status.HTTP_201_CREATED
    customer_id_1 = response1.json()["customer"]["id"]

    # ============================================
    # ACT 2: Segundo agendamento (mesmo telefone)
    # ============================================
    second_appointment = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["next_monday"]),
        "appointment_time": "15:00:00",
        "customer": {
            "name": "Roberto Lima",  # Mesmo cliente
            "phone": "(41) 96666-5555",  # ← MESMO TELEFONE!
            "email": "roberto@email.com",
        },
    }

    response2 = client.post(f"/api/v1/public/salon/{setup['salon_slug']}/appointments", json=second_appointment)
    assert response2.status_code == status.HTTP_201_CREATED
    customer_id_2 = response2.json()["customer"]["id"]

    # ============================================
    # ASSERT: Mesmo ID de cliente
    # ============================================
    assert customer_id_1 == customer_id_2  # ✅ Reutilizou cliente!

    # ============================================
    # VERIFICAR NO BANCO: 1 cliente, 2 agendamentos
    # ============================================
    from app.models import Customer, Appointment

    # Deve haver apenas 1 cliente com este telefone
    customers = (
        test_db.query(Customer)
        .filter(Customer.phone == "(41) 96666-5555", Customer.salon_id == setup["salon_id"])
        .all()
    )

    assert len(customers) == 1  # ✅ Apenas 1 cliente

    # Deve haver 2 agendamentos para este cliente
    appointments = test_db.query(Appointment).filter(Appointment.customer_id == customer_id_1).all()

    assert len(appointments) == 2  # ✅ 2 agendamentos


# ============================================
# GRUPO 4: VALIDAÇÕES DE TELEFONE
# ============================================


def test_customer_phone_validation(client, test_db):
    """
    Testa validação de formato de telefone.

    Telefone deve estar no formato (XX) XXXXX-XXXX ou (XX) XXXX-XXXX.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_salon_with_service_and_schedule(client, test_db)

    # ============================================
    # ACT & ASSERT: Telefone sem formatação
    # ============================================
    invalid_appointment_1 = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["next_monday"]),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Teste Cliente",
            "phone": "41988887777",  # ← SEM formatação
        },
    }

    response1 = client.post(f"/api/v1/public/salon/{setup['salon_slug']}/appointments", json=invalid_appointment_1)
    assert response1.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    # ============================================
    # ACT & ASSERT: Telefone com formato errado
    # ============================================
    invalid_appointment_2 = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["next_monday"]),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Teste Cliente",
            "phone": "41-98888-7777",  # ← Formato errado
        },
    }

    response2 = client.post(f"/api/v1/public/salon/{setup['salon_slug']}/appointments", json=invalid_appointment_2)
    assert response2.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


# ============================================
# GRUPO 5: ISOLAMENTO ENTRE SALÕES
# ============================================


def test_same_phone_different_salons(client, test_db):
    """
    Testa que MESMO telefone pode existir em salões diferentes.

    Constraint é (phone + salon_id), não phone global.

    Fluxo:
    1. Criar Salão A e agendamento com telefone X
    2. Criar Salão B e agendamento com MESMO telefone X
    3. Verificar que foram criados 2 clientes diferentes
    4. Validar isolamento de dados
    """

    # ============================================
    # SETUP: Criar Salão A
    # ============================================
    setup_a = create_salon_with_service_and_schedule(client, test_db)

    # ============================================
    # SETUP: Criar Salão B (novo salão)
    # ============================================
    # Registrar segundo salão
    register_b = {
        "email": "donob@salaob.com",
        "name": "Dono B",
        "password": "senha12345678",
        "salon_name": "Salão B Ltda",
        "salon_address": "Rua B, 456",
        "salon_phone": "(41) 98888-8888",
    }

    register_response_b = client.post("/api/v1/auth/register", json=register_b)
    assert register_response_b.status_code == status.HTTP_201_CREATED

    salon_b_id = register_response_b.json()["user"]["salon_id"]

    # Login no salão B
    login_b = client.post("/api/v1/auth/login", json={"email": "donob@salaob.com", "password": "senha12345678"})
    token_b = login_b.cookies["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Buscar slug do salão B
    salon_b_response = client.get("/api/v1/salons/my-salon", headers=headers_b)
    salon_b_slug = salon_b_response.json()["slug"]

    # Criar serviço no salão B
    service_b_response = client.post(
        "/api/v1/services",
        json={"name": "Corte Feminino", "description": "Corte feminino", "price": "80.00", "duration_minutes": 60},
        headers=headers_b,
    )
    service_b_id = service_b_response.json()["id"]
    professional_b_id = register_response_b.json()["user"]["id"]

    # Associar profissional B ao serviço B (direto no banco)
    from app.models import ProfessionalService

    prof_service_link_b = ProfessionalService(professional_id=professional_b_id, service_id=service_b_id)
    test_db.add(prof_service_link_b)
    test_db.commit()

    # Criar horário no salão B
    client.post(
        "/api/v1/work-schedules",
        json={"day_of_week": 0, "start_time": "08:00:00", "end_time": "18:00:00", "is_available": True},
        headers=headers_b,
    )

    # ============================================
    # ACT: Criar agendamento no Salão A
    # ============================================
    appointment_a = {
        "service_id": setup_a["service_id"],
        "appointment_date": str(setup_a["next_monday"]),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Multi-Salão",
            "phone": "(41) 94444-3333",  # ← Mesmo telefone
            "email": "multisalao@email.com",
        },
    }

    response_a = client.post(f"/api/v1/public/salon/{setup_a['salon_slug']}/appointments", json=appointment_a)
    assert response_a.status_code == status.HTTP_201_CREATED
    customer_a_id = response_a.json()["customer"]["id"]

    # ============================================
    # ACT: Criar agendamento no Salão B (MESMO telefone)
    # ============================================
    appointment_b = {
        "service_id": service_b_id,
        "appointment_date": str(setup_a["next_monday"]),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Multi-Salão",
            "phone": "(41) 94444-3333",  # ← MESMO telefone!
            "email": "multisalao@email.com",
        },
    }

    response_b = client.post(f"/api/v1/public/salon/{salon_b_slug}/appointments", json=appointment_b)
    assert response_b.status_code == status.HTTP_201_CREATED
    customer_b_id = response_b.json()["customer"]["id"]

    # ============================================
    # ASSERT: IDs diferentes (clientes diferentes)
    # ============================================
    assert customer_a_id != customer_b_id  # ✅ Clientes diferentes!

    # ============================================
    # VERIFICAR NO BANCO: 2 clientes com mesmo telefone
    # ============================================
    from app.models import Customer

    customers = test_db.query(Customer).filter(Customer.phone == "(41) 94444-3333").all()

    assert len(customers) == 2  # ✅ 2 clientes

    # Verificar salões corretos
    salon_ids = [c.salon_id for c in customers]
    assert setup_a["salon_id"] in salon_ids
    assert salon_b_id in salon_ids

    # Verificar que cada cliente pertence ao salão correto
    customer_a = test_db.query(Customer).filter(Customer.id == customer_a_id).first()
    customer_b = test_db.query(Customer).filter(Customer.id == customer_b_id).first()

    assert customer_a.salon_id == setup_a["salon_id"]
    assert customer_b.salon_id == salon_b_id


# ============================================
# GRUPO 6: CRUD VIA ENDPOINTS AUTENTICADOS
# ============================================


def _setup_auth(client):
    """Helper: registra salão, faz login, retorna headers + IDs."""
    import uuid

    uid = str(uuid.uuid4())[:8]
    email = f"owner-{uid}@test.com"
    phone_digits = str(abs(hash(uid)))[:4].zfill(4)

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "name": "Owner Test",
            "password": "senha12345678",
            "salon_name": f"Salão {uid}",
            "salon_address": "Rua Teste, 1",
            "salon_phone": f"(41) 99999-{phone_digits}",
        },
    )
    assert reg.status_code == status.HTTP_201_CREATED

    login = client.post("/api/v1/auth/login", json={"email": email, "password": "senha12345678"})
    token = login.cookies["access_token"]
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "salon_id": reg.json()["user"]["salon_id"],
        "professional_id": reg.json()["user"]["id"],
    }


def test_create_customer_via_endpoint(client, test_db):
    """POST /customers - happy path"""
    auth = _setup_auth(client)
    resp = client.post(
        "/api/v1/customers/", json={"name": "Maria Silva", "phone": "(41) 98765-4321"}, headers=auth["headers"]
    )

    assert resp.status_code == status.HTTP_201_CREATED
    data = resp.json()
    assert data["name"] == "Maria Silva"
    assert data["phone"] == "(41) 98765-4321"
    assert data["is_active"] is True
    assert data["salon_id"] == auth["salon_id"]


def test_create_customer_duplicate_phone(client, test_db):
    """POST /customers com telefone duplicado deve retornar 409."""
    auth = _setup_auth(client)
    payload = {"name": "Maria", "phone": "(41) 98765-4321"}

    resp1 = client.post("/api/v1/customers/", json=payload, headers=auth["headers"])
    assert resp1.status_code == status.HTTP_201_CREATED

    resp2 = client.post("/api/v1/customers/", json=payload, headers=auth["headers"])
    assert resp2.status_code == status.HTTP_409_CONFLICT


def test_list_customers(client, test_db):
    """GET /customers - lista apenas ativos com formato paginado."""
    auth = _setup_auth(client)
    h = auth["headers"]

    client.post("/api/v1/customers/", json={"name": "Ana", "phone": "(41) 91111-1111"}, headers=h)
    client.post("/api/v1/customers/", json={"name": "Bia", "phone": "(41) 92222-2222"}, headers=h)

    resp = client.get("/api/v1/customers/", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert "data" in data
    assert "metadata" in data
    assert len(data["data"]) == 2
    assert data["metadata"]["total"] == 2


def test_list_customers_include_inactive(client, test_db):
    """GET /customers?include_inactive=true."""
    auth = _setup_auth(client)
    h = auth["headers"]

    r = client.post("/api/v1/customers/", json={"name": "Active", "phone": "(41) 91111-1111"}, headers=h)
    cid = r.json()["id"]
    client.post("/api/v1/customers/", json={"name": "Will Deact", "phone": "(41) 92222-2222"}, headers=h)

    # Desativar segundo
    resp_list = client.get("/api/v1/customers/", headers=h)
    second_id = [c for c in resp_list.json()["data"] if c["name"] == "Will Deact"][0]["id"]
    client.patch(f"/api/v1/customers/{second_id}/deactivate", headers=h)

    # Sem filtro: apenas ativos
    resp_active = client.get("/api/v1/customers/", headers=h)
    assert len(resp_active.json()["data"]) == 1

    # Com filtro: todos
    resp_all = client.get("/api/v1/customers/?include_inactive=true", headers=h)
    assert len(resp_all.json()["data"]) == 2


def test_get_customer_by_id(client, test_db):
    """GET /customers/{id} - 200."""
    auth = _setup_auth(client)
    h = auth["headers"]
    r = client.post("/api/v1/customers/", json={"name": "João", "phone": "(41) 91111-1111"}, headers=h)
    cid = r.json()["id"]

    resp = client.get(f"/api/v1/customers/{cid}", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["id"] == cid


def test_get_customer_not_found(client, test_db):
    """GET /customers/99999 - 404."""
    auth = _setup_auth(client)
    resp = client.get("/api/v1/customers/99999", headers=auth["headers"])
    assert resp.status_code == status.HTTP_404_NOT_FOUND


def test_get_customer_details(client, test_db):
    """GET /customers/{id}/details - com relationships."""
    auth = _setup_auth(client)
    h = auth["headers"]
    r = client.post("/api/v1/customers/", json={"name": "Detail Test", "phone": "(41) 91111-1111"}, headers=h)
    cid = r.json()["id"]

    resp = client.get(f"/api/v1/customers/{cid}/details", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    assert "salon" in resp.json()


def test_update_customer(client, test_db):
    """PUT /customers/{id} - 200."""
    auth = _setup_auth(client)
    h = auth["headers"]
    r = client.post("/api/v1/customers/", json={"name": "Old Name", "phone": "(41) 91111-1111"}, headers=h)
    cid = r.json()["id"]

    resp = client.put(f"/api/v1/customers/{cid}", json={"name": "New Name"}, headers=h)
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["name"] == "New Name"


def test_update_customer_not_found(client, test_db):
    """PUT /customers/99999 - 404."""
    auth = _setup_auth(client)
    resp = client.put("/api/v1/customers/99999", json={"name": "Xpto"}, headers=auth["headers"])
    assert resp.status_code == status.HTTP_404_NOT_FOUND


def test_deactivate_customer(client, test_db):
    """PATCH /customers/{id}/deactivate - 200."""
    auth = _setup_auth(client)
    h = auth["headers"]
    r = client.post("/api/v1/customers/", json={"name": "To Deact", "phone": "(41) 91111-1111"}, headers=h)
    cid = r.json()["id"]

    resp = client.patch(f"/api/v1/customers/{cid}/deactivate", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["is_active"] is False


def test_reactivate_customer(client, test_db):
    """PATCH /customers/{id}/reactivate - 200."""
    auth = _setup_auth(client)
    h = auth["headers"]
    r = client.post("/api/v1/customers/", json={"name": "To React", "phone": "(41) 91111-1111"}, headers=h)
    cid = r.json()["id"]

    client.patch(f"/api/v1/customers/{cid}/deactivate", headers=h)
    resp = client.patch(f"/api/v1/customers/{cid}/reactivate", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["is_active"] is True


def test_get_customer_by_phone(client, test_db):
    """GET /customers/phone/{phone} - 200."""
    auth = _setup_auth(client)
    h = auth["headers"]
    client.post("/api/v1/customers/", json={"name": "Phone Test", "phone": "(41) 91234-5678"}, headers=h)

    resp = client.get("/api/v1/customers/phone/(41) 91234-5678", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["phone"] == "(41) 91234-5678"


def test_get_customer_by_phone_not_found(client, test_db):
    """GET /customers/phone/{phone} - 404."""
    auth = _setup_auth(client)
    resp = client.get("/api/v1/customers/phone/(41) 90000-0000", headers=auth["headers"])
    assert resp.status_code == status.HTTP_404_NOT_FOUND


# ============================================
# TESTES DE PAGINAÇÃO
# ============================================


def test_list_customers_paginated_response_format(client, test_db):
    """GET /customers retorna formato paginado { data, metadata }."""
    auth = _setup_auth(client)
    h = auth["headers"]

    resp = client.get("/api/v1/customers/", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()

    assert "data" in data
    assert "metadata" in data
    meta = data["metadata"]
    assert meta["page"] == 1
    assert meta["page_size"] == 20
    assert "total" in meta
    assert "total_pages" in meta


def test_list_customers_page_size_max_validation(client, test_db):
    """GET /customers?page_size=101 retorna 422."""
    auth = _setup_auth(client)
    resp = client.get("/api/v1/customers/?page_size=101", headers=auth["headers"])
    assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_list_customers_pagination_pages(client, test_db):
    """Paginação funcional: page 1 e page 2 retornam dados diferentes."""
    auth = _setup_auth(client)
    h = auth["headers"]

    # Criar 3 clientes
    for i in range(3):
        client.post("/api/v1/customers/", json={"name": f"Pag Test {i}", "phone": f"(41) 98000-{i:04d}"}, headers=h)

    # Página 1 com page_size=2
    resp1 = client.get("/api/v1/customers/?page=1&page_size=2", headers=h)
    data1 = resp1.json()
    assert len(data1["data"]) == 2
    assert data1["metadata"]["total"] == 3
    assert data1["metadata"]["total_pages"] == 2

    # Página 2 com page_size=2
    resp2 = client.get("/api/v1/customers/?page=2&page_size=2", headers=h)
    data2 = resp2.json()
    assert len(data2["data"]) == 1

    # IDs devem ser diferentes
    ids1 = {c["id"] for c in data1["data"]}
    ids2 = {c["id"] for c in data2["data"]}
    assert ids1.isdisjoint(ids2)


# ============================================
# TESTES DE BUSCA (SEARCH)
# ============================================


def test_search_customers_by_name(client, test_db):
    """GET /customers/?search=silva retorna clientes cujo nome contém 'silva' (case-insensitive)."""
    auth = _setup_auth(client)
    h = auth["headers"]

    client.post("/api/v1/customers/", json={"name": "João Silva", "phone": "(41) 91111-1111"}, headers=h)
    client.post("/api/v1/customers/", json={"name": "Maria Santos", "phone": "(41) 92222-2222"}, headers=h)
    client.post("/api/v1/customers/", json={"name": "Ana Silva Souza", "phone": "(41) 93333-3333"}, headers=h)

    resp = client.get("/api/v1/customers/?search=silva", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert data["metadata"]["total"] == 2
    assert len(data["data"]) == 2
    names = {c["name"] for c in data["data"]}
    assert names == {"João Silva", "Ana Silva Souza"}


def test_search_customers_by_phone(client, test_db):
    """GET /customers/?search=91111 retorna clientes cujo telefone contém '91111'."""
    auth = _setup_auth(client)
    h = auth["headers"]

    client.post("/api/v1/customers/", json={"name": "Cliente A", "phone": "(41) 91111-1111"}, headers=h)
    client.post("/api/v1/customers/", json={"name": "Cliente B", "phone": "(41) 92222-2222"}, headers=h)

    resp = client.get("/api/v1/customers/?search=91111", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert data["metadata"]["total"] == 1
    assert data["data"][0]["name"] == "Cliente A"


def test_search_customers_by_email(client, test_db):
    """GET /customers/?search=joao@ retorna clientes cujo email contém 'joao@'."""
    auth = _setup_auth(client)
    h = auth["headers"]

    client.post(
        "/api/v1/customers/", json={"name": "João", "phone": "(41) 91111-1111", "email": "joao@email.com"}, headers=h
    )
    client.post(
        "/api/v1/customers/", json={"name": "Maria", "phone": "(41) 92222-2222", "email": "maria@email.com"}, headers=h
    )

    resp = client.get("/api/v1/customers/?search=joao@", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert data["metadata"]["total"] == 1
    assert data["data"][0]["name"] == "João"


def test_search_customers_case_insensitive(client, test_db):
    """Busca deve ser case-insensitive."""
    auth = _setup_auth(client)
    h = auth["headers"]

    client.post("/api/v1/customers/", json={"name": "João SILVA", "phone": "(41) 91111-1111"}, headers=h)

    resp = client.get("/api/v1/customers/?search=silva", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["metadata"]["total"] == 1

    resp2 = client.get("/api/v1/customers/?search=SILVA", headers=h)
    assert resp2.status_code == status.HTTP_200_OK
    assert resp2.json()["metadata"]["total"] == 1


def test_search_customers_with_include_inactive(client, test_db):
    """Busca funciona combinada com include_inactive."""
    auth = _setup_auth(client)
    h = auth["headers"]

    client.post("/api/v1/customers/", json={"name": "Silva Ativo", "phone": "(41) 91111-1111"}, headers=h)
    r2 = client.post("/api/v1/customers/", json={"name": "Silva Inativo", "phone": "(41) 92222-2222"}, headers=h)
    cid = r2.json()["id"]
    client.patch(f"/api/v1/customers/{cid}/deactivate", headers=h)

    # Sem include_inactive: apenas ativos
    resp = client.get("/api/v1/customers/?search=silva", headers=h)
    assert resp.json()["metadata"]["total"] == 1
    assert resp.json()["data"][0]["name"] == "Silva Ativo"

    # Com include_inactive: todos
    resp2 = client.get("/api/v1/customers/?search=silva&include_inactive=true", headers=h)
    assert resp2.json()["metadata"]["total"] == 2


def test_search_customers_with_pagination(client, test_db):
    """Busca funciona com paginação e metadata.total reflete contagem filtrada."""
    auth = _setup_auth(client)
    h = auth["headers"]

    for i in range(5):
        client.post("/api/v1/customers/", json={"name": f"Silva {i}", "phone": f"(41) 9{i:04d}-0000"}, headers=h)
    client.post("/api/v1/customers/", json={"name": "Outro Nome", "phone": "(41) 99999-9999"}, headers=h)

    resp = client.get("/api/v1/customers/?search=silva&page=1&page_size=2", headers=h)
    data = resp.json()
    assert data["metadata"]["total"] == 5
    assert data["metadata"]["total_pages"] == 3
    assert len(data["data"]) == 2


def test_search_customers_no_results(client, test_db):
    """Busca sem resultados retorna lista vazia com total 0."""
    auth = _setup_auth(client)
    h = auth["headers"]

    client.post("/api/v1/customers/", json={"name": "João", "phone": "(41) 91111-1111"}, headers=h)

    resp = client.get("/api/v1/customers/?search=inexistente", headers=h)
    data = resp.json()
    assert data["metadata"]["total"] == 0
    assert len(data["data"]) == 0


def test_search_customers_without_search_param(client, test_db):
    """Sem parâmetro search, comportamento permanece inalterado."""
    auth = _setup_auth(client)
    h = auth["headers"]

    client.post("/api/v1/customers/", json={"name": "João", "phone": "(41) 91111-1111"}, headers=h)
    client.post("/api/v1/customers/", json={"name": "Maria", "phone": "(41) 92222-2222"}, headers=h)

    resp = client.get("/api/v1/customers/", headers=h)
    assert resp.json()["metadata"]["total"] == 2
    assert len(resp.json()["data"]) == 2
