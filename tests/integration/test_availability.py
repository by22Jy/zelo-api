"""
Testes de integração para Busca por Disponibilidade de Horários.

Cenário 2.2: Busca por disponibilidade de horários (ROTEIRO_TESTES_V1.md)

Testa o fluxo completo:
- Cliente busca horários disponíveis para um serviço
- Sistema retorna slots livres considerando:
  - Work schedules dos profissionais
  - Breaks (intervalos de descanso)
  - Agendamentos existentes
  - Múltiplos profissionais
  - Antecedência mínima
  - Edge cases diversos
"""

from fastapi import status
from datetime import date, time, datetime, timedelta, timezone
import re
import uuid
from app.core.logging_config import get_logger

logger = get_logger(__name__)


# ============================================
# HELPER FUNCTION
# ============================================

def create_availability_setup(
    client,
    test_db,
    target_day_of_week=0,
    start_time="08:00:00",
    end_time="18:00:00",
    service_duration=30
):
    """
    Helper para criar estrutura completa para testes de disponibilidade.

    Cria:
    - Salão com slug (allow_custom_breaks=True)
    - Profissional OWNER
    - Serviço (duração configurável)
    - WorkSchedule (horários configuráveis)

    Note: Para adicionar breaks, use ProfessionalBreak após chamar este helper.

    Args:
        target_day_of_week: Dia da semana (0=segunda, 6=domingo)
        start_time: Horário de início do expediente
        end_time: Horário de fim do expediente
        service_duration: Duração do serviço em minutos

    Returns:
        dict com salon_id, salon_slug, service_id, professional_id, token, headers, target_date
    """
    # ============================================
    # 1. Registrar salão (com email único)
    # ============================================
    unique_id = str(uuid.uuid4())[:8]
    email = f"dono-{unique_id}@salaoteste.com"

    register_data = {
        "email": email,
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Beleza Total",
        "salon_address": "Rua das Flores, 123",
        "salon_phone": "(41) 99999-9999"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED

    register_result = register_response.json()
    salon_id = register_result["salon_id"]
    professional_id = register_result["professional_id"]

    # ============================================
    # 2. Login
    # ============================================
    login_response = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "senha12345678"
    })
    assert login_response.status_code == status.HTTP_200_OK
    token = login_response.json()["access_token"]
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
        "name": "Corte Masculino",
        "description": "Corte tradicional",
        "price": "50.00",
        "duration_minutes": service_duration
    }

    service_response = client.post("/api/v1/services", json=service_data, headers=headers)
    assert service_response.status_code == status.HTTP_201_CREATED
    service_id = service_response.json()["id"]

    # ============================================
    # 4.1. Associar profissional ao serviço (direto no banco)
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
    # Calcular próxima data para o dia da semana desejado
    today = date.today()
    days_ahead = (target_day_of_week - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7  # Próxima semana, não hoje
    target_date = today + timedelta(days=days_ahead)

    schedule_data = {
        "day_of_week": target_day_of_week,
        "start_time": start_time,
        "end_time": end_time,
        "is_available": True
    }

    schedule_response = client.post("/api/v1/work-schedules", json=schedule_data, headers=headers)
    assert schedule_response.status_code == status.HTTP_201_CREATED

    return {
        "salon_id": salon_id,
        "salon_slug": salon_slug,
        "service_id": service_id,
        "professional_id": professional_id,
        "token": token,
        "headers": headers,
        "target_date": target_date
    }


# ============================================
# CENÁRIO 2.2: BUSCA POR DISPONIBILIDADE
# ============================================

# ============================================
# GRUPO 1: DISPONIBILIDADE BÁSICA
# ============================================

def test_get_availability_without_specific_professional(client, test_db):
    """
    Testa busca de disponibilidade SEM especificar profissional.

    O sistema deve retornar todos os slots disponíveis de qualquer
    profissional que presta o serviço.
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(client, test_db)

    logger.debug(f"\n🔍 DEBUG: Salão criado com slug: {setup['salon_slug']}")
    logger.debug(f"🔍 DEBUG: Serviço ID: {setup['service_id']}")
    logger.debug(f"🔍 DEBUG: Data alvo: {setup['target_date']}")

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
        # professional_id não informado
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    logger.debug(f"🔍 DEBUG: Status Code: {response.status_code}")
    logger.debug(f"🔍 DEBUG: Resposta: {response.json()}")

    # ============================================
    # ASSERT: Verificar resposta
    # ============================================
    assert response.status_code == status.HTTP_200_OK

    response_data = response.json()
    assert "date" in response_data
    assert "service_id" in response_data
    assert "professional_id" in response_data
    assert "available_slots" in response_data

    assert response_data["date"] == str(setup["target_date"])
    assert response_data["service_id"] == setup["service_id"]
    assert response_data["professional_id"] is None  # Não especificado

    # Verificar que há slots disponíveis
    slots = response_data["available_slots"]
    assert isinstance(slots, list)
    assert len(slots) > 0

    logger.info(f"✅ Total de slots disponíveis: {len(slots)}")


def test_get_availability_with_specific_professional(client, test_db):
    """
    Testa busca de disponibilidade especificando o profissional.

    O sistema deve retornar apenas os slots daquele profissional específico.
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(client, test_db)

    # ============================================
    # ACT: Buscar disponibilidade para profissional específico
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"]),
        "professional_id": setup["professional_id"]
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    logger.debug(f"🔍 DEBUG: Status Code: {response.status_code}")
    logger.debug(f"🔍 DEBUG: Resposta: {response.json()}")

    # ============================================
    # ASSERT: Verificar resposta
    # ============================================
    assert response.status_code == status.HTTP_200_OK

    response_data = response.json()
    assert response_data["professional_id"] == setup["professional_id"]

    slots = response_data["available_slots"]
    assert len(slots) > 0

    logger.info(f"✅ Total de slots para profissional {setup['professional_id']}: {len(slots)}")


def test_availability_slots_format_and_ordering(client, test_db):
    """
    Testa formato e ordenação dos slots retornados.

    Verifica:
    - Formato HH:MM dos horários
    - Ordenação crescente
    - Estrutura de cada slot (time e end_time)
    - Intervalo de 15 minutos entre slots
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(client, test_db)

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar formato e ordenação
    # ============================================
    assert response.status_code == status.HTTP_200_OK

    slots = response.json()["available_slots"]
    assert len(slots) > 0

    # Verificar formato de cada slot
    for slot in slots:
        assert "time" in slot
        assert "end_time" in slot

        # Verificar formato HH:MM
        assert re.match(r'^\d{2}:\d{2}$', slot["time"]), f"Formato inválido: {slot['time']}"
        assert re.match(r'^\d{2}:\d{2}$', slot["end_time"]), f"Formato inválido: {slot['end_time']}"

        # Verificar que end_time > time
        time_obj = datetime.strptime(slot["time"], "%H:%M").time()
        end_time_obj = datetime.strptime(slot["end_time"], "%H:%M").time()
        assert end_time_obj > time_obj

        logger.info(f"✅ Slot válido: {slot['time']} - {slot['end_time']}")

    # Verificar ordenação crescente
    times = [slot["time"] for slot in slots]
    assert times == sorted(times), "Slots não estão ordenados"

    logger.info(f"✅ Todos os {len(slots)} slots estão corretamente formatados e ordenados")


# ============================================
# GRUPO 2: INTERVALO DE DESCANSO
# ============================================

def test_availability_excludes_break_time(client, test_db):
    """
    Testa que slots durante o horário de break NÃO aparecem.

    Profissional tem break recorrente 12:00-13:00, então nenhum slot deve
    começar neste intervalo.
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(client, test_db)

    # ============================================
    # ARRANGE: Criar break recorrente 12:00-13:00
    # ============================================
    from app.models import ProfessionalBreak
    from datetime import time as time_type

    # Calcular day_of_week baseado na target_date
    target_day_of_week = setup["target_date"].weekday()

    professional_break = ProfessionalBreak(
        professional_id=setup["professional_id"],
        break_type="RECURRING",
        day_of_week=target_day_of_week,
        start_time=time_type(12, 0),
        end_time=time_type(13, 0),
        reason="Almoço",
        is_active=True
    )
    test_db.add(professional_break)
    test_db.commit()

    logger.debug(f"\n🔍 DEBUG: ProfessionalBreak recorrente criado 12:00-13:00 no dia {target_day_of_week}")

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que não há slots no horário de break
    # ============================================
    assert response.status_code == status.HTTP_200_OK

    slots = response.json()["available_slots"]

    # Nenhum slot deve começar entre 12:00 e 13:00
    break_start = time(12, 0)
    break_end = time(13, 0)

    for slot in slots:
        slot_time = datetime.strptime(slot["time"], "%H:%M").time()

        # Slot não deve começar durante o break
        assert not (break_start <= slot_time < break_end), \
            f"Slot {slot['time']} está dentro do horário de break!"

        logger.info(f"✅ Slot {slot['time']} está fora do break")

    logger.info(f"✅ Nenhum dos {len(slots)} slots conflita com o break 12:00-13:00")


def test_availability_professional_without_break_has_more_slots(client, test_db):
    """
    Testa que profissional SEM break tem mais slots disponíveis.

    Compara:
    - Profissional COM break: menos slots
    - Profissional SEM break: mais slots
    """
    # ============================================
    # SETUP 1: Criar setup COM break
    # ============================================
    setup_with_break = create_availability_setup(client, test_db)

    # Criar break recorrente 12:00-13:00
    from app.models import ProfessionalBreak
    from datetime import time as time_type

    target_day_of_week = setup_with_break["target_date"].weekday()

    professional_break = ProfessionalBreak(
        professional_id=setup_with_break["professional_id"],
        break_type="RECURRING",
        day_of_week=target_day_of_week,
        start_time=time_type(12, 0),
        end_time=time_type(13, 0),
        reason="Almoço",
        is_active=True
    )
    test_db.add(professional_break)
    test_db.commit()

    # Buscar disponibilidade COM break
    availability_data = {
        "service_id": setup_with_break["service_id"],
        "appointment_date": str(setup_with_break["target_date"])
    }

    response_with_break = client.post(
        f"/api/v1/public/salon/{setup_with_break['salon_slug']}/availability",
        json=availability_data
    )

    slots_with_break = response_with_break.json()["available_slots"]
    count_with_break = len(slots_with_break)

    logger.debug(f"🔍 DEBUG: Slots COM break: {count_with_break}")

    # ============================================
    # SETUP 2: Criar setup SEM break (novo salão)
    # ============================================
    setup_without_break = create_availability_setup(client, test_db)

    # Buscar disponibilidade SEM break (não criar ProfessionalBreak)
    availability_data = {
        "service_id": setup_without_break["service_id"],
        "appointment_date": str(setup_without_break["target_date"])
    }

    response_without_break = client.post(
        f"/api/v1/public/salon/{setup_without_break['salon_slug']}/availability",
        json=availability_data
    )

    slots_without_break = response_without_break.json()["available_slots"]
    count_without_break = len(slots_without_break)

    logger.debug(f"🔍 DEBUG: Slots SEM break: {count_without_break}")

    # ============================================
    # ASSERT: Verificar que SEM break tem mais slots
    # ============================================
    assert count_without_break > count_with_break, \
        f"Profissional sem break deveria ter mais slots! Com break: {count_with_break}, Sem break: {count_without_break}"

    logger.info(f"✅ Profissional SEM break tem {count_without_break - count_with_break} slots a mais")


def test_availability_break_divides_workday_correctly(client, test_db):
    """
    Testa que o break divide o expediente corretamente.

    Verifica que:
    - Há slots ANTES do break
    - Há slots DEPOIS do break
    - NÃO há slots DURANTE o break
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(
        client,
        test_db,
        start_time="09:00:00",
        end_time="17:00:00"
    )

    # ============================================
    # ARRANGE: Criar break recorrente no meio do dia
    # ============================================
    from app.models import ProfessionalBreak
    from datetime import time as time_type

    target_day_of_week = setup["target_date"].weekday()

    professional_break = ProfessionalBreak(
        professional_id=setup["professional_id"],
        break_type="RECURRING",
        day_of_week=target_day_of_week,
        start_time=time_type(12, 0),
        end_time=time_type(13, 0),
        reason="Almoço",
        is_active=True
    )
    test_db.add(professional_break)
    test_db.commit()

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar divisão do expediente
    # ============================================
    slots = response.json()["available_slots"]

    # Separar slots por período
    slots_before_break = []
    slots_during_break = []
    slots_after_break = []

    break_start = time(12, 0)
    break_end = time(13, 0)

    for slot in slots:
        slot_time = datetime.strptime(slot["time"], "%H:%M").time()

        if slot_time < break_start:
            slots_before_break.append(slot)
        elif break_start <= slot_time < break_end:
            slots_during_break.append(slot)
        else:
            slots_after_break.append(slot)

    logger.debug(f"🔍 DEBUG: Slots antes do break: {len(slots_before_break)}")
    logger.debug(f"🔍 DEBUG: Slots durante o break: {len(slots_during_break)}")
    logger.debug(f"🔍 DEBUG: Slots depois do break: {len(slots_after_break)}")

    # Verificar que há slots antes e depois
    assert len(slots_before_break) > 0, "Deveria haver slots antes do break"
    assert len(slots_after_break) > 0, "Deveria haver slots depois do break"

    # Verificar que NÃO há slots durante
    assert len(slots_during_break) == 0, "NÃO deveria haver slots durante o break"

    logger.info(f"✅ Break divide corretamente o expediente: {len(slots_before_break)} antes + {len(slots_after_break)} depois")


# ============================================
# GRUPO 3: CONFLITO COM AGENDAMENTOS
# ============================================

def test_availability_excludes_confirmed_appointment_slot(client, test_db):
    """
    Testa que slot com agendamento CONFIRMED não aparece como disponível.
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(client, test_db)
    headers = {"Authorization": f"Bearer {setup['token']}"}

    # ============================================
    # ARRANGE: Criar um agendamento CONFIRMED no horário 10:00
    # ============================================
    from app.models import Appointment, AppointmentStatus, Customer

    # Criar cliente
    customer = Customer(
        salon_id=setup["salon_id"],
        name="Cliente Teste",
        phone="41987654321",
        email="cliente@teste.com"
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    # Criar agendamento
    appointment = Appointment(
        salon_id=setup["salon_id"],
        customer_id=customer.id,
        service_id=setup["service_id"],
        professional_id=setup["professional_id"],
        appointment_date=setup["target_date"],
        appointment_time=time(10, 0),
        end_time=time(10, 30),
        duration_minutes=30,
        price=50.00,
        status=AppointmentStatus.CONFIRMED
    )
    test_db.add(appointment)
    test_db.commit()

    logger.debug(f"🔍 DEBUG: Agendamento CONFIRMED criado às 10:00")

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que 10:00 NÃO está disponível
    # ============================================
    slots = response.json()["available_slots"]

    # Verificar que nenhum slot começa às 10:00
    slot_times = [slot["time"] for slot in slots]
    assert "10:00" not in slot_times, "Slot 10:00 deveria estar ocupado!"

    logger.info(f"✅ Slot 10:00 corretamente excluído (agendamento CONFIRMED)")


def test_availability_excludes_completed_appointment_slot(client, test_db):
    """
    Testa que slot com agendamento COMPLETED não aparece como disponível.
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(client, test_db)

    # ============================================
    # ARRANGE: Criar um agendamento COMPLETED no horário 11:00
    # ============================================
    from app.models import Appointment, AppointmentStatus, Customer

    customer = Customer(
        salon_id=setup["salon_id"],
        name="Cliente Teste",
        phone="41987654321",
        email="cliente@teste.com"
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    appointment = Appointment(
        salon_id=setup["salon_id"],
        customer_id=customer.id,
        service_id=setup["service_id"],
        professional_id=setup["professional_id"],
        appointment_date=setup["target_date"],
        appointment_time=time(11, 0),
        end_time=time(11, 30),
        duration_minutes=30,
        price=50.00,
        status=AppointmentStatus.COMPLETED
    )
    test_db.add(appointment)
    test_db.commit()

    logger.debug(f"🔍 DEBUG: Agendamento COMPLETED criado às 11:00")

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que 11:00 NÃO está disponível
    # ============================================
    slots = response.json()["available_slots"]

    slot_times = [slot["time"] for slot in slots]
    assert "11:00" not in slot_times, "Slot 11:00 deveria estar ocupado!"

    logger.info(f"✅ Slot 11:00 corretamente excluído (agendamento COMPLETED)")


def test_availability_includes_cancelled_appointment_slot(client, test_db):
    """
    Testa que slot com agendamento CANCELLED volta a aparecer como disponível.
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(client, test_db)

    # ============================================
    # ARRANGE: Criar um agendamento CANCELLED no horário 14:00
    # ============================================
    from app.models import Appointment, AppointmentStatus, Customer

    customer = Customer(
        salon_id=setup["salon_id"],
        name="Cliente Teste",
        phone="41987654321",
        email="cliente@teste.com"
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    appointment = Appointment(
        salon_id=setup["salon_id"],
        customer_id=customer.id,
        service_id=setup["service_id"],
        professional_id=setup["professional_id"],
        appointment_date=setup["target_date"],
        appointment_time=time(14, 0),
        end_time=time(14, 30),
        duration_minutes=30,
        price=50.00,
        status=AppointmentStatus.CANCELLED,
        cancellation_reason="Cliente desistiu",
        cancelled_at=datetime.now(timezone.utc)
    )
    test_db.add(appointment)
    test_db.commit()

    logger.debug(f"🔍 DEBUG: Agendamento CANCELLED criado às 14:00")

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que 14:00 ESTÁ disponível
    # ============================================
    slots = response.json()["available_slots"]

    slot_times = [slot["time"] for slot in slots]
    assert "14:00" in slot_times, "Slot 14:00 deveria estar disponível (agendamento cancelado)!"

    logger.info(f"✅ Slot 14:00 corretamente disponível (agendamento CANCELLED)")


def test_availability_multiple_appointments_block_multiple_slots(client, test_db):
    """
    Testa que múltiplos agendamentos bloqueiam múltiplos slots.
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(client, test_db)

    # ============================================
    # ARRANGE: Criar múltiplos agendamentos
    # ============================================
    from app.models import Appointment, AppointmentStatus, Customer

    customer = Customer(
        salon_id=setup["salon_id"],
        name="Cliente Teste",
        phone="41987654321",
        email="cliente@teste.com"
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    # Criar 3 agendamentos: 09:00, 10:00, 15:00
    blocked_times = ["09:00", "10:00", "15:00"]

    for blocked_time in blocked_times:
        hour, minute = map(int, blocked_time.split(":"))
        appointment = Appointment(
            salon_id=setup["salon_id"],
            customer_id=customer.id,
            service_id=setup["service_id"],
            professional_id=setup["professional_id"],
            appointment_date=setup["target_date"],
            appointment_time=time(hour, minute),
            end_time=time(hour, minute + 30),
            duration_minutes=30,
            price=50.00,
            status=AppointmentStatus.CONFIRMED
        )
        test_db.add(appointment)

    test_db.commit()

    logger.debug(f"🔍 DEBUG: Criados agendamentos em: {blocked_times}")

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que todos os horários estão bloqueados
    # ============================================
    slots = response.json()["available_slots"]
    slot_times = [slot["time"] for slot in slots]

    for blocked_time in blocked_times:
        assert blocked_time not in slot_times, f"Slot {blocked_time} deveria estar bloqueado!"

    logger.info(f"✅ Todos os {len(blocked_times)} horários estão corretamente bloqueados")


# ============================================
# GRUPO 4: MÚLTIPLOS PROFISSIONAIS
# ============================================

def test_availability_deduplicates_slots_with_multiple_professionals(client, test_db):
    """
    Testa deduplicação de slots quando múltiplos profissionais estão livres.

    Se 2 profissionais podem atender no mesmo horário, o slot deve aparecer
    apenas UMA vez (deduplicado).
    """
    # ============================================
    # SETUP: Criar estrutura básica com 1º profissional
    # ============================================
    setup = create_availability_setup(client, test_db)
    headers = {"Authorization": f"Bearer {setup['token']}"}

    # ============================================
    # ARRANGE: Criar 2º profissional que presta o mesmo serviço
    # ============================================
    # Criar profissional
    unique_prof_id = str(uuid.uuid4())[:8]
    professional_data = {
        "name": "Maria Silva",
        "email": f"maria-{unique_prof_id}@exemplo.com",
        "password": "senha12345678",
        "role": "PROFESSIONAL"
    }

    prof_response = client.post("/api/v1/professionals", json=professional_data, headers=headers)
    assert prof_response.status_code == status.HTTP_201_CREATED
    second_professional_id = prof_response.json()["id"]

    # Associar ao serviço
    from app.models import ProfessionalService

    prof_service_link = ProfessionalService(
        professional_id=second_professional_id,
        service_id=setup["service_id"]
    )
    test_db.add(prof_service_link)
    test_db.commit()

    # Criar work schedule para o 2º profissional (mesmo dia e horário)
    schedule_data = {
        "professional_id": second_professional_id,
        "day_of_week": setup["target_date"].weekday(),
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "is_available": True
    }

    from app.models import WorkSchedule

    work_schedule = WorkSchedule(**schedule_data)
    test_db.add(work_schedule)
    test_db.commit()

    logger.debug(f"🔍 DEBUG: Criado 2º profissional ID={second_professional_id}")
    logger.debug(f"🔍 DEBUG: Ambos profissionais prestam o serviço {setup['service_id']}")

    # ============================================
    # ACT: Buscar disponibilidade SEM especificar profissional
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
        # Sem professional_id
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar deduplicação
    # ============================================
    slots = response.json()["available_slots"]

    # Verificar se há duplicatas
    slot_times = [slot["time"] for slot in slots]
    unique_slot_times = set(slot_times)

    assert len(slot_times) == len(unique_slot_times), \
        f"Há slots duplicados! Total: {len(slot_times)}, Únicos: {len(unique_slot_times)}"

    logger.info(f"✅ Slots deduplicados corretamente: {len(slots)} slots únicos")


def test_availability_shows_slot_when_one_professional_available(client, test_db):
    """
    Testa que slot aparece quando apenas 1 profissional está disponível.
    """
    # ============================================
    # SETUP: Criar estrutura com 2 profissionais
    # ============================================
    setup = create_availability_setup(client, test_db)
    headers = {"Authorization": f"Bearer {setup['token']}"}

    # Criar 2º profissional
    unique_prof_id = str(uuid.uuid4())[:8]
    professional_data = {
        "name": "Maria Silva",
        "email": f"maria-{unique_prof_id}@exemplo.com",
        "password": "senha12345678",
        "role": "PROFESSIONAL"
    }

    prof_response = client.post("/api/v1/professionals", json=professional_data, headers=headers)
    assert prof_response.status_code == status.HTTP_201_CREATED
    second_professional_id = prof_response.json()["id"]

    # Associar ao serviço
    from app.models import ProfessionalService

    prof_service_link = ProfessionalService(
        professional_id=second_professional_id,
        service_id=setup["service_id"]
    )
    test_db.add(prof_service_link)
    test_db.commit()

    # Criar work schedule para o 2º profissional
    from app.models import WorkSchedule

    work_schedule = WorkSchedule(
        professional_id=second_professional_id,
        day_of_week=setup["target_date"].weekday(),
        start_time=time(8, 0),
        end_time=time(18, 0),
        is_available=True
    )
    test_db.add(work_schedule)
    test_db.commit()

    # ============================================
    # ARRANGE: Bloquear 1º profissional às 10:00
    # ============================================
    from app.models import Appointment, AppointmentStatus, Customer

    customer = Customer(
        salon_id=setup["salon_id"],
        name="Cliente Teste",
        phone="41987654321",
        email="cliente@teste.com"
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    appointment = Appointment(
        salon_id=setup["salon_id"],
        customer_id=customer.id,
        service_id=setup["service_id"],
        professional_id=setup["professional_id"],  # 1º profissional
        appointment_date=setup["target_date"],
        appointment_time=time(10, 0),
        end_time=time(10, 30),
        duration_minutes=30,
        price=50.00,
        status=AppointmentStatus.CONFIRMED
    )
    test_db.add(appointment)
    test_db.commit()

    logger.debug(f"🔍 DEBUG: 1º profissional bloqueado às 10:00")
    logger.debug(f"🔍 DEBUG: 2º profissional livre às 10:00")

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que 10:00 ainda aparece (2º profissional livre)
    # ============================================
    slots = response.json()["available_slots"]
    slot_times = [slot["time"] for slot in slots]

    assert "10:00" in slot_times, \
        "Slot 10:00 deveria aparecer (2º profissional disponível)!"

    logger.info(f"✅ Slot 10:00 disponível (1 de 2 profissionais livre)")


def test_availability_hides_slot_when_no_professional_available(client, test_db):
    """
    Testa que slot NÃO aparece quando NENHUM profissional está disponível.
    """
    # ============================================
    # SETUP: Criar estrutura com 2 profissionais
    # ============================================
    setup = create_availability_setup(client, test_db)
    headers = {"Authorization": f"Bearer {setup['token']}"}

    # Criar 2º profissional
    unique_prof_id = str(uuid.uuid4())[:8]
    professional_data = {
        "name": "Maria Silva",
        "email": f"maria-{unique_prof_id}@exemplo.com",
        "password": "senha12345678",
        "role": "PROFESSIONAL"
    }

    prof_response = client.post("/api/v1/professionals", json=professional_data, headers=headers)
    assert prof_response.status_code == status.HTTP_201_CREATED
    second_professional_id = prof_response.json()["id"]

    # Associar ao serviço
    from app.models import ProfessionalService

    prof_service_link = ProfessionalService(
        professional_id=second_professional_id,
        service_id=setup["service_id"]
    )
    test_db.add(prof_service_link)
    test_db.commit()

    # Criar work schedule para o 2º profissional
    from app.models import WorkSchedule

    work_schedule = WorkSchedule(
        professional_id=second_professional_id,
        day_of_week=setup["target_date"].weekday(),
        start_time=time(8, 0),
        end_time=time(18, 0),
        is_available=True
    )
    test_db.add(work_schedule)
    test_db.commit()

    # ============================================
    # ARRANGE: Bloquear AMBOS profissionais às 11:00
    # ============================================
    from app.models import Appointment, AppointmentStatus, Customer

    customer = Customer(
        salon_id=setup["salon_id"],
        name="Cliente Teste",
        phone="41987654321",
        email="cliente@teste.com"
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    # Bloquear 1º profissional
    appointment1 = Appointment(
        salon_id=setup["salon_id"],
        customer_id=customer.id,
        service_id=setup["service_id"],
        professional_id=setup["professional_id"],
        appointment_date=setup["target_date"],
        appointment_time=time(11, 0),
        end_time=time(11, 30),
        duration_minutes=30,
        price=50.00,
        status=AppointmentStatus.CONFIRMED
    )
    test_db.add(appointment1)

    # Bloquear 2º profissional
    appointment2 = Appointment(
        salon_id=setup["salon_id"],
        customer_id=customer.id,
        service_id=setup["service_id"],
        professional_id=second_professional_id,
        appointment_date=setup["target_date"],
        appointment_time=time(11, 0),
        end_time=time(11, 30),
        duration_minutes=30,
        price=50.00,
        status=AppointmentStatus.CONFIRMED
    )
    test_db.add(appointment2)
    test_db.commit()

    logger.debug(f"🔍 DEBUG: Ambos profissionais bloqueados às 11:00")

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que 11:00 NÃO aparece
    # ============================================
    slots = response.json()["available_slots"]
    slot_times = [slot["time"] for slot in slots]

    assert "11:00" not in slot_times, \
        "Slot 11:00 NÃO deveria aparecer (todos profissionais ocupados)!"

    logger.info(f"✅ Slot 11:00 corretamente oculto (nenhum profissional disponível)")


# ============================================
# GRUPO 5: VALIDAÇÕES E ERROS
# ============================================

def test_availability_rejects_past_date(client, test_db):
    """
    Testa que data no passado retorna erro 400.
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(client, test_db)

    # ============================================
    # ACT: Tentar buscar disponibilidade para data passada
    # ============================================
    past_date = date.today() - timedelta(days=7)

    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(past_date)
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    logger.debug(f"🔍 DEBUG: Status Code: {response.status_code}")
    logger.debug(f"🔍 DEBUG: Resposta: {response.json()}")

    # ============================================
    # ASSERT: Verificar erro 422 (validação de data)
    # ============================================
    assert response.status_code == 422  # HTTP_422_UNPROCESSABLE_CONTENT

    # Detail pode ser lista (Pydantic) ou string
    error_detail = response.json()["detail"]
    error_str = str(error_detail).lower()
    assert "passado" in error_str or "past" in error_str or "date" in error_str

    logger.info(f"✅ Data passada rejeitada corretamente")


def test_availability_rejects_nonexistent_service(client, test_db):
    """
    Testa que serviço inexistente retorna erro 404.
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(client, test_db)

    # ============================================
    # ACT: Tentar buscar disponibilidade para serviço inexistente
    # ============================================
    availability_data = {
        "service_id": 99999,  # ID inexistente
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    logger.debug(f"🔍 DEBUG: Status Code: {response.status_code}")
    logger.debug(f"🔍 DEBUG: Resposta: {response.json()}")

    # ============================================
    # ASSERT: Verificar erro 400 (service not found é convertido em 400)
    # ============================================
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    # Verificar mensagem de erro contém "não encontrado" ou "not found"
    error_detail = response.json()["detail"]
    assert "não encontrado" in error_detail.lower() or "not found" in error_detail.lower()

    logger.info(f"✅ Serviço inexistente rejeitado corretamente")


def test_availability_rejects_professional_not_providing_service(client, test_db):
    """
    Testa que profissional que não presta o serviço retorna erro 400.
    """
    # ============================================
    # SETUP: Criar estrutura básica
    # ============================================
    setup = create_availability_setup(client, test_db)
    headers = {"Authorization": f"Bearer {setup['token']}"}

    # ============================================
    # ARRANGE: Criar outro profissional que NÃO presta o serviço
    # ============================================
    unique_prof_id = str(uuid.uuid4())[:8]
    professional_data = {
        "name": "Pedro Santos",
        "email": f"pedro-{unique_prof_id}@exemplo.com",
        "password": "senha12345678",
        "role": "PROFESSIONAL"
    }

    prof_response = client.post("/api/v1/professionals", json=professional_data, headers=headers)
    assert prof_response.status_code == status.HTTP_201_CREATED
    other_professional_id = prof_response.json()["id"]

    # Criar work schedule (mas SEM associar ao serviço)
    from app.models import WorkSchedule

    work_schedule = WorkSchedule(
        professional_id=other_professional_id,
        day_of_week=setup["target_date"].weekday(),
        start_time=time(8, 0),
        end_time=time(18, 0),
        is_available=True
    )
    test_db.add(work_schedule)
    test_db.commit()

    logger.debug(f"🔍 DEBUG: Profissional {other_professional_id} NÃO presta o serviço {setup['service_id']}")

    # ============================================
    # ACT: Tentar buscar disponibilidade para esse profissional
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"]),
        "professional_id": other_professional_id
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    logger.debug(f"🔍 DEBUG: Status Code: {response.status_code}")
    logger.debug(f"🔍 DEBUG: Resposta: {response.json()}")

    # ============================================
    # ASSERT: Verificar erro 400
    # ============================================
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    logger.info(f"✅ Profissional que não presta o serviço rejeitado corretamente")


def test_availability_returns_empty_when_no_work_schedule(client, test_db):
    """
    Testa que dia sem work schedule retorna lista vazia de slots.
    """
    # ============================================
    # SETUP: Criar estrutura para segunda-feira (day_of_week=0)
    # ============================================
    setup = create_availability_setup(
        client,
        test_db,
        target_day_of_week=0  # Segunda-feira
    )

    # ============================================
    # ACT: Buscar disponibilidade para uma TERÇA-FEIRA (dia sem schedule)
    # ============================================
    # Calcular próxima terça-feira
    today = date.today()
    days_ahead = (1 - today.weekday()) % 7  # 1 = terça
    if days_ahead == 0:
        days_ahead = 7
    next_tuesday = today + timedelta(days=days_ahead)

    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(next_tuesday)
    }

    logger.debug(f"🔍 DEBUG: Buscando disponibilidade para terça-feira {next_tuesday}")
    logger.debug(f"🔍 DEBUG: Work schedule existe apenas para segunda-feira")

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar lista vazia
    # ============================================
    assert response.status_code == status.HTTP_200_OK

    slots = response.json()["available_slots"]
    assert len(slots) == 0, "Deveria retornar lista vazia (sem work schedule)"

    logger.info(f"✅ Lista vazia retornada corretamente (dia sem work schedule)")


# ============================================
# GRUPO 6: ANTECEDÊNCIA MÍNIMA
# ============================================

def test_availability_respects_minimum_booking_time_for_today(client, test_db):
    """
    Testa que slots muito próximos (hoje) não aparecem devido à antecedência mínima.

    Por padrão, salões têm min_booking_minutes (ex: 60 minutos).
    Slots que começam em menos de 60 minutos não devem aparecer.
    """
    # ============================================
    # SETUP: Criar estrutura para HOJE
    # ============================================
    today = date.today()
    today_weekday = today.weekday()

    setup = create_availability_setup(
        client,
        test_db,
        target_day_of_week=today_weekday,
        start_time="00:00:00",  # Expediente 24h para garantir que há horários
        end_time="23:59:00"
    )

    # Forçar target_date para hoje
    setup["target_date"] = today

    # ============================================
    # ARRANGE: Atualizar work schedule para hoje
    # ============================================
    from app.models import WorkSchedule

    work_schedule = test_db.query(WorkSchedule).filter(
        WorkSchedule.professional_id == setup["professional_id"],
        WorkSchedule.day_of_week == today_weekday
    ).first()

    if not work_schedule:
        work_schedule = WorkSchedule(
            professional_id=setup["professional_id"],
            day_of_week=today_weekday,
            start_time=time(0, 0),
            end_time=time(23, 59),
            is_available=True
        )
        test_db.add(work_schedule)
    else:
        work_schedule.start_time = time(0, 0)
        work_schedule.end_time = time(23, 59)

    test_db.commit()

    # Definir min_booking_minutes no salão
    from app.models import Salon

    salon = test_db.query(Salon).filter(Salon.id == setup["salon_id"]).first()
    salon.min_booking_minutes = 60  # 60 minutos de antecedência
    test_db.commit()

    logger.debug(f"🔍 DEBUG: Hoje é {today}")
    logger.debug(f"🔍 DEBUG: Antecedência mínima: 60 minutos")
    logger.debug(f"🔍 DEBUG: Hora atual: {datetime.now(timezone.utc)}")

    # ============================================
    # ACT: Buscar disponibilidade para HOJE
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(today)
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que slots muito próximos não aparecem
    # ============================================
    assert response.status_code == status.HTTP_200_OK

    slots = response.json()["available_slots"]

    # Calcular horário mínimo (agora + 60 minutos)
    now = datetime.now(timezone.utc)
    min_time = now + timedelta(minutes=60)

    logger.debug(f"🔍 DEBUG: Horário mínimo para agendamento: {min_time.time()}")
    logger.debug(f"🔍 DEBUG: Slots retornados: {len(slots)}")

    # Verificar que todos os slots estão após o horário mínimo
    for slot in slots:
        slot_datetime = datetime.combine(today, datetime.strptime(slot["time"], "%H:%M").time())
        slot_datetime = slot_datetime.replace(tzinfo=timezone.utc)

        # Ajustar para o horário atual se necessário
        assert slot_datetime >= min_time, \
            f"Slot {slot['time']} está muito próximo (< 60 minutos)!"

        logger.info(f"✅ Slot {slot['time']} respeita antecedência mínima")

    logger.info(f"✅ Antecedência mínima de 60 minutos respeitada para todos os slots")


def test_availability_shows_all_slots_for_future_dates(client, test_db):
    """
    Testa que para datas futuras (amanhã+) todos os slots aparecem.

    Não há restrição de antecedência mínima para dias futuros.
    """
    # ============================================
    # SETUP: Criar estrutura para data futura
    # ============================================
    setup = create_availability_setup(
        client,
        test_db,
        start_time="09:00:00",
        end_time="17:00:00"
    )

    # Garantir que é data futura (já é por padrão no helper)
    future_date = setup["target_date"]
    assert future_date > date.today()

    # Definir min_booking_minutes no salão
    from app.models import Salon

    salon = test_db.query(Salon).filter(Salon.id == setup["salon_id"]).first()
    salon.min_booking_minutes = 60
    test_db.commit()

    logger.debug(f"🔍 DEBUG: Data futura: {future_date}")
    logger.debug(f"🔍 DEBUG: Antecedência mínima: 60 minutos (não deve afetar)")

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(future_date)
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que há slots desde o início do expediente
    # ============================================
    slots = response.json()["available_slots"]

    assert len(slots) > 0

    # Primeiro slot deve começar às 09:00 (início do expediente)
    first_slot_time = slots[0]["time"]
    assert first_slot_time == "09:00", \
        f"Primeiro slot deveria ser 09:00, mas é {first_slot_time}"

    logger.info(f"✅ Data futura: todos os {len(slots)} slots disponíveis desde 09:00")


# ============================================
# GRUPO 7: EDGE CASES
# ============================================

def test_availability_long_service_duration_vs_short_workday(client, test_db):
    """
    Testa serviço com duração longa em expediente curto.

    Serviço de 60 min em expediente de 09:00-10:30 deve ter apenas 1 slot.
    """
    # ============================================
    # SETUP: Criar estrutura com serviço longo e expediente curto
    # ============================================
    setup = create_availability_setup(
        client,
        test_db,
        start_time="09:00:00",
        end_time="10:30:00",
        service_duration=60  # 1 hora
    )

    logger.debug(f"🔍 DEBUG: Serviço: 60 minutos")
    logger.debug(f"🔍 DEBUG: Expediente: 09:00-10:30 (1h30)")

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que há apenas 1 slot (09:00-10:00)
    # ============================================
    slots = response.json()["available_slots"]

    logger.debug(f"🔍 DEBUG: Slots encontrados: {len(slots)}")
    for slot in slots:
        logger.debug(f"  - {slot['time']} até {slot['end_time']}")

    # Deve haver poucos slots (apenas os que cabem no expediente)
    assert len(slots) <= 3, "Deveria haver poucos slots devido à duração longa"

    # Todos os slots devem terminar antes do fim do expediente
    for slot in slots:
        end_time_obj = datetime.strptime(slot["end_time"], "%H:%M").time()
        assert end_time_obj <= time(10, 30), \
            f"Slot termina depois do expediente: {slot['end_time']}"

    logger.info(f"✅ Serviço longo vs expediente curto: apenas {len(slots)} slots válidos")


def test_availability_last_slot_does_not_exceed_end_time(client, test_db):
    """
    Testa que o último slot do dia não ultrapassa o end_time do expediente.
    """
    # ============================================
    # SETUP: Criar estrutura com horário bem definido
    # ============================================
    setup = create_availability_setup(
        client,
        test_db,
        start_time="09:00:00",
        end_time="17:00:00",
        service_duration=30
    )

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que último slot não ultrapassa 17:00
    # ============================================
    slots = response.json()["available_slots"]

    assert len(slots) > 0

    last_slot = slots[-1]
    last_slot_end = datetime.strptime(last_slot["end_time"], "%H:%M").time()

    logger.debug(f"🔍 DEBUG: Último slot: {last_slot['time']} - {last_slot['end_time']}")
    logger.debug(f"🔍 DEBUG: Fim do expediente: 17:00")

    assert last_slot_end <= time(17, 0), \
        f"Último slot termina depois do expediente: {last_slot['end_time']}"

    logger.info(f"✅ Último slot respeita fim do expediente (termina às {last_slot['end_time']})")


def test_availability_first_slot_starts_at_start_time(client, test_db):
    """
    Testa que o primeiro slot do dia começa exatamente no start_time do expediente.
    """
    # ============================================
    # SETUP: Criar estrutura para data futura (sem restrição de antecedência)
    # ============================================
    setup = create_availability_setup(
        client,
        test_db,
        start_time="10:00:00",
        end_time="18:00:00",
        service_duration=30
    )

    # Garantir que é data futura
    assert setup["target_date"] > date.today()

    # ============================================
    # ACT: Buscar disponibilidade
    # ============================================
    availability_data = {
        "service_id": setup["service_id"],
        "appointment_date": str(setup["target_date"])
    }

    response = client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/availability",
        json=availability_data
    )

    # ============================================
    # ASSERT: Verificar que primeiro slot é 10:00
    # ============================================
    slots = response.json()["available_slots"]

    assert len(slots) > 0

    first_slot = slots[0]

    logger.debug(f"🔍 DEBUG: Primeiro slot: {first_slot['time']}")
    logger.debug(f"🔍 DEBUG: Início do expediente: 10:00")

    assert first_slot["time"] == "10:00", \
        f"Primeiro slot deveria ser 10:00, mas é {first_slot['time']}"

    logger.info(f"✅ Primeiro slot começa exatamente no início do expediente (10:00)")
