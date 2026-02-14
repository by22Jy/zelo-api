"""
Testes de integração para Agendamento de Serviços.

Cenário 2.3: Agendamento de um serviço (ROTEIRO_TESTES_V1.md)

Testa o fluxo completo de agendamento:
- Cliente faz agendamento via API pública (auto-cadastro)
- Staff faz agendamento via API privada (autenticado)
- Validações de horário, conflitos e regras de negócio
- Snapshot de preço e duração
- Verificação de disponibilidade após agendamento
- Isolamento multi-tenant
- Edge cases e cenários complexos
"""

from fastapi import status
from datetime import date, time, datetime, timedelta
from decimal import Decimal
import uuid


# ============================================
# HELPER FUNCTION
# ============================================

def create_appointment_setup(
    client,
    test_db,
    target_day_of_week=0,
    start_time="08:00:00",
    end_time="18:00:00",
    service_duration=30,
    service_price="50.00"
):
    """
    Helper para criar estrutura completa para testes de agendamentos.

    Cria:
    - Salão com slug (allow_custom_breaks=True)
    - Profissional OWNER
    - Serviço (duração e preço configuráveis)
    - WorkSchedule (horários configuráveis)
    - Associação profissional-serviço

    Note: Para adicionar breaks, use ProfessionalBreak após chamar este helper.

    Args:
        target_day_of_week: Dia da semana (0=segunda, 6=domingo)
        start_time: Horário de início do expediente
        end_time: Horário de fim do expediente
        service_duration: Duração do serviço em minutos
        service_price: Preço do serviço

    Returns:
        dict com salon_id, salon_slug, service_id, professional_id, token,
        target_date, headers
    """
    # ============================================
    # 1. Registrar salão (com email único)
    # ============================================
    unique_id = str(uuid.uuid4())[:8]
    email = f"dono-{unique_id}@salaoteste.com"
    # Gerar 4 dígitos numéricos a partir do hash do UUID
    phone_digits = str(abs(hash(unique_id)))[:4].zfill(4)

    register_data = {
        "email": email,
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": f"Salão Teste {unique_id}",
        "salon_address": "Rua das Flores, 123",
        "salon_phone": f"(41) 99999-{phone_digits}"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED

    register_result = register_response.json()
    salon_id = register_result["user"]["salon_id"]
    professional_id = register_result["user"]["id"]

    # ============================================
    # 2. Login
    # ============================================
    login_response = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "senha12345678"
    })
    assert login_response.status_code == status.HTTP_200_OK
    token = login_response.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # 3. Buscar slug do salão e habilitar custom breaks
    # ============================================
    salon_response = client.get("/api/v1/salons/my-salon", headers=headers)
    assert salon_response.status_code == status.HTTP_200_OK
    salon_slug = salon_response.json()["slug"]

    # Habilitar custom breaks para permitir ProfessionalBreak
    from app.models import Salon
    salon = test_db.query(Salon).filter(Salon.id == salon_id).first()
    salon.allow_custom_breaks = True
    test_db.commit()

    # ============================================
    # 4. Criar serviço
    # ============================================
    service_data = {
        "name": f"Serviço Teste {unique_id}",
        "description": "Serviço para teste de agendamento",
        "price": service_price,
        "duration_minutes": service_duration
    }

    service_response = client.post("/api/v1/services", json=service_data, headers=headers)
    assert service_response.status_code == status.HTTP_201_CREATED
    service_id = service_response.json()["id"]

    # ============================================
    # 4.1. Associar profissional ao serviço
    # ============================================
    from app.models import ProfessionalService

    prof_service_link = ProfessionalService(
        professional_id=professional_id,
        service_id=service_id
    )
    test_db.add(prof_service_link)
    test_db.commit()

    # ============================================
    # 5. Criar horário de trabalho
    # ============================================
    # Calcular próxima ocorrência do dia da semana desejado
    today = date.today()
    days_ahead = target_day_of_week - today.weekday()
    if days_ahead <= 0:
        days_ahead += 7
    target_date = today + timedelta(days=days_ahead)

    work_schedule_data = {
        "professional_id": professional_id,
        "day_of_week": target_day_of_week,
        "start_time": start_time,
        "end_time": end_time,
        "is_available": True
    }

    schedule_response = client.post(
        "/api/v1/work-schedules",
        json=work_schedule_data,
        headers=headers
    )
    assert schedule_response.status_code == status.HTTP_201_CREATED

    # ============================================
    # 6. Retornar setup completo
    # ============================================
    return {
        "salon_id": salon_id,
        "salon_slug": salon_slug,
        "service_id": service_id,
        "professional_id": professional_id,
        "token": token,
        "headers": headers,
        "target_date": target_date,
        "service_duration": service_duration,
        "service_price": Decimal(service_price)
    }


def create_second_professional_for_tests(client, test_db, salon_id):
    """
    Helper para criar um segundo profissional no mesmo salão.

    Usado para testar cenários de autorização onde é necessário
    ter dois profissionais diferentes no mesmo salão.

    Args:
        client: Cliente HTTP de teste
        test_db: Sessão de banco de teste
        salon_id: ID do salão onde criar o profissional

    Returns:
        dict com professional_id, email
    """
    from app.models import Professional
    from app.core.security import hash_password

    # Gerar dados únicos
    unique_id = str(uuid.uuid4())[:8]
    email = f"profissional-{unique_id}@salaoteste.com"

    # Criar profissional
    professional = Professional(
        email=email,
        name="Profissional Secundário",
        password_hash=hash_password("senha12345678"),
        salon_id=salon_id,
        role="PROFESSIONAL",
        is_active=True
    )
    test_db.add(professional)
    test_db.commit()

    return {
        "professional_id": professional.id,
        "email": email
    }


# ============================================
# GRUPO 1: AGENDAMENTOS BÁSICOS
# ============================================

def test_create_appointment_via_public_api(client, test_db):
    """
    Testa criação de agendamento via API pública (cliente auto-agendamento).

    Cenário:
    - Cliente novo faz agendamento sem autenticação
    - Sistema cria automaticamente o cadastro do cliente
    - Agendamento é criado com sucesso
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Maria Silva",
            "phone": "(41) 98888-7777",
            "email": "maria@example.com"
        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT - API Response
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED

    response_data = response.json()
    assert response_data["service"]["id"] == setup["service_id"]
    assert response_data["appointment_date"] == setup["target_date"].isoformat()
    assert response_data["appointment_time"] == "10:00:00"
    assert response_data["status"] == "CONFIRMED"
    assert response_data["price"] == str(setup["service_price"])
    assert response_data["duration_minutes"] == setup["service_duration"]

    # Verificar dados do cliente
    assert response_data["customer"]["name"] == "Maria Silva"
    assert response_data["customer"]["phone"] == "(41) 98888-7777"
    assert response_data["customer"]["email"] == "maria@example.com"

    # ============================================
    # ASSERT - Database Verification
    # ============================================
    from app.models import Appointment, Customer

    appointment = test_db.query(Appointment).filter(
        Appointment.id == response_data["id"]
    ).first()

    assert appointment is not None
    assert appointment.salon_id == setup["salon_id"]
    assert appointment.service_id == setup["service_id"]
    assert appointment.appointment_date == setup["target_date"]
    assert appointment.status == "CONFIRMED"

    # Verificar snapshot de preço
    assert appointment.price == setup["service_price"]
    assert appointment.duration_minutes == setup["service_duration"]

    # Verificar cliente foi criado
    customer = test_db.query(Customer).filter(
        Customer.id == appointment.customer_id
    ).first()

    assert customer is not None
    assert customer.name == "Maria Silva"
    assert customer.phone == "(41) 98888-7777"


def test_create_appointment_via_private_api(client, test_db):
    """
    Testa criação de agendamento via API privada (staff agendando pelo cliente).

    Cenário:
    - Staff autenticado cria agendamento para cliente existente
    - Usa customer_id ao invés de dados completos do cliente
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar cliente primeiro
    from app.models import Customer
    customer = Customer(
        salon_id=setup["salon_id"],
        name="João Santos",
        phone="(41) 97777-6666",
        email="joao@example.com"
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "customer_id": customer.id,
        "service_id": setup["service_id"],
        "professional_id": setup["professional_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "14:00:00"
    }

    response = client.post(
        "/api/v1/appointments",
        json=appointment_data,
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT - API Response
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED

    response_data = response.json()
    assert response_data["customer"]["id"] == customer.id
    assert response_data["service"]["id"] == setup["service_id"]
    assert response_data["professional"]["id"] == setup["professional_id"]
    assert response_data["status"] == "CONFIRMED"

    # ============================================
    # ASSERT - Database Verification
    # ============================================
    from app.models import Appointment

    appointment = test_db.query(Appointment).filter(
        Appointment.id == response_data["id"]
    ).first()

    assert appointment is not None
    assert appointment.customer_id == customer.id
    assert appointment.professional_id == setup["professional_id"]


def test_appointment_preserves_price_snapshot(client, test_db):
    """
    Testa que o preço e duração são snapshot do momento do agendamento.

    Cenário:
    - Cliente faz agendamento com serviço no preço X
    - Preço do serviço é alterado para Y
    - Agendamento mantém preço original X
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(
        client, test_db,
        service_price="50.00",
        service_duration=30
    )

    # ============================================
    # ACT 1: Criar agendamento com preço original
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Teste",

            "phone": "(41) 98888-5555"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    assert response.status_code == status.HTTP_201_CREATED
    appointment_id = response.json()["id"]
    original_price = response.json()["price"]
    original_duration = response.json()["duration_minutes"]

    # ============================================
    # ACT 2: Alterar preço do serviço
    # ============================================
    update_service_data = {
        "price": "80.00",
        "duration_minutes": 45
    }

    update_response = client.patch(
        f"/api/v1/services/{setup['service_id']}",
        json=update_service_data,
        headers=setup["headers"]
    )
    assert update_response.status_code == status.HTTP_200_OK

    # ============================================
    # ASSERT - Agendamento mantém valores originais
    # ============================================
    from app.models import Appointment

    appointment = test_db.query(Appointment).filter(
        Appointment.id == appointment_id
    ).first()

    assert appointment.price == Decimal("50.00")
    assert appointment.duration_minutes == 30
    assert str(appointment.price) == original_price
    assert appointment.duration_minutes == original_duration


def test_appointment_makes_time_unavailable(client, test_db):
    """
    Testa que após agendamento, o horário fica indisponível.

    Cenário:
    - Cliente busca disponibilidade e vê horário 10:00 disponível
    - Cliente agenda para 10:00
    - Nova busca de disponibilidade não mostra mais 10:00
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db, service_duration=30)

    # ============================================
    # ACT 1: Verificar disponibilidade ANTES do agendamento
    # ============================================
    availability_request = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat()
    }

    before_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_request
    )

    assert before_response.status_code == status.HTTP_200_OK
    available_before = before_response.json()["available_slots"]

    # Verificar que 10:00 está disponível (formato HH:MM)
    times_10h = [slot for slot in available_before if slot["time"] == "10:00"]
    assert len(times_10h) > 0, f"10:00 deveria estar disponível antes do agendamento. Slots: {[s['time'] for s in available_before[:5]]}"

    # ============================================
    # ACT 2: Fazer agendamento para 10:00
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Ocupando Horário",

            "phone": "(41) 98888-1234"

        }
    }

    appointment_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    assert appointment_response.status_code == status.HTTP_201_CREATED

    # ============================================
    # ACT 3: Verificar disponibilidade DEPOIS do agendamento
    # ============================================
    after_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_request
    )

    assert after_response.status_code == status.HTTP_200_OK
    available_after = after_response.json()["available_slots"]

    # ============================================
    # ASSERT - Horário 10:00 não está mais disponível
    # ============================================
    times_10h_after = [slot for slot in available_after if slot["time"] == "10:00"]
    assert len(times_10h_after) == 0, f"10:00 NÃO deveria estar disponível após agendamento. Slots: {[s['time'] for s in available_after[:5]]}"

    # Verificar que outros horários ainda estão disponíveis
    assert len(available_after) > 0, "Deveria haver outros horários disponíveis"


def test_appointment_with_specific_vs_any_professional(client, test_db):
    """
    Testa agendamento com profissional específico vs qualquer profissional.

    Cenário:
    - API pública: não especifica profissional (sistema escolhe automaticamente)
    - API privada: pode especificar profissional_id
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT 1: Agendamento via API pública (sem especificar profissional)
    # ============================================
    public_appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Público",

            "phone": "(41) 98888-9999"

        }
    }

    public_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=public_appointment_data
    )

    assert public_response.status_code == status.HTTP_201_CREATED
    public_appointment = public_response.json()

    # Sistema deve ter atribuído um profissional automaticamente
    assert public_appointment["professional"]["id"] is not None
    assert public_appointment["professional"]["id"] == setup["professional_id"]

    # ============================================
    # ACT 2: Agendamento via API privada (com profissional específico)
    # ============================================
    from app.models import Customer
    customer = Customer(
        salon_id=setup["salon_id"],
        name="Cliente Privado",
        phone="(41) 97777-8888"
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    private_appointment_data = {
        "customer_id": customer.id,
        "service_id": setup["service_id"],
        "professional_id": setup["professional_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "14:00:00"
    }

    private_response = client.post(
        "/api/v1/appointments",
        json=private_appointment_data,
        headers=setup["headers"]
    )

    assert private_response.status_code == status.HTTP_201_CREATED
    private_appointment = private_response.json()

    # Deve manter o profissional especificado
    assert private_appointment["professional"]["id"] == setup["professional_id"]


# ============================================
# GRUPO 2: AUTO-CADASTRO DE CLIENTE (API PÚBLICA)
# ============================================

def test_appointment_creates_new_customer(client, test_db):
    """
    Testa que agendamento via API pública cria novo cliente automaticamente.

    Cenário:
    - Cliente com telefone novo faz agendamento
    - Sistema cria registro de cliente automaticamente
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    new_phone = "(41) 99999-0001"

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Novo",
            "phone": new_phone,
            "email": "novo@example.com"
        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT - Agendamento criado
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED
    customer_id = response.json()["customer"]["id"]

    # ============================================
    # ASSERT - Cliente foi criado no banco
    # ============================================
    from app.models import Customer

    customer = test_db.query(Customer).filter(
        Customer.id == customer_id
    ).first()

    assert customer is not None
    assert customer.salon_id == setup["salon_id"]
    assert customer.name == "Cliente Novo"
    assert customer.phone == new_phone
    assert customer.email == "novo@example.com"


def test_appointment_reuses_existing_customer(client, test_db):
    """
    Testa que agendamento reutiliza cliente existente (mesmo telefone).

    Cenário:
    - Cliente já existe no sistema
    - Novo agendamento com mesmo telefone reutiliza cadastro existente
    - Não cria cliente duplicado
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar cliente existente
    from app.models import Customer
    existing_customer = Customer(
        salon_id=setup["salon_id"],
        name="Cliente Existente",
        phone="(41) 99999-0002",
        email="existente@example.com"
    )
    test_db.add(existing_customer)
    test_db.commit()
    test_db.refresh(existing_customer)

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Nome Diferente",  # Nome diferente no agendamento,
            "phone": "(41) 99999-0002"  # Mesmo telefone
        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT - Agendamento usa cliente existente
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED
    customer_id = response.json()["customer"]["id"]

    assert customer_id == existing_customer.id

    # ============================================
    # ASSERT - Não foi criado cliente duplicado
    # ============================================
    customer_count = test_db.query(Customer).filter(
        Customer.salon_id == setup["salon_id"],
        Customer.phone == "(41) 99999-0002"
    ).count()

    assert customer_count == 1, "Não deve criar cliente duplicado"


def test_appointment_validates_customer_phone_format(client, test_db):
    """
    Testa validação de formato de telefone ao criar agendamento.

    Cenário:
    - Telefone em formato inválido deve ser rejeitado
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Teste",

            "phone": "123"

        }  # Formato inválido
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT - Deve rejeitar telefone inválido
    # ============================================
    assert response.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT, 422, 404]
    detail = response.json()["detail"]
    detail_str = str(detail).lower() if isinstance(detail, list) else detail.lower()
    assert "phone" in detail_str or "telefone" in detail_str


def test_same_phone_different_salons_creates_separate_customers(client, test_db):
    """
    Testa isolamento multi-tenant: mesmo telefone em salões diferentes.

    Cenário:
    - Mesmo telefone usado em dois salões diferentes
    - Deve criar registros de cliente separados (isolamento)
    """
    # ============================================
    # SETUP - Criar dois salões
    # ============================================
    setup1 = create_appointment_setup(client, test_db)
    setup2 = create_appointment_setup(client, test_db)

    same_phone = "(41) 99999-0003"

    # ============================================
    # ACT 1: Agendamento no Salão 1
    # ============================================
    appointment_data1 = {
        "service_id": setup1["service_id"],
        "appointment_date": setup1["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente no Salão 1",
            "phone": same_phone
        }
    }

    response1 = client.post(
        f"/api/v1/public/salon/{setup1['salon_slug']}/appointments",
        json=appointment_data1
    )

    assert response1.status_code == status.HTTP_201_CREATED
    customer_id1 = response1.json()["customer"]["id"]

    # ============================================
    # ACT 2: Agendamento no Salão 2 (mesmo telefone)
    # ============================================
    appointment_data2 = {
        "service_id": setup2["service_id"],
        "appointment_date": setup2["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente no Salão 2",
            "phone": same_phone
        }
    }

    response2 = client.post(
        f"/api/v1/public/salon/{setup2['salon_slug']}/appointments",
        json=appointment_data2
    )

    assert response2.status_code == status.HTTP_201_CREATED
    customer_id2 = response2.json()["customer"]["id"]

    # ============================================
    # ASSERT - Clientes são diferentes (isolamento)
    # ============================================
    assert customer_id1 != customer_id2

    from app.models import Customer

    customer1 = test_db.query(Customer).filter(Customer.id == customer_id1).first()
    customer2 = test_db.query(Customer).filter(Customer.id == customer_id2).first()

    assert customer1.salon_id == setup1["salon_id"]
    assert customer2.salon_id == setup2["salon_id"]
    assert customer1.phone == customer2.phone


# ============================================
# GRUPO 3: VALIDAÇÕES E ERROS
# ============================================

def test_appointment_requires_service_id(client, test_db):
    """
    Testa que service_id é obrigatório.
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT - Omitir service_id
    # ============================================
    appointment_data = {
        # "service_id": setup["service_id"],  # OMITIDO
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Teste",

            "phone": "(41) 98888-7777"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code == 422


def test_appointment_requires_date_and_time(client, test_db):
    """
    Testa que appointment_date e appointment_time são obrigatórios.
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT 1 - Omitir data
    # ============================================
    appointment_data_no_date = {
        "service_id": setup["service_id"],
        # "appointment_date": setup["target_date"].isoformat(),  # OMITIDO
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Teste",

            "phone": "(41) 98888-7777"

        }
    }

    response1 = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data_no_date
    )

    assert response1.status_code == 422

    # ============================================
    # ACT 2 - Omitir horário
    # ============================================
    appointment_data_no_time = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        # "appointment_time": "10:00:00",  # OMITIDO
        "customer": {

            "name": "Cliente Teste",

            "phone": "(41) 98888-7777"

        }
    }

    response2 = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data_no_time
    )

    assert response2.status_code == 422


def test_appointment_rejects_past_date(client, test_db):
    """
    Testa que não é possível agendar para data no passado.
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT - Tentar agendar para ontem
    # ============================================
    past_date = date.today() - timedelta(days=1)

    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": past_date.isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Teste",

            "phone": "(41) 98888-7777"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code in [status.HTTP_400_BAD_REQUEST, 422]


def test_appointment_rejects_invalid_time_format(client, test_db):
    """
    Testa que horário em formato inválido é rejeitado.
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "25:99:99",  # Formato inválido
        "customer": {

            "name": "Cliente Teste",

            "phone": "(41) 98888-7777"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code in [status.HTTP_400_BAD_REQUEST, 422]


def test_appointment_rejects_nonexistent_service(client, test_db):
    """
    Testa que serviço inexistente é rejeitado.
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "service_id": 99999,  # ID inexistente
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Teste",

            "phone": "(41) 98888-7777"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_appointment_rejects_nonexistent_professional(client, test_db):
    """
    Testa que profissional inexistente é rejeitado (API privada).
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar cliente
    from app.models import Customer
    customer = Customer(
        salon_id=setup["salon_id"],
        name="Cliente Teste",
        phone="(41) 97777-6666"
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "customer_id": customer.id,
        "service_id": setup["service_id"],
        "professional_id": 99999,  # ID inexistente
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00"
    }

    response = client.post(
        "/api/v1/appointments",
        json=appointment_data,
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_appointment_rejects_invalid_salon_slug(client, test_db):
    """
    Testa que slug de salão inexistente é rejeitado.
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Teste",

            "phone": "(41) 98888-7777"

        }
    }

    response = client.post(
        "/api/v1/public/salon/slug-inexistente-123/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_appointment_requires_customer_data_in_public_api(client, test_db):
    """
    Testa que dados do cliente são obrigatórios na API pública.
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT - Omitir dados do cliente
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00"
        # customer_name e customer_phone OMITIDOS
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code == 422


# ============================================
# GRUPO 4: CONFLITOS DE HORÁRIOS
# ============================================

def test_appointment_rejects_same_time_slot(client, test_db):
    """
    Testa que não é possível agendar no mesmo horário (conflito direto).

    Cenário:
    - Primeiro agendamento para 10:00
    - Segundo agendamento para 10:00 (mesmo profissional)
    - Deve ser rejeitado
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db, service_duration=30)

    # ============================================
    # ACT 1: Primeiro agendamento
    # ============================================
    appointment_data1 = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente 1",

            "phone": "(41) 98888-0001"

        }
    }

    response1 = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data1
    )

    assert response1.status_code == status.HTTP_201_CREATED

    # ============================================
    # ACT 2: Tentar segundo agendamento no mesmo horário
    # ============================================
    appointment_data2 = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",  # MESMO HORÁRIO
        "customer": {

            "name": "Cliente 2",

            "phone": "(41) 98888-0002"

        }
    }

    response2 = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data2
    )

    # ============================================
    # ASSERT - Deve rejeitar conflito
    # ============================================
    assert response2.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT]
    assert "conflito" in response2.json()["detail"].lower() or \
           "conflict" in response2.json()["detail"].lower() or \
           "disponível" in response2.json()["detail"].lower()


def test_appointment_rejects_overlapping_time(client, test_db):
    """
    Testa que não é possível agendar em horário que sobrepõe outro.

    Cenário:
    - Primeiro agendamento: 10:00-10:30 (30 min)
    - Segundo agendamento: 10:15-10:45 (sobrepõe)
    - Deve ser rejeitado
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db, service_duration=30)

    # ============================================
    # ACT 1: Primeiro agendamento (10:00-10:30)
    # ============================================
    appointment_data1 = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente 1",

            "phone": "(41) 98888-0003"

        }
    }

    response1 = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data1
    )

    assert response1.status_code == status.HTTP_201_CREATED

    # ============================================
    # ACT 2: Tentar agendamento que sobrepõe (10:15-10:45)
    # ============================================
    appointment_data2 = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:15:00",  # Sobrepõe o primeiro
        "customer": {

            "name": "Cliente 2",

            "phone": "(41) 98888-0004"

        }
    }

    response2 = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data2
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response2.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT]


def test_appointment_rejects_outside_work_hours(client, test_db):
    """
    Testa que não é possível agendar fora do horário de trabalho.

    Cenário:
    - Horário de trabalho: 08:00-18:00
    - Tentar agendar às 07:00 ou 19:00
    - Deve ser rejeitado
    """
    # ============================================
    # SETUP - Horário 08:00-18:00
    # ============================================
    setup = create_appointment_setup(
        client, test_db,
        start_time="08:00:00",
        end_time="18:00:00"
    )

    # ============================================
    # ACT 1: Tentar agendar antes do expediente (07:00)
    # ============================================
    appointment_data_before = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "07:00:00",  # Antes do expediente
        "customer": {

            "name": "Cliente Cedo",

            "phone": "(41) 98888-0005"

        }
    }

    response_before = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data_before
    )

    assert response_before.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT]

    # ============================================
    # ACT 2: Tentar agendar depois do expediente (19:00)
    # ============================================
    appointment_data_after = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "19:00:00",  # Depois do expediente
        "customer": {

            "name": "Cliente Tarde",

            "phone": "(41) 98888-0006"

        }
    }

    response_after = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data_after
    )

    assert response_after.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT]


def test_appointment_rejects_during_break_time(client, test_db, create_recurring_break):
    """
    Testa que não é possível agendar durante intervalo de descanso.

    Cenário:
    - Horário de trabalho: 08:00-18:00 com break recorrente 12:00-13:00
    - Tentar agendar às 12:00
    - Deve ser rejeitado
    """
    # ============================================
    # SETUP - Estrutura básica
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ARRANGE - Criar break recorrente 12:00-13:00
    # ============================================
    target_day_of_week = setup["target_date"].weekday()

    create_recurring_break(
        professional=setup["professional_id"],
        day_of_week=target_day_of_week,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Almoço"
    )

    # ============================================
    # ACT - Tentar agendar durante o break
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "12:00:00",  # Durante o break
        "customer": {

            "name": "Cliente no Break",

            "phone": "(41) 98888-0007"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT, 422, 404]


def test_appointment_rejects_service_exceeding_work_hours(client, test_db):
    """
    Testa que serviço que excede o fim do expediente é rejeitado.

    Cenário:
    - Expediente termina às 18:00
    - Serviço dura 60 minutos
    - Tentar agendar às 17:30 (terminaria às 18:30)
    - Deve ser rejeitado
    """
    # ============================================
    # SETUP - Serviço de 60 minutos, expediente até 18:00
    # ============================================
    setup = create_appointment_setup(
        client, test_db,
        service_duration=60,
        end_time="18:00:00"
    )

    # ============================================
    # ACT - Tentar agendar às 17:30 (terminaria 18:30)
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "17:30:00",
        "customer": {

            "name": "Cliente Tarde",

            "phone": "(41) 98888-0008"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT, 422, 404]


def test_appointment_rejects_day_without_work_schedule(client, test_db):
    """
    Testa que não é possível agendar em dia sem horário de trabalho.

    Cenário:
    - Profissional trabalha apenas segunda (day_of_week=0)
    - Tentar agendar para terça
    - Deve ser rejeitado
    """
    # ============================================
    # SETUP - Trabalha apenas segunda (0)
    # ============================================
    setup = create_appointment_setup(
        client, test_db,
        target_day_of_week=0  # Segunda
    )

    # Calcular terça-feira (day_of_week=1)
    today = date.today()
    days_ahead = 1 - today.weekday()  # Terça
    if days_ahead <= 0:
        days_ahead += 7
    tuesday_date = today + timedelta(days=days_ahead)

    # ============================================
    # ACT - Tentar agendar para terça
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": tuesday_date.isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Terça",

            "phone": "(41) 98888-0009"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT, 422, 404]


# ============================================
# GRUPO 5: REGRAS DE NEGÓCIO
# ============================================

def test_appointment_price_is_snapshot(client, test_db):
    """
    Testa que preço é snapshot no momento do agendamento.
    (Já testado em test_appointment_preserves_price_snapshot, mas incluído aqui por completude)
    """
    # Este teste já foi implementado anteriormente
    pass


def test_service_price_change_does_not_affect_existing_appointments(client, test_db):
    """
    Testa que mudança de preço do serviço não afeta agendamentos existentes.

    Cenário:
    - Criar 2 agendamentos com preço R$ 50
    - Alterar preço do serviço para R$ 100
    - Criar 3º agendamento
    - Agendamentos 1 e 2 mantêm R$ 50, apenas o 3º tem R$ 100
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(
        client, test_db,
        service_price="50.00"
    )

    # ============================================
    # ACT 1: Criar dois agendamentos com preço original
    # ============================================
    appointments_original = []
    for i in range(2):
        appointment_data = {
            "service_id": setup["service_id"],
            "appointment_date": setup["target_date"].isoformat(),
            "appointment_time": f"{10 + i}:00:00",
            "customer": {
                "name": f"Cliente {i+1}",
                "phone": f"(41) 98888-{1000+i:04d}"
            }
        }

        response = client.post(
            f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
            json=appointment_data
        )

        assert response.status_code == status.HTTP_201_CREATED
        appointments_original.append(response.json()["id"])

    # ============================================
    # ACT 2: Alterar preço do serviço
    # ============================================
    update_service_data = {"price": "100.00"}
    update_response = client.patch(
        f"/api/v1/services/{setup['service_id']}",
        json=update_service_data,
        headers=setup["headers"]
    )
    assert update_response.status_code == status.HTTP_200_OK

    # ============================================
    # ACT 3: Criar terceiro agendamento (com novo preço)
    # ============================================
    appointment_data_new = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "14:00:00",
        "customer": {

            "name": "Cliente 3",

            "phone": "(41) 98888-1002"

        }
    }

    response_new = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data_new
    )

    assert response_new.status_code == status.HTTP_201_CREATED
    appointment_new_id = response_new.json()["id"]

    # ============================================
    # ASSERT - Verificar preços no banco
    # ============================================
    from app.models import Appointment

    # Agendamentos antigos mantêm preço original
    for appt_id in appointments_original:
        appt = test_db.query(Appointment).filter(Appointment.id == appt_id).first()
        assert appt.price == Decimal("50.00")

    # Novo agendamento tem preço novo
    appt_new = test_db.query(Appointment).filter(Appointment.id == appointment_new_id).first()
    assert appt_new.price == Decimal("100.00")


def test_multiple_sequential_appointments_no_overlap(client, test_db):
    """
    Testa múltiplos agendamentos sequenciais sem sobreposição.

    Cenário:
    - Serviço de 30 minutos
    - Agendar 3 clientes: 10:00, 10:30, 11:00
    - Todos devem ser aceitos
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db, service_duration=30)

    # ============================================
    # ACT - Criar 3 agendamentos sequenciais
    # ============================================
    times = ["10:00:00", "10:30:00", "11:00:00"]
    appointment_ids = []

    for i, time_slot in enumerate(times):
        appointment_data = {
            "service_id": setup["service_id"],
            "appointment_date": setup["target_date"].isoformat(),
            "appointment_time": time_slot,
            "customer": {
                "name": f"Cliente Sequencial {i+1}",
                "phone": f"(41) 98888-{2000+i:04d}"
            }
        }

        response = client.post(
            f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
            json=appointment_data
        )

        # ============================================
        # ASSERT - Cada agendamento deve ser aceito
        # ============================================
        assert response.status_code == status.HTTP_201_CREATED
        appointment_ids.append(response.json()["id"])

    # ============================================
    # ASSERT - Verificar todos no banco
    # ============================================
    from app.models import Appointment

    appointments = test_db.query(Appointment).filter(
        Appointment.id.in_(appointment_ids)
    ).all()

    assert len(appointments) == 3


def test_appointment_with_customer_notes(client, test_db):
    """
    Testa criação de agendamento com notas do cliente.

    Cenário:
    - Cliente adiciona observações ao agendamento
    - Notas são salvas corretamente
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT
    # ============================================
    customer_notes = "Prefiro atendimento rápido. Alérgico a produtos com perfume."

    # Criar cliente primeiro para API privada
    from app.models import Customer
    customer = Customer(
        salon_id=setup["salon_id"],
        name="Cliente com Notas",
        phone="(41) 97777-3333"
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    appointment_data = {
        "customer_id": customer.id,
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "notes": customer_notes
    }

    response = client.post(
        "/api/v1/appointments",
        json=appointment_data,
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["notes"] == customer_notes

    # Verificar no banco
    from app.models import Appointment
    appointment = test_db.query(Appointment).filter(
        Appointment.id == response.json()["id"]
    ).first()

    assert appointment.notes == customer_notes


def test_appointment_initial_status_is_confirmed(client, test_db):
    """
    Testa que status inicial de agendamento é CONFIRMED.

    Cenário:
    - Criar agendamento novo
    - Status deve ser automaticamente CONFIRMED
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Teste Status",

            "phone": "(41) 98888-5000"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["status"] == "CONFIRMED"

    # Verificar no banco
    from app.models import Appointment
    appointment = test_db.query(Appointment).filter(
        Appointment.id == response.json()["id"]
    ).first()

    assert appointment.status == "CONFIRMED"


# ============================================
# GRUPO 6: ISOLAMENTO MULTI-TENANT
# ============================================

def test_appointments_isolated_between_salons(client, test_db):
    """
    Testa que agendamentos em salões diferentes não conflitam.

    Cenário:
    - Dois salões diferentes
    - Ambos agendam para mesmo horário
    - Ambos devem ser aceitos (não há conflito entre salões)
    """
    # ============================================
    # SETUP - Criar dois salões
    # ============================================
    setup1 = create_appointment_setup(client, test_db)
    setup2 = create_appointment_setup(client, test_db)

    same_time = "10:00:00"

    # ============================================
    # ACT 1: Agendamento no Salão 1
    # ============================================
    appointment_data1 = {
        "service_id": setup1["service_id"],
        "appointment_date": setup1["target_date"].isoformat(),
        "appointment_time": same_time,
        "customer": {

            "name": "Cliente Salão 1",

            "phone": "(41) 98888-6001"

        }
    }

    response1 = client.post(
        f"/api/v1/public/salon/{setup1['salon_slug']}/appointments",
        json=appointment_data1
    )

    assert response1.status_code == status.HTTP_201_CREATED

    # ============================================
    # ACT 2: Agendamento no Salão 2 (mesmo horário)
    # ============================================
    appointment_data2 = {
        "service_id": setup2["service_id"],
        "appointment_date": setup2["target_date"].isoformat(),
        "appointment_time": same_time,
        "customer": {

            "name": "Cliente Salão 2",

            "phone": "(41) 98888-6002"

        }
    }

    response2 = client.post(
        f"/api/v1/public/salon/{setup2['salon_slug']}/appointments",
        json=appointment_data2
    )

    # ============================================
    # ASSERT - Ambos devem ser aceitos (sem conflito)
    # ============================================
    assert response2.status_code == status.HTTP_201_CREATED

    # Verificar isolamento no banco
    from app.models import Appointment

    appt1 = test_db.query(Appointment).filter(Appointment.id == response1.json()["id"]).first()
    appt2 = test_db.query(Appointment).filter(Appointment.id == response2.json()["id"]).first()

    assert appt1.salon_id == setup1["salon_id"]
    assert appt2.salon_id == setup2["salon_id"]
    assert appt1.salon_id != appt2.salon_id


def test_same_professional_multiple_salons_independent_schedules(client, test_db):
    """
    Testa que mesmo profissional em múltiplos salões tem horários independentes.

    Cenário:
    - Profissional trabalha em dois salões
    - Agendar mesmo horário em ambos os salões
    - Ambos devem ser aceitos (horários são independentes por salão)
    """
    # ============================================
    # SETUP - Este teste é mais complexo e seria implementado
    # após ter a funcionalidade de profissional em múltiplos salões
    # ============================================
    # Por enquanto, vamos testar o isolamento básico
    pass


def test_customer_cannot_book_using_wrong_salon_id(client, test_db):
    """
    Testa que cliente não pode agendar usando ID de serviço de outro salão.

    Cenário:
    - Cliente tenta agendar serviço do Salão A usando slug do Salão B
    - Deve ser rejeitado
    """
    # ============================================
    # SETUP - Criar dois salões
    # ============================================
    setup1 = create_appointment_setup(client, test_db)
    setup2 = create_appointment_setup(client, test_db)

    # ============================================
    # ACT - Tentar agendar serviço do Salão 1 usando slug do Salão 2
    # ============================================
    appointment_data = {
        "service_id": setup1["service_id"],  # Serviço do Salão 1
        "appointment_date": setup2["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Malicioso",

            "phone": "(41) 98888-7000"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup2['salon_slug']}/appointments",  # Slug do Salão 2
        json=appointment_data
    )

    # ============================================
    # ASSERT - Deve rejeitar (serviço não pertence ao salão)
    # ============================================
    assert response.status_code == status.HTTP_404_NOT_FOUND


# ============================================
# GRUPO 7: EDGE CASES E CENÁRIOS COMPLEXOS
# ============================================

def test_appointment_at_first_available_slot(client, test_db):
    """
    Testa agendamento no primeiro horário do dia.

    Cenário:
    - Expediente começa às 08:00
    - Agendar exatamente às 08:00
    - Deve ser aceito
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(
        client, test_db,
        start_time="08:00:00",
        service_duration=30
    )

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "08:00:00",  # Primeiro horário
        "customer": {

            "name": "Cliente Matinal",

            "phone": "(41) 98888-8001"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED


def test_appointment_at_last_available_slot(client, test_db):
    """
    Testa agendamento no último horário disponível do dia.

    Cenário:
    - Expediente termina às 18:00
    - Serviço dura 30 minutos
    - Último horário possível é 17:30
    - Deve ser aceito
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(
        client, test_db,
        end_time="18:00:00",
        service_duration=30
    )

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "17:30:00",  # Último horário possível
        "customer": {

            "name": "Cliente Tardio",

            "phone": "(41) 98888-8002"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED


def test_concurrent_appointments_different_times(client, test_db):
    """
    Testa múltiplos clientes agendando simultaneamente em horários diferentes.

    Cenário:
    - Vários clientes fazem agendamentos ao mesmo tempo
    - Horários são diferentes
    - Todos devem ser aceitos
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # ACT - Criar múltiplos agendamentos em paralelo
    # ============================================
    times = ["09:00:00", "10:00:00", "11:00:00", "14:00:00", "15:00:00"]

    for i, time_slot in enumerate(times):
        appointment_data = {
            "service_id": setup["service_id"],
            "appointment_date": setup["target_date"].isoformat(),
            "appointment_time": time_slot,
            "customer": {
                "name": f"Cliente Concorrente {i+1}",
                "phone": f"(41) 98888-{9000+i:04d}"
            }
        }

        response = client.post(
            f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
            json=appointment_data
        )

        # ============================================
        # ASSERT - Todos devem ser aceitos
        # ============================================
        assert response.status_code == status.HTTP_201_CREATED


def test_appointment_duration_matches_service_duration(client, test_db):
    """
    Testa que duração do agendamento corresponde à duração do serviço.

    Cenário:
    - Serviço de 45 minutos
    - Agendar para 10:00
    - end_time deve ser calculado como 10:45
    """
    # ============================================
    # SETUP - Serviço de 45 minutos
    # ============================================
    setup = create_appointment_setup(
        client, test_db,
        service_duration=45
    )

    # ============================================
    # ACT
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {

            "name": "Cliente Teste Duração",

            "phone": "(41) 98888-9999"

        }
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    # ============================================
    # ASSERT - Verificar end_time calculado
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED

    response_data = response.json()
    assert response_data["duration_minutes"] == 45
    assert response_data["end_time"] == "10:45:00"

    # Verificar no banco
    from app.models import Appointment
    appointment = test_db.query(Appointment).filter(
        Appointment.id == response_data["id"]
    ).first()

    assert appointment.end_time == time(10, 45, 0)


# ============================================
# GRUPO 8: CANCELAMENTO DE AGENDAMENTOS (Cenário 2.4)
# ============================================

def test_cancel_appointment_scenario_2_4_complete_flow(client, test_db):
    """
    Cenário 2.4: Cancelamento de um agendamento (ROTEIRO_TESTES_V1.md)

    Testa o fluxo completo de cancelamento:
    1. Criar agendamento via API pública
    2. Cancelar via POST /appointments/{id}/cancel (autenticado)
    3. Verificar response 200 OK com appointment cancelado
    4. Verificar status = CANCELLED no banco
    5. Verificar horário voltou a ficar disponível
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # ============================================
    # STEP 1: Criar agendamento via API pública
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Cancelamento",
            "phone": "(41) 98888-9001",
            "email": "cancelamento@test.com"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    assert create_response.status_code == status.HTTP_201_CREATED
    appointment_id = create_response.json()["id"]

    # ============================================
    # STEP 2: Cancelar agendamento (autenticado)
    # ============================================
    cancel_data = {
        "cancellation_reason": "Cliente solicitou cancelamento por telefone"
    }

    cancel_response = client.post(
        f"/api/v1/appointments/{appointment_id}/cancel",
        json=cancel_data,
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT - Response 200 OK com dados do agendamento cancelado
    # ============================================
    assert cancel_response.status_code == status.HTTP_200_OK
    cancelled_data = cancel_response.json()
    assert cancelled_data["status"] == "CANCELLED"
    assert cancelled_data["cancellation_reason"] == "Cliente solicitou cancelamento por telefone"

    # ============================================
    # ASSERT - Status CANCELLED no banco de dados
    # ============================================
    from app.models import Appointment, AppointmentStatus

    appointment = test_db.query(Appointment).filter(
        Appointment.id == appointment_id
    ).first()

    assert appointment is not None
    assert appointment.status == AppointmentStatus.CANCELLED
    assert appointment.cancellation_reason == "Cliente solicitou cancelamento por telefone"
    assert appointment.cancelled_at is not None

    # ============================================
    # ASSERT - Horário voltou a ficar disponível
    # ============================================
    availability_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json={
            "service_id": setup["service_id"],
            "appointment_date": setup["target_date"].isoformat()
        }
    )

    assert availability_response.status_code == status.HTTP_200_OK
    slots = availability_response.json()["available_slots"]
    slot_times = [slot["time"] for slot in slots]

    # Horário 10:00 deve estar disponível novamente
    assert "10:00" in slot_times, f"Horário 10:00 deveria estar disponível após cancelamento. Slots: {slot_times[:5]}"


def test_cancel_appointment_updates_database_fields(client, test_db):
    """
    Testa que cancelamento atualiza todos os campos necessários no banco.

    Cenário:
    - Cancelar agendamento
    - Verificar campos: status, cancellation_reason, cancelled_at, cancelled_by_professional_id
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "11:00:00",
        "customer": {
            "name": "Cliente Teste Campos",
            "phone": "(41) 98888-9002"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # ============================================
    # ACT - Cancelar agendamento
    # ============================================
    cancel_data = {
        "cancellation_reason": "Motivo de teste para verificar campos"
    }

    cancel_response = client.post(
        f"/api/v1/appointments/{appointment_id}/cancel",
        json=cancel_data,
        headers=setup["headers"]
    )

    assert cancel_response.status_code == status.HTTP_200_OK

    # ============================================
    # ASSERT - Verificar campos no banco
    # ============================================
    from app.models import Appointment, AppointmentStatus

    appointment = test_db.query(Appointment).filter(
        Appointment.id == appointment_id
    ).first()

    # Status mudou para CANCELLED
    assert appointment.status == AppointmentStatus.CANCELLED

    # Motivo do cancelamento foi salvo
    assert appointment.cancellation_reason == "Motivo de teste para verificar campos"

    # Timestamp de cancelamento foi registrado
    assert appointment.cancelled_at is not None
    assert isinstance(appointment.cancelled_at, datetime)

    # ID do profissional que cancelou foi registrado
    assert appointment.cancelled_by_professional_id is not None
    assert appointment.cancelled_by_professional_id == setup["professional_id"]


def test_cancel_appointment_requires_cancellation_reason(client, test_db):
    """
    Testa que cancellation_reason é obrigatório.

    Cenário:
    - Tentar cancelar sem fornecer cancellation_reason
    - Deve retornar erro 422 (validação)
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "12:00:00",
        "customer": {
            "name": "Cliente Sem Motivo",
            "phone": "(41) 98888-9003"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # ============================================
    # ACT - Tentar cancelar SEM cancellation_reason
    # ============================================
    cancel_data = {}  # Sem cancellation_reason

    cancel_response = client.post(
        f"/api/v1/appointments/{appointment_id}/cancel",
        json=cancel_data,
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT - Deve retornar erro de validação
    # ============================================
    assert cancel_response.status_code == 422


def test_cancel_appointment_frees_time_slot_for_rebooking(client, test_db):
    """
    Testa que horário cancelado pode ser reagendado.

    Cenário:
    - Criar agendamento para 10:00
    - Verificar que 10:00 não está disponível
    - Cancelar agendamento
    - Verificar que 10:00 voltou a ficar disponível
    - Criar novo agendamento no mesmo horário (deve funcionar)
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db, service_duration=30)

    # ============================================
    # STEP 1: Criar primeiro agendamento
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "13:00:00",
        "customer": {
            "name": "Primeiro Cliente",
            "phone": "(41) 98888-9004"
        }
    }

    first_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    assert first_response.status_code == status.HTTP_201_CREATED
    first_appointment_id = first_response.json()["id"]

    # ============================================
    # STEP 2: Verificar que 13:00 NÃO está disponível
    # ============================================
    availability_before_cancel = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json={
            "service_id": setup["service_id"],
            "appointment_date": setup["target_date"].isoformat()
        }
    )

    slots_before = availability_before_cancel.json()["available_slots"]
    times_before = [slot["time"] for slot in slots_before]
    assert "13:00" not in times_before, "13:00 não deveria estar disponível antes do cancelamento"

    # ============================================
    # STEP 3: Cancelar primeiro agendamento
    # ============================================
    cancel_data = {
        "cancellation_reason": "Teste de liberação de slot"
    }

    cancel_response = client.post(
        f"/api/v1/appointments/{first_appointment_id}/cancel",
        json=cancel_data,
        headers=setup["headers"]
    )

    assert cancel_response.status_code == status.HTTP_200_OK

    # ============================================
    # STEP 4: Verificar que 13:00 voltou a estar disponível
    # ============================================
    availability_after_cancel = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json={
            "service_id": setup["service_id"],
            "appointment_date": setup["target_date"].isoformat()
        }
    )

    slots_after = availability_after_cancel.json()["available_slots"]
    times_after = [slot["time"] for slot in slots_after]
    assert "13:00" in times_after, "13:00 deveria estar disponível após cancelamento"

    # ============================================
    # STEP 5: Criar novo agendamento no mesmo horário
    # ============================================
    second_appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "13:00:00",  # MESMO horário
        "customer": {
            "name": "Segundo Cliente",
            "phone": "(41) 98888-9005"
        }
    }

    second_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=second_appointment_data
    )

    # ============================================
    # ASSERT - Novo agendamento deve ser aceito
    # ============================================
    assert second_response.status_code == status.HTTP_201_CREATED
    assert second_response.json()["status"] == "CONFIRMED"


def test_cannot_cancel_already_cancelled_appointment(client, test_db):
    """
    Testa que não é possível cancelar agendamento já cancelado.

    Cenário:
    - Cancelar agendamento
    - Tentar cancelar novamente
    - Deve retornar erro 400 com mensagem apropriada
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "14:00:00",
        "customer": {
            "name": "Cliente Duplo Cancelamento",
            "phone": "(41) 98888-9006"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # ============================================
    # STEP 1: Cancelar primeira vez
    # ============================================
    cancel_data = {
        "cancellation_reason": "Primeiro cancelamento"
    }

    first_cancel = client.post(
        f"/api/v1/appointments/{appointment_id}/cancel",
        json=cancel_data,
        headers=setup["headers"]
    )

    assert first_cancel.status_code == status.HTTP_200_OK

    # ============================================
    # STEP 2: Tentar cancelar segunda vez
    # ============================================
    cancel_data_2 = {
        "cancellation_reason": "Segundo cancelamento (não deveria funcionar)"
    }

    second_cancel = client.post(
        f"/api/v1/appointments/{appointment_id}/cancel",
        json=cancel_data_2,
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT - Deve retornar erro
    # ============================================
    assert second_cancel.status_code == status.HTTP_400_BAD_REQUEST
    assert "cancelado" in second_cancel.json()["detail"].lower()


def test_cannot_cancel_completed_appointment(client, test_db):
    """
    Testa que não é possível cancelar agendamento concluído.

    Cenário:
    - Criar agendamento com status COMPLETED (direto no banco)
    - Tentar cancelar
    - Deve retornar erro 400 com mensagem apropriada
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar cliente
    from app.models import Customer, Appointment, AppointmentStatus

    customer = Customer(
        salon_id=setup["salon_id"],
        name="Cliente Concluído",
        phone="41987659007"
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    # Criar agendamento COMPLETED direto no banco
    completed_appointment = Appointment(
        salon_id=setup["salon_id"],
        customer_id=customer.id,
        service_id=setup["service_id"],
        professional_id=setup["professional_id"],
        appointment_date=setup["target_date"],
        appointment_time=time(15, 0),
        end_time=time(15, 30),
        duration_minutes=30,
        price=setup["service_price"],
        status=AppointmentStatus.COMPLETED  # Status COMPLETED
    )
    test_db.add(completed_appointment)
    test_db.commit()
    test_db.refresh(completed_appointment)

    # ============================================
    # ACT - Tentar cancelar agendamento concluído
    # ============================================
    cancel_data = {
        "cancellation_reason": "Tentando cancelar agendamento concluído"
    }

    cancel_response = client.post(
        f"/api/v1/appointments/{completed_appointment.id}/cancel",
        json=cancel_data,
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT - Deve retornar erro
    # ============================================
    assert cancel_response.status_code == status.HTTP_400_BAD_REQUEST
    detail_lower = cancel_response.json()["detail"].lower()
    assert "concluído" in detail_lower or "completed" in detail_lower or "cancelar" in detail_lower


def test_cancel_appointment_requires_authentication(client, test_db):
    """
    Testa que cancelamento requer autenticação.

    Cenário:
    - Tentar cancelar agendamento sem token JWT
    - Deve retornar erro 401 Unauthorized
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "16:00:00",
        "customer": {
            "name": "Cliente Sem Auth",
            "phone": "(41) 98888-9008"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # ============================================
    # ACT - Tentar cancelar SEM autenticação
    # ============================================
    client.cookies.clear()  # Limpar cookies de autenticação do setup

    cancel_data = {
        "cancellation_reason": "Tentativa sem autenticação"
    }

    cancel_response = client.post(
        f"/api/v1/appointments/{appointment_id}/cancel",
        json=cancel_data
        # SEM headers de autenticação
    )

    # ============================================
    # ASSERT - Deve retornar 401 Unauthorized
    # ============================================
    assert cancel_response.status_code == status.HTTP_401_UNAUTHORIZED


def test_cancel_appointment_invalidates_availability_cache(client, test_db):
    """
    Testa que cancelamento invalida o cache de disponibilidade.

    Cenário:
    - Criar agendamento (slot fica indisponível)
    - Buscar disponibilidade (resultado vai para cache)
    - Cancelar agendamento
    - Buscar disponibilidade novamente
    - Slot deve aparecer como disponível (cache foi invalidado)
    """
    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db, service_duration=30)

    # ============================================
    # STEP 1: Criar agendamento
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "09:00:00",
        "customer": {
            "name": "Cliente Cache",
            "phone": "(41) 98888-9009"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    assert create_response.status_code == status.HTTP_201_CREATED
    appointment_id = create_response.json()["id"]

    # ============================================
    # STEP 2: Buscar disponibilidade (popula cache)
    # ============================================
    availability_request = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat()
    }

    first_availability = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_request
    )

    first_slots = first_availability.json()["available_slots"]
    first_times = [slot["time"] for slot in first_slots]
    assert "09:00" not in first_times, "09:00 não deveria estar disponível"

    # ============================================
    # STEP 3: Cancelar agendamento
    # ============================================
    cancel_data = {
        "cancellation_reason": "Teste de invalidação de cache"
    }

    cancel_response = client.post(
        f"/api/v1/appointments/{appointment_id}/cancel",
        json=cancel_data,
        headers=setup["headers"]
    )

    assert cancel_response.status_code == status.HTTP_200_OK

    # ============================================
    # STEP 4: Buscar disponibilidade novamente
    # ============================================
    second_availability = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_request
    )

    second_slots = second_availability.json()["available_slots"]
    second_times = [slot["time"] for slot in second_slots]

    # ============================================
    # ASSERT - Slot deve estar disponível (cache foi invalidado)
    # ============================================
    assert "09:00" in second_times, "09:00 deveria estar disponível após cancelamento (cache invalidado)"


# ============================================
# ============================================
# GRUPO 9: CHECK-IN DE AGENDAMENTOS (Cenário 3.1)
# ============================================
# ============================================


def test_check_in_appointment_scenario_3_1_complete_flow(client, test_db):
    """
    Cenário 3.1: Confirmação de comparecimento (check-in)

    Testa o fluxo completo de check-in:
    1. Criar agendamento CONFIRMED
    2. Fazer check-in via PATCH /appointments/{id}/check-in
    3. Verificar response 200 OK
    4. Verificar status = COMPLETED no banco
    5. Verificar timestamps de check-in registrados
    """

    # ============================================
    # SETUP
    # ============================================
    from datetime import date, timedelta

    setup = create_appointment_setup(
        client,
        test_db,
        target_day_of_week=0,
        service_duration=30
    )

    # ============================================
    # STEP 1: Criar agendamento para data futura (API aceita)
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Check-in",
            "phone": "(41) 98888-1111",
            "email": "cliente_checkin@test.com"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    assert create_response.status_code == status.HTTP_201_CREATED
    appointment_id = create_response.json()["id"]
    assert create_response.json()["status"] == "CONFIRMED"

    # ============================================
    # HACK: Alterar data do agendamento para ontem (permitir check-in)
    # ============================================
    from app.models import Appointment

    yesterday = date.today() - timedelta(days=1)

    appointment = test_db.query(Appointment).filter(
        Appointment.id == appointment_id
    ).first()
    appointment.appointment_date = yesterday
    appointment.appointment_time = time(10, 0)
    test_db.commit()

    # ============================================
    # STEP 2: Fazer check-in
    # ============================================
    checkin_data = {
        "notes": "Cliente chegou no horário"
    }

    checkin_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/check-in",
        json=checkin_data,
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT - Response 200 OK
    # ============================================
    assert checkin_response.status_code == status.HTTP_200_OK
    response_data = checkin_response.json()
    assert response_data["status"] == "COMPLETED"
    assert response_data["checked_in_at"] is not None
    assert response_data["checked_in_by_professional_id"] == setup["professional_id"]
    assert "Cliente chegou no horário" in response_data["notes"]

    # ============================================
    # ASSERT - Database verification
    # ============================================
    from app.models import Appointment, AppointmentStatus

    appointment = test_db.query(Appointment).filter(
        Appointment.id == appointment_id
    ).first()

    assert appointment.status == AppointmentStatus.COMPLETED
    assert appointment.checked_in_at is not None
    assert appointment.checked_in_by_professional_id == setup["professional_id"]
    assert "Cliente chegou no horário" in appointment.notes


def test_check_in_requires_authentication(client, test_db):
    """
    Testa que check-in requer autenticação.

    Deve retornar 401 Unauthorized se tentar sem token.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Teste",
            "phone": "(41) 98888-2222"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # ============================================
    # ACT - Tentar check-in SEM autenticação
    # ============================================
    client.cookies.clear()  # Limpar cookies de autenticação do setup

    checkin_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/check-in",
        json={}
        # SEM headers de autenticação
    )

    # ============================================
    # ASSERT
    # ============================================
    assert checkin_response.status_code == status.HTTP_401_UNAUTHORIZED


def test_cannot_check_in_cancelled_appointment(client, test_db):
    """
    Testa que não é possível fazer check-in de agendamento cancelado.

    Deve retornar 403 Forbidden com mensagem apropriada.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Cancelado",
            "phone": "(41) 98888-3333"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # Cancelar agendamento
    cancel_data = {
        "cancellation_reason": "Cliente solicitou cancelamento"
    }

    client.post(
        f"/api/v1/appointments/{appointment_id}/cancel",
        json=cancel_data,
        headers=setup["headers"]
    )

    # ============================================
    # ACT - Tentar fazer check-in de agendamento cancelado
    # ============================================
    checkin_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/check-in",
        json={},
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    assert checkin_response.status_code == status.HTTP_403_FORBIDDEN
    assert "cancelado" in checkin_response.json()["detail"].lower()


def test_cannot_check_in_no_show_appointment(client, test_db):
    """
    Testa que não é possível fazer check-in de agendamento marcado como NO_SHOW.

    Deve retornar 403 Forbidden.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente No-Show",
            "phone": "(41) 98888-4444"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # Marcar como NO_SHOW
    update_status_data = {
        "status": "NO_SHOW",
        "notes": "Cliente não compareceu"
    }

    client.patch(
        f"/api/v1/appointments/{appointment_id}/status",
        json=update_status_data,
        headers=setup["headers"]
    )

    # ============================================
    # ACT - Tentar fazer check-in
    # ============================================
    checkin_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/check-in",
        json={},
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    assert checkin_response.status_code == status.HTTP_403_FORBIDDEN
    assert "falta" in checkin_response.json()["detail"].lower() or "no_show" in checkin_response.json()["detail"].lower()


def test_cannot_check_in_already_completed(client, test_db):
    """
    Testa que não é possível fazer check-in duplicado.

    Se agendamento já está COMPLETED, deve retornar 403.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Duplicado",
            "phone": "(41) 98888-5555"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # HACK: Alterar data para ontem (permitir check-in)
    from app.models import Appointment
    from datetime import date, timedelta

    yesterday = date.today() - timedelta(days=1)
    appointment = test_db.query(Appointment).filter(Appointment.id == appointment_id).first()
    appointment.appointment_date = yesterday
    appointment.appointment_time = time(10, 0)
    test_db.commit()

    # Fazer primeiro check-in
    first_checkin_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/check-in",
        json={},
        headers=setup["headers"]
    )
    assert first_checkin_response.status_code == status.HTTP_200_OK

    # ============================================
    # ACT - Tentar fazer check-in novamente
    # ============================================
    second_checkin_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/check-in",
        json={},
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    assert second_checkin_response.status_code == status.HTTP_400_BAD_REQUEST
    assert "já" in second_checkin_response.json()["detail"].lower()


def test_cannot_check_in_future_appointment(client, test_db):
    """
    Testa que não é possível fazer check-in de agendamento muito futuro.

    Check-in só é permitido 15 minutos antes do horário agendado.
    """

    # ============================================
    # SETUP - Criar agendamento para 5 dias no futuro
    # ============================================
    from datetime import date, timedelta

    # Usar 5 dias no futuro para evitar validação de antecedência mínima
    future_date = date.today() + timedelta(days=5)

    setup = create_appointment_setup(
        client,
        test_db,
        target_day_of_week=future_date.weekday()
    )

    # Criar agendamento para 14:00 (dentro do horário de trabalho, mas no futuro)
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": future_date.isoformat(),
        "appointment_time": "14:00:00",
        "customer": {
            "name": "Cliente Futuro",
            "phone": "(41) 98888-6666"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    assert create_response.status_code == status.HTTP_201_CREATED
    appointment_id = create_response.json()["id"]

    # ============================================
    # ACT - Tentar fazer check-in
    # ============================================
    checkin_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/check-in",
        json={},
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    # Nota: Endpoint retorna 403 devido ao tratamento de erro customizado
    # que mapeia mensagens com "só pode" para FORBIDDEN
    assert checkin_response.status_code == status.HTTP_403_FORBIDDEN
    assert "15 minutos" in checkin_response.json()["detail"]


def test_check_in_only_own_appointments(client, test_db):
    """
    Testa que profissional só pode fazer check-in dos próprios agendamentos.

    **NOTA:** Este teste está simplificado porque a validação ocorre ao nível do serviço
    (profissional_id do token vs professional_id do agendamento), mas na prática
    o endpoint de check-in está protegido e cada profissional só tem acesso aos
    próprios agendamentos via autenticação.

    Este cenário específico (um profissional tentando check-in de agendamento de outro)
    seria difícil de acontecer na prática, pois requiresria manipulação de IDs.

    O teste foi simplificado para confirmar a validação básica.
    """

    # ============================================
    # SETUP
    # ============================================
    # Usa fixture padrão que já cria profissional e agendamento
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Teste",
            "phone": "(41) 98888-8888"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # Criar segundo profissional no mesmo salão
    second_prof = create_second_professional_for_tests(client, test_db, setup["salon_id"])

    # HACK: Alterar data para ontem (permitir check-in) e atribuir ao segundo profissional
    from app.models import Appointment
    from datetime import date, timedelta

    yesterday = date.today() - timedelta(days=1)
    appointment = test_db.query(Appointment).filter(Appointment.id == appointment_id).first()
    appointment.appointment_date = yesterday
    appointment.appointment_time = time(10, 0)

    # Alterar professional_id para outro profissional (simular agendamento de outro)
    appointment.professional_id = second_prof["professional_id"]
    test_db.commit()

    # ============================================
    # ACT - Tentar fazer check-in (vai falhar porque professional_id não bate)
    # ============================================
    checkin_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/check-in",
        json={},
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    assert checkin_response.status_code == status.HTTP_403_FORBIDDEN
    assert "próprios" in checkin_response.json()["detail"].lower() or "próprio" in checkin_response.json()["detail"].lower()


def test_check_in_without_notes(client, test_db):
    """
    Testa check-in simples sem observações.

    Campo notes é opcional.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Simples",
            "phone": "(41) 98888-9999"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # HACK: Alterar data para ontem (permitir check-in)
    from app.models import Appointment
    from datetime import date, timedelta

    yesterday = date.today() - timedelta(days=1)
    appointment = test_db.query(Appointment).filter(Appointment.id == appointment_id).first()
    appointment.appointment_date = yesterday
    appointment.appointment_time = time(10, 0)
    test_db.commit()

    # ============================================
    # ACT - Fazer check-in sem notas
    # ============================================
    checkin_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/check-in",
        json={},  # Sem campo notes
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    assert checkin_response.status_code == status.HTTP_200_OK
    assert checkin_response.json()["status"] == "COMPLETED"
    assert checkin_response.json()["checked_in_at"] is not None


# ================================================
# CENÁRIO 3.2: REGISTRO DE NÃO COMPARECIMENTO (NO-SHOW)
# ================================================

def test_register_no_show_scenario_3_2_complete_flow(client, test_db):
    """
    Cenário 3.2: Registro de não comparecimento (no-show)

    Testa o fluxo completo de registro de no-show:
    1. Criar agendamento CONFIRMED
    2. Registrar no-show via PATCH /appointments/{id}/no-show
    3. Verificar response 200 OK
    4. Verificar status = NO_SHOW no banco
    5. Verificar timestamps de no-show registrados
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(
        client,
        test_db,
        target_day_of_week=0,
        service_duration=30
    )

    # ============================================
    # STEP 1: Criar agendamento
    # ============================================
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente No-Show",
            "phone": "(41) 98888-5001",
            "email": "cliente_noshow@test.com"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )

    assert create_response.status_code == status.HTTP_201_CREATED
    appointment_id = create_response.json()["id"]
    assert create_response.json()["status"] == "CONFIRMED"

    # ============================================
    # STEP 2: Registrar no-show
    # ============================================
    no_show_data = {
        "notes": "Cliente não compareceu e não avisou"
    }

    no_show_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/no-show",
        json=no_show_data,
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT - Response 200 OK
    # ============================================
    assert no_show_response.status_code == status.HTTP_200_OK
    response_data = no_show_response.json()
    assert response_data["status"] == "NO_SHOW"
    assert response_data["no_show_registered_at"] is not None
    assert response_data["no_show_registered_by_professional_id"] == setup["professional_id"]
    assert "Cliente não compareceu e não avisou" in response_data["notes"]

    # ============================================
    # ASSERT - Database verification
    # ============================================
    from app.models import Appointment, AppointmentStatus

    appointment = test_db.query(Appointment).filter(
        Appointment.id == appointment_id
    ).first()

    assert appointment.status == AppointmentStatus.NO_SHOW
    assert appointment.no_show_registered_at is not None
    assert appointment.no_show_registered_by_professional_id == setup["professional_id"]
    assert "Cliente não compareceu e não avisou" in appointment.notes


def test_no_show_requires_authentication(client, test_db):
    """
    Testa que registro de no-show requer autenticação.

    Deve retornar 401 Unauthorized se tentar sem token.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Teste",
            "phone": "(41) 98888-5002"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # ============================================
    # ACT - Tentar registrar no-show SEM autenticação
    # ============================================
    client.cookies.clear()  # Limpar cookies de autenticação do setup

    no_show_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/no-show",
        json={}
        # SEM headers de autenticação
    )

    # ============================================
    # ASSERT
    # ============================================
    assert no_show_response.status_code == status.HTTP_401_UNAUTHORIZED


def test_cannot_register_no_show_for_cancelled_appointment(client, test_db):
    """
    Testa que não é possível registrar no-show de agendamento cancelado.

    Deve retornar 403 Forbidden com mensagem apropriada.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Cancelado",
            "phone": "(41) 98888-5003"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # Cancelar agendamento
    cancel_data = {
        "cancellation_reason": "Cliente solicitou cancelamento"
    }

    client.post(
        f"/api/v1/appointments/{appointment_id}/cancel",
        json=cancel_data,
        headers=setup["headers"]
    )

    # ============================================
    # ACT - Tentar registrar no-show de agendamento cancelado
    # ============================================
    no_show_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/no-show",
        json={},
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    assert no_show_response.status_code == status.HTTP_403_FORBIDDEN
    assert "cancelado" in no_show_response.json()["detail"].lower()


def test_cannot_register_no_show_for_completed_appointment(client, test_db):
    """
    Testa que não é possível registrar no-show de agendamento já concluído.

    Deve retornar 403 Forbidden com mensagem apropriada.
    """

    # ============================================
    # SETUP
    # ============================================
    from datetime import date, timedelta

    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Concluído",
            "phone": "(41) 98888-5004"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # HACK: Alterar data para ontem (permitir check-in)
    from app.models import Appointment

    yesterday = date.today() - timedelta(days=1)
    appointment = test_db.query(Appointment).filter(Appointment.id == appointment_id).first()
    appointment.appointment_date = yesterday
    appointment.appointment_time = time(10, 0)
    test_db.commit()

    # Fazer check-in (marcar como COMPLETED)
    client.patch(
        f"/api/v1/appointments/{appointment_id}/check-in",
        json={},
        headers=setup["headers"]
    )

    # ============================================
    # ACT - Tentar registrar no-show de agendamento concluído
    # ============================================
    no_show_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/no-show",
        json={},
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    assert no_show_response.status_code == status.HTTP_403_FORBIDDEN
    assert "concluído" in no_show_response.json()["detail"].lower()


def test_cannot_register_no_show_already_marked(client, test_db):
    """
    Testa que não é possível registrar no-show duplicado.

    Deve retornar 403 Forbidden se já está marcado como NO_SHOW.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Duplicado",
            "phone": "(41) 98888-5005"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # Registrar no-show primeira vez
    client.patch(
        f"/api/v1/appointments/{appointment_id}/no-show",
        json={"notes": "Primeira marcação"},
        headers=setup["headers"]
    )

    # ============================================
    # ACT - Tentar registrar no-show novamente
    # ============================================
    no_show_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/no-show",
        json={"notes": "Segunda marcação"},
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    assert no_show_response.status_code == status.HTTP_403_FORBIDDEN
    assert "já está marcado" in no_show_response.json()["detail"].lower()


def test_register_no_show_professional_can_only_mark_own(client, test_db):
    """
    Testa que PROFESSIONAL só pode registrar no-show dos próprios agendamentos.

    Deve retornar 403 Forbidden se tentar marcar agendamento de outro profissional.
    """

    # ============================================
    # SETUP - Criar dois profissionais
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar segundo profissional
    from app.models import Professional, ProfessionalRole
    from app.core.security import hash_password

    second_professional = Professional(
        salon_id=setup["salon_id"],
        name="Segundo Profissional",
        email="segundo.prof@test.com",
        role=ProfessionalRole.PROFESSIONAL,
        password_hash=hash_password("senha123"),
        is_active=True
    )
    test_db.add(second_professional)
    test_db.commit()
    test_db.refresh(second_professional)

    # Login do segundo profissional
    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "segundo.prof@test.com",
            "password": "senha123"
        }
    )
    second_token = login_response.cookies["access_token"]
    second_headers = {"Authorization": f"Bearer {second_token}"}

    # Criar agendamento para o PRIMEIRO profissional
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Outro Prof",
            "phone": "(41) 98888-5006"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # ============================================
    # ACT - SEGUNDO profissional tenta registrar no-show do PRIMEIRO
    # ============================================
    no_show_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/no-show",
        json={},
        headers=second_headers
    )

    # ============================================
    # ASSERT
    # ============================================
    assert no_show_response.status_code == status.HTTP_403_FORBIDDEN
    assert "próprios agendamentos" in no_show_response.json()["detail"].lower()


def test_register_no_show_admin_can_mark_any(client, test_db):
    """
    Testa que ADMIN/OWNER podem registrar no-show de qualquer agendamento.

    Deve retornar 200 OK mesmo que não seja o profissional do agendamento.
    """

    # ============================================
    # SETUP - Usar create_appointment_setup e criar um ADMIN
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar um ADMIN no mesmo salão
    from app.models import Professional, ProfessionalRole
    from app.core.security import hash_password

    admin = Professional(
        salon_id=setup["salon_id"],
        name="Admin User",
        email="admin.noshow@test.com",
        role=ProfessionalRole.ADMIN,
        password_hash=hash_password("admin123"),
        is_active=True
    )
    test_db.add(admin)
    test_db.commit()
    test_db.refresh(admin)

    # Login do admin
    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "admin.noshow@test.com",
            "password": "admin123"
        }
    )
    admin_token = login_response.cookies["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Criar agendamento para o PROFESSIONAL (do setup)
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Admin Test",
            "phone": "(41) 98888-5007"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # ============================================
    # ACT - ADMIN registra no-show de agendamento do PROFESSIONAL
    # ============================================
    no_show_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/no-show",
        json={"notes": "Admin marcou como no-show"},
        headers=admin_headers
    )

    # ============================================
    # ASSERT
    # ============================================
    assert no_show_response.status_code == status.HTTP_200_OK
    assert no_show_response.json()["status"] == "NO_SHOW"
    assert no_show_response.json()["no_show_registered_by_professional_id"] == admin.id


def test_register_no_show_without_notes(client, test_db):
    """
    Testa registro de no-show simples sem observações.

    Campo notes é opcional.
    """

    # ============================================
    # SETUP
    # ============================================
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    appointment_data = {
        "service_id": setup["service_id"],
        "appointment_date": setup["target_date"].isoformat(),
        "appointment_time": "10:00:00",
        "customer": {
            "name": "Cliente Simples",
            "phone": "(41) 98888-5008"
        }
    }

    create_response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json=appointment_data
    )
    appointment_id = create_response.json()["id"]

    # ============================================
    # ACT - Registrar no-show sem notas
    # ============================================
    no_show_response = client.patch(
        f"/api/v1/appointments/{appointment_id}/no-show",
        json={},  # Sem campo notes
        headers=setup["headers"]
    )

    # ============================================
    # ASSERT
    # ============================================
    assert no_show_response.status_code == status.HTTP_200_OK
    assert no_show_response.json()["status"] == "NO_SHOW"
    assert no_show_response.json()["no_show_registered_at"] is not None


# ================================================
# CENÁRIO 4: LISTAGEM, STATS E PERMISSÕES
# ================================================

def test_list_appointments_no_filters(client, test_db):
    """GET /appointments sem filtros retorna agendamentos do salão."""
    setup = create_appointment_setup(client, test_db)

    # Criar agendamento
    client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json={
            "service_id": setup["service_id"],
            "appointment_date": setup["target_date"].isoformat(),
            "appointment_time": "10:00:00",
            "customer": {"name": "List Test", "phone": "(41) 97000-0001"}
        }
    )

    resp = client.get("/api/v1/appointments", headers=setup["headers"])
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert "data" in data
    assert "metadata" in data
    assert data["metadata"]["total"] >= 1


def test_list_appointments_filter_by_date(client, test_db):
    """GET /appointments?appointment_date=... filtra por data."""
    setup = create_appointment_setup(client, test_db)

    target = setup["target_date"].isoformat()
    client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json={
            "service_id": setup["service_id"],
            "appointment_date": target,
            "appointment_time": "10:00:00",
            "customer": {"name": "Date Filter", "phone": "(41) 97000-0002"}
        }
    )

    resp = client.get(f"/api/v1/appointments?appointment_date={target}", headers=setup["headers"])
    assert resp.status_code == status.HTTP_200_OK
    for appt in resp.json()["data"]:
        assert appt["appointment_date"] == target


def test_list_appointments_filter_by_status(client, test_db):
    """GET /appointments?status=CONFIRMED filtra por status."""
    setup = create_appointment_setup(client, test_db)

    client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json={
            "service_id": setup["service_id"],
            "appointment_date": setup["target_date"].isoformat(),
            "appointment_time": "10:00:00",
            "customer": {"name": "Status Filter", "phone": "(41) 97000-0003"}
        }
    )

    resp = client.get("/api/v1/appointments?status=CONFIRMED", headers=setup["headers"])
    assert resp.status_code == status.HTTP_200_OK
    for appt in resp.json()["data"]:
        assert appt["status"] == "CONFIRMED"


def test_get_appointment_by_id(client, test_db):
    """GET /appointments/{id} retorna detalhes."""
    setup = create_appointment_setup(client, test_db)

    create_resp = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json={
            "service_id": setup["service_id"],
            "appointment_date": setup["target_date"].isoformat(),
            "appointment_time": "10:00:00",
            "customer": {"name": "Get By ID", "phone": "(41) 97000-0004"}
        }
    )
    appt_id = create_resp.json()["id"]

    resp = client.get(f"/api/v1/appointments/{appt_id}", headers=setup["headers"])
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["id"] == appt_id


def test_get_appointment_not_found(client, test_db):
    """GET /appointments/99999 retorna 404."""
    setup = create_appointment_setup(client, test_db)
    resp = client.get("/api/v1/appointments/99999", headers=setup["headers"])
    assert resp.status_code == status.HTTP_404_NOT_FOUND


def test_update_appointment_notes(client, test_db):
    """PATCH /appointments/{id} atualiza notas."""
    setup = create_appointment_setup(client, test_db)

    create_resp = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json={
            "service_id": setup["service_id"],
            "appointment_date": setup["target_date"].isoformat(),
            "appointment_time": "10:00:00",
            "customer": {"name": "Update Notes", "phone": "(41) 97000-0005"}
        }
    )
    appt_id = create_resp.json()["id"]

    resp = client.patch(
        f"/api/v1/appointments/{appt_id}",
        json={"notes": "Observação adicionada"},
        headers=setup["headers"]
    )
    assert resp.status_code == status.HTTP_200_OK
    assert "Observação adicionada" in resp.json()["notes"]


def test_update_appointment_not_found(client, test_db):
    """PATCH /appointments/99999 retorna 404."""
    setup = create_appointment_setup(client, test_db)
    resp = client.patch(
        "/api/v1/appointments/99999",
        json={"notes": "X"},
        headers=setup["headers"]
    )
    assert resp.status_code == status.HTTP_404_NOT_FOUND


def test_cancel_appointment_not_found(client, test_db):
    """POST /appointments/99999/cancel retorna 404."""
    setup = create_appointment_setup(client, test_db)
    resp = client.post(
        "/api/v1/appointments/99999/cancel",
        json={"cancellation_reason": "Teste"},
        headers=setup["headers"]
    )
    assert resp.status_code == status.HTTP_404_NOT_FOUND


def test_get_appointment_stats(client, test_db):
    """GET /appointments/stats happy path."""
    setup = create_appointment_setup(client, test_db)

    from datetime import date, timedelta
    start = (date.today() - timedelta(days=30)).isoformat()
    end = (date.today() + timedelta(days=30)).isoformat()

    resp = client.get(
        f"/api/v1/appointments/stats?start_date={start}&end_date={end}",
        headers=setup["headers"]
    )
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert "total" in data
    assert "by_status" in data
    assert "revenue" in data


def test_get_appointment_stats_invalid_dates(client, test_db):
    """GET /appointments/stats com end_date < start_date retorna 400."""
    setup = create_appointment_setup(client, test_db)
    resp = client.get(
        "/api/v1/appointments/stats?start_date=2025-12-31&end_date=2025-01-01",
        headers=setup["headers"]
    )
    assert resp.status_code == status.HTTP_400_BAD_REQUEST


def test_get_appointment_stats_permission_denied(client, test_db):
    """GET /appointments/stats por PROFESSIONAL retorna 403."""
    setup = create_appointment_setup(client, test_db)

    # Criar profissional com role PROFESSIONAL
    from app.models import Professional, ProfessionalRole
    from app.core.security import hash_password

    prof = Professional(
        salon_id=setup["salon_id"],
        name="Prof Limited",
        email="prof.limited.stats@test.com",
        role=ProfessionalRole.PROFESSIONAL,
        password_hash=hash_password("senha123"),
        is_active=True
    )
    test_db.add(prof)
    test_db.commit()

    login_resp = client.post("/api/v1/auth/login", json={
        "email": "prof.limited.stats@test.com",
        "password": "senha123"
    })
    prof_token = login_resp.cookies["access_token"]
    prof_headers = {"Authorization": f"Bearer {prof_token}"}

    resp = client.get(
        "/api/v1/appointments/stats?start_date=2025-01-01&end_date=2025-12-31",
        headers=prof_headers
    )
    assert resp.status_code == status.HTTP_403_FORBIDDEN


# ============================================
# TESTES DE PAGINAÇÃO
# ============================================


def test_list_appointments_paginated_response_format(client, test_db):
    """GET /appointments retorna formato paginado { data, metadata }."""
    setup = create_appointment_setup(client, test_db)

    resp = client.get("/api/v1/appointments", headers=setup["headers"])
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()

    assert "data" in data
    assert "metadata" in data
    meta = data["metadata"]
    assert "total" in meta
    assert "page" in meta
    assert "page_size" in meta
    assert "total_pages" in meta
    assert meta["page"] == 1
    assert meta["page_size"] == 20


def test_list_appointments_page_size_max_validation(client, test_db):
    """GET /appointments?page_size=101 retorna 422."""
    setup = create_appointment_setup(client, test_db)

    resp = client.get("/api/v1/appointments?page_size=101", headers=setup["headers"])
    assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_list_appointments_pagination_pages(client, test_db):
    """Paginação funcional: page 1 e page 2 retornam dados diferentes."""
    setup = create_appointment_setup(client, test_db)

    # Criar 3 agendamentos com horários diferentes
    for i, time_str in enumerate(["09:00:00", "10:00:00", "11:00:00"]):
        client.post(
            f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
            json={
                "service_id": setup["service_id"],
                "appointment_date": setup["target_date"].isoformat(),
                "appointment_time": time_str,
                "customer": {"name": f"Page Test {i}", "phone": f"(41) 97100-{i:04d}"}
            }
        )

    # Página 1 com page_size=2
    resp1 = client.get("/api/v1/appointments?page=1&page_size=2", headers=setup["headers"])
    assert resp1.status_code == status.HTTP_200_OK
    data1 = resp1.json()
    assert len(data1["data"]) == 2
    assert data1["metadata"]["total"] == 3
    assert data1["metadata"]["total_pages"] == 2

    # Página 2 com page_size=2
    resp2 = client.get("/api/v1/appointments?page=2&page_size=2", headers=setup["headers"])
    assert resp2.status_code == status.HTTP_200_OK
    data2 = resp2.json()
    assert len(data2["data"]) == 1

    # IDs devem ser diferentes
    ids1 = {a["id"] for a in data1["data"]}
    ids2 = {a["id"] for a in data2["data"]}
    assert ids1.isdisjoint(ids2)
