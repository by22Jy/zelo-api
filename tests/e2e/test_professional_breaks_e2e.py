"""
Testes E2E (End-to-End) para Professional Breaks.

Estes testes validam fluxos completos do sistema, integrando:
- Criação de breaks
- Consulta de availability
- Criação de agendamentos
- Permissões do salão

Executar com: pytest tests/e2e/test_professional_breaks_e2e.py -v
"""

from datetime import date, datetime, time, timedelta
from typing import Dict, Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.core.logging_config import get_logger
from app.models import Professional, Salon, Service, WorkSchedule
from app.models.professional_break import ProfessionalBreak
from app.models.professional_service import ProfessionalService

logger = get_logger(__name__)


client = TestClient(app)


# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def e2e_setup(client, test_db):
    """
    Setup completo para testes E2E.

    Cria:
    - Salon com allow_custom_breaks=True
    - Professional (owner) via register
    - Service
    - WorkSchedule (Segunda a Sexta, 08:00-18:00)
    - Token de autenticação

    Returns:
        Dict com: salon, professional, service, work_schedules, token, headers
    """
    # Registrar salão com OWNER
    register_data = {
        "email": "owner@e2etest.com",
        "name": "Owner E2E Test",
        "password": "senha12345678",
        "salon_name": "Salão E2E Test",
        "salon_address": "Rua E2E, 123",
        "salon_phone": "(41) 99999-0001"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == 201

    # Fazer login
    login_data = {
        "email": "owner@e2etest.com",
        "password": "senha12345678"
    }

    login_response = client.post("/api/v1/auth/login", json=login_data)
    assert login_response.status_code == 200

    token = login_response.cookies["access_token"]
    professional_id = register_response.json()["user"]["id"]
    salon_id = register_response.json()["user"]["salon_id"]

    # Atualizar salão para permitir breaks customizados
    salon = test_db.query(Salon).filter(Salon.id == salon_id).first()
    salon.allow_custom_breaks = True
    test_db.commit()
    test_db.refresh(salon)

    # Buscar professional
    professional = test_db.query(Professional).filter(Professional.id == professional_id).first()

    # Criar service
    service = Service(
        salon_id=salon.id,
        name="Haircut E2E",
        duration_minutes=60,
        price=50.0
    )
    test_db.add(service)
    test_db.flush()

    # Associar service ao professional via ProfessionalService
    prof_service = ProfessionalService(
        professional_id=professional.id,
        service_id=service.id
    )
    test_db.add(prof_service)

    # Criar work schedules (Segunda a Sexta, 08:00-18:00)
    work_schedules = []
    for day in range(5):  # 0=Monday to 4=Friday
        ws = WorkSchedule(
            professional_id=professional.id,
            day_of_week=day,
            start_time=time(8, 0),
            end_time=time(18, 0),
            is_available=True
        )
        test_db.add(ws)
        work_schedules.append(ws)

    test_db.commit()
    test_db.refresh(salon)
    test_db.refresh(professional)
    test_db.refresh(service)

    return {
        "salon": salon,
        "professional": professional,
        "service": service,
        "work_schedules": work_schedules,
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"}
    }


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================


def get_next_weekday(target_day: int) -> date:
    """
    Retorna a próxima data para o dia da semana especificado.

    Args:
        target_day: 0=Monday, 1=Tuesday, ..., 6=Sunday

    Returns:
        Data da próxima ocorrência do dia da semana
    """
    today = date.today()
    days_ahead = target_day - today.weekday()
    if days_ahead <= 0:  # Target day already happened this week
        days_ahead += 7
    return today + timedelta(days=days_ahead)


def check_availability(
    salon_slug: str,
    professional_id: int,
    service_id: int,
    target_date: date
) -> Dict[str, Any]:
    """
    Consulta disponibilidade de horários para um profissional.

    Args:
        salon_slug: Slug do salão
        professional_id: ID do profissional
        service_id: ID do serviço
        target_date: Data para consulta

    Returns:
        Response JSON com disponibilidade
    """
    response = client.post(
        f"/api/v1/public/salon/{salon_slug}/availability",
        json={
            "service_id": service_id,
            "appointment_date": target_date.isoformat(),
            "professional_id": professional_id
        }
    )
    assert response.status_code == 200, f"Erro ao consultar availability: {response.text}"
    return response.json()


def create_booking(
    salon_slug: str,
    professional_id: int,
    service_id: int,
    booking_date: date,
    booking_time: str
) -> Dict[str, Any]:
    """
    Cria um agendamento público.

    Args:
        salon_slug: Slug do salão
        professional_id: ID do profissional
        service_id: ID do serviço
        booking_date: Data do agendamento
        booking_time: Horário do agendamento (formato "HH:MM")

    Returns:
        Response do agendamento criado
    """
    response = client.post(
        f"/api/v1/public/salon/{salon_slug}/appointments",
        json={
            "service_id": service_id,
            "professional_id": professional_id,
            "appointment_date": booking_date.isoformat(),
            "appointment_time": booking_time,
            "customer": {
                "name": "Client E2E",
                "phone": "(11) 99999-9999",
                "email": "client-e2e@test.com"
            }
        }
    )
    return response


# ============================================================================
# TESTES E2E
# ============================================================================


class TestProfessionalBreaksE2E:
    """Suite de testes E2E para Professional Breaks."""

    def test_e2e_create_break_affects_availability_and_booking(self, e2e_setup):
        """
        Fluxo E2E completo: Criar Break → Verificar Availability → Agendar

        Cenário:
        1. Consultar availability (deve ter slots disponíveis)
        2. Criar break recorrente 12:00-13:00
        3. Consultar availability novamente (12:00-13:00 deve estar bloqueado)
        4. Tentar agendar em 12:30 (deve falhar)
        5. Agendar em 14:00 (deve funcionar)
        """
        setup = e2e_setup
        salon = setup["salon"]
        professional = setup["professional"]
        service = setup["service"]
        headers = setup["headers"]

        # Calcular próxima segunda-feira
        next_monday = get_next_weekday(0)  # 0 = Monday

        # ====================================================================
        # PASSO 1: Consultar availability ANTES de criar o break
        # ====================================================================
        availability_before = check_availability(
            salon.slug,
            professional.id,
            service.id,
            next_monday
        )

        # Validar que há slots disponíveis no horário 12:00-13:00
        slots_before = availability_before["available_slots"]
        slot_12_00 = next(
            (s for s in slots_before if s["time"] == "12:00"),
            None
        )
        assert slot_12_00 is not None, "Slot 12:00 deve existir antes do break"

        slot_12_30 = next(
            (s for s in slots_before if s["time"] == "12:30"),
            None
        )
        assert slot_12_30 is not None, "Slot 12:30 deve existir antes do break"

        slot_14_00 = next(
            (s for s in slots_before if s["time"] == "14:00"),
            None
        )
        assert slot_14_00 is not None, "Slot 14:00 deve existir antes do break"

        # ====================================================================
        # PASSO 2: Criar break recorrente 12:00-13:00 (segundas-feiras)
        # ====================================================================
        break_response = client.post(
            "/api/v1/professionals/me/breaks/recurring",
            json={
                "day_of_week": 0,  # Monday
                "start_time": "12:00:00",
                "end_time": "13:00:00",
                "reason": "Lunch break"
            },
            headers=headers
        )

        assert break_response.status_code == 201, f"Erro ao criar break: {break_response.text}"
        break_data = break_response.json()
        assert break_data["break_type"] == "RECURRING"
        assert break_data["day_of_week"] == 0

        # ====================================================================
        # PASSO 3: Consultar availability DEPOIS de criar o break
        # ====================================================================
        availability_after = check_availability(
            salon.slug,
            professional.id,
            service.id,
            next_monday
        )

        # Validar que slots 12:00-13:00 foram bloqueados
        slots_after = availability_after["available_slots"]

        # Slot 12:00 NÃO deve existir mais (bloqueado pelo break)
        slot_12_00_after = next(
            (s for s in slots_after if s["time"] == "12:00"),
            None
        )
        assert slot_12_00_after is None, "Slot 12:00 deve estar bloqueado pelo break"

        # Slot 12:30 NÃO deve existir mais (dentro do break 12:00-13:00)
        slot_12_30_after = next(
            (s for s in slots_after if s["time"] == "12:30"),
            None
        )
        assert slot_12_30_after is None, "Slot 12:30 deve estar bloqueado pelo break"

        # Slot 14:00 deve continuar disponível
        slot_14_00_after = next(
            (s for s in slots_after if s["time"] == "14:00"),
            None
        )
        assert slot_14_00_after is not None, "Slot 14:00 deve continuar disponível"

        # ====================================================================
        # PASSO 4: Tentar agendar em 12:30 (dentro do break) - DEVE FALHAR
        # ====================================================================
        booking_fail = create_booking(
            salon.slug,
            professional.id,
            service.id,
            next_monday,
            "12:30"
        )

        assert booking_fail.status_code == 409, f"Agendamento durante break deve falhar com 409 Conflict, recebeu: {booking_fail.status_code}"
        response_lower = booking_fail.text.lower()
        assert "disponível" in response_lower or "horário" in response_lower, f"Mensagem de erro esperada não encontrada: {booking_fail.text}"

        # ====================================================================
        # PASSO 5: Agendar em 14:00 (fora do break) - DEVE FUNCIONAR
        # ====================================================================
        booking_success = create_booking(
            salon.slug,
            professional.id,
            service.id,
            next_monday,
            "14:00"
        )

        assert booking_success.status_code in [200, 201], f"Agendamento fora do break deve funcionar: {booking_success.text}"
        booking_data = booking_success.json()
        assert booking_data["appointment_time"] == "14:00:00"
        assert booking_data["status"] == "CONFIRMED"

        logger.info("\n✅ Fluxo E2E completo validado com sucesso!")
        logger.info(f"   - Break criado: Segunda {break_data['start_time']} - {break_data['end_time']}")
        logger.info(f"   - Slots bloqueados: 12:00, 12:30")
        logger.info(f"   - Agendamento rejeitado: 12:30")
        logger.info(f"   - Agendamento criado: 14:00")

    def test_e2e_cannot_create_break_with_existing_appointment(self, e2e_setup):
        """
        Fluxo E2E: Tentar Criar Break com Agendamento Existente

        Cenário:
        1. Criar agendamento para próxima segunda 10:00
        2. Tentar criar break recorrente segunda 09:00-11:00 (conflita)
        3. Validar erro 409
        4. Criar break em outro horário 14:00-15:00 (deve funcionar)
        """
        setup = e2e_setup
        salon = setup["salon"]
        professional = setup["professional"]
        service = setup["service"]
        headers = setup["headers"]

        # Calcular próxima segunda-feira
        next_monday = get_next_weekday(0)

        # ====================================================================
        # PASSO 1: Criar agendamento para segunda 10:00
        # ====================================================================
        booking_response = create_booking(
            salon.slug,
            professional.id,
            service.id,
            next_monday,
            "10:00"
        )

        assert booking_response.status_code in [200, 201], f"Erro ao criar agendamento: {booking_response.text}"
        booking_data = booking_response.json()
        assert booking_data["appointment_time"] == "10:00:00"

        # ====================================================================
        # PASSO 2: Tentar criar break 09:00-11:00 (conflita com agendamento)
        # ====================================================================
        break_conflict = client.post(
            "/api/v1/professionals/me/breaks/recurring",
            json={
                "day_of_week": 0,  # Monday
                "start_time": "09:00:00",
                "end_time": "11:00:00",
                "reason": "Conflicting break"
            },
            headers=headers
        )

        assert break_conflict.status_code == 409, "Break conflitante deve retornar 409"
        assert "agendamento" in break_conflict.text.lower()

        # ====================================================================
        # PASSO 3: Criar break em outro horário 14:00-15:00 (sem conflito)
        # ====================================================================
        break_success = client.post(
            "/api/v1/professionals/me/breaks/recurring",
            json={
                "day_of_week": 0,  # Monday
                "start_time": "14:00:00",
                "end_time": "15:00:00",
                "reason": "Valid break"
            },
            headers=headers
        )

        assert break_success.status_code == 201, f"Break sem conflito deve funcionar: {break_success.text}"
        break_data = break_success.json()
        assert break_data["start_time"] == "14:00:00"
        assert break_data["end_time"] == "15:00:00"

        logger.info("\n✅ Fluxo de conflito com agendamento validado!")
        logger.info(f"   - Agendamento criado: {booking_data['appointment_time']}")
        logger.info(f"   - Break conflitante rejeitado: 09:00-11:00")
        logger.info(f"   - Break válido criado: {break_data['start_time']}-{break_data['end_time']}")

    def test_e2e_salon_permission_control(self, client, test_db):
        """
        Fluxo E2E: Permissão do Salão (allow_custom_breaks)

        Cenários:
        1. Salão com allow_custom_breaks=True
           - Professional cria break (sucesso)
           - Owner cria break (sucesso)
        2. Salão com allow_custom_breaks=False
           - Professional tenta criar break (falha 403)
           - Owner cria break (sucesso)
        """
        # ====================================================================
        # CENÁRIO 1: allow_custom_breaks=True
        # ====================================================================

        # Registrar salão 1 com owner
        register_salon1 = {
            "email": "owner1@permtest.com",
            "name": "Owner 1",
            "password": "senha12345678",
            "salon_name": "Salon With Permission",
            "salon_address": "Rua Perm, 123",
            "salon_phone": "(41) 99999-0001"
        }
        reg1_response = client.post("/api/v1/auth/register", json=register_salon1)
        assert reg1_response.status_code == 201

        # Login owner1
        login1 = client.post("/api/v1/auth/login", json={
            "email": "owner1@permtest.com",
            "password": "senha12345678"
        })
        owner1_token = login1.cookies["access_token"]
        salon1_id = reg1_response.json()["user"]["salon_id"]

        # Atualizar salão para permitir breaks
        salon1 = test_db.query(Salon).filter(Salon.id == salon1_id).first()
        salon1.allow_custom_breaks = True
        test_db.commit()

        # Criar professional regular no salão 1
        from app.core.security import hash_password

        prof1 = Professional(
            name="Professional 1",
            email="prof1@permtest.com",
            salon_id=salon1.id,
            role="PROFESSIONAL",
            password_hash=hash_password("senha12345678")
        )
        test_db.add(prof1)
        test_db.commit()
        test_db.refresh(prof1)

        # Login prof1 via API
        login_prof1 = client.post("/api/v1/auth/login", json={
            "email": "prof1@permtest.com",
            "password": "senha12345678"
        })
        prof1_token = login_prof1.cookies["access_token"]

        # Professional cria break (DEVE FUNCIONAR)
        prof1_break = client.post(
            "/api/v1/professionals/me/breaks/recurring",
            json={
                "day_of_week": 0,
                "start_time": "12:00:00",
                "end_time": "13:00:00",
                "reason": "Lunch"
            },
            headers={"Authorization": f"Bearer {prof1_token}"}
        )
        assert prof1_break.status_code == 201, "Professional deve poder criar break quando salão permite"

        # Owner cria break (DEVE FUNCIONAR)
        owner1_break = client.post(
            "/api/v1/professionals/me/breaks/recurring",
            json={
                "day_of_week": 1,
                "start_time": "12:00:00",
                "end_time": "13:00:00",
                "reason": "Lunch"
            },
            headers={"Authorization": f"Bearer {owner1_token}"}
        )
        assert owner1_break.status_code == 201, "Owner deve poder criar break"

        # ====================================================================
        # CENÁRIO 2: allow_custom_breaks=False
        # ====================================================================

        # Registrar salão 2 com owner
        register_salon2 = {
            "email": "owner2@permtest.com",
            "name": "Owner 2",
            "password": "senha12345678",
            "salon_name": "Salon Without Permission",
            "salon_address": "Rua NoPerm, 456",
            "salon_phone": "(41) 99999-0002"
        }
        reg2_response = client.post("/api/v1/auth/register", json=register_salon2)
        assert reg2_response.status_code == 201

        # Login owner2
        login2 = client.post("/api/v1/auth/login", json={
            "email": "owner2@permtest.com",
            "password": "senha12345678"
        })
        owner2_token = login2.cookies["access_token"]
        salon2_id = reg2_response.json()["user"]["salon_id"]

        # NÃO atualizar allow_custom_breaks (deixar False por padrão)
        salon2 = test_db.query(Salon).filter(Salon.id == salon2_id).first()
        salon2.allow_custom_breaks = False
        test_db.commit()

        # Criar professional regular no salão 2
        prof2 = Professional(
            name="Professional 2",
            email="prof2@permtest.com",
            salon_id=salon2.id,
            role="PROFESSIONAL",
            password_hash=hash_password("senha12345678")
        )
        test_db.add(prof2)
        test_db.commit()
        test_db.refresh(prof2)

        # Login prof2 via API
        login_prof2 = client.post("/api/v1/auth/login", json={
            "email": "prof2@permtest.com",
            "password": "senha12345678"
        })
        prof2_token = login_prof2.cookies["access_token"]

        # Professional tenta criar break (DEVE FALHAR 403)
        prof2_break = client.post(
            "/api/v1/professionals/me/breaks/recurring",
            json={
                "day_of_week": 0,
                "start_time": "12:00:00",
                "end_time": "13:00:00",
                "reason": "Lunch"
            },
            headers={"Authorization": f"Bearer {prof2_token}"}
        )
        assert prof2_break.status_code == 403, "Professional NÃO deve poder criar break quando salão não permite"
        assert "não permite" in prof2_break.text.lower() or "não autorizado" in prof2_break.text.lower()

        # Owner cria break (DEVE FUNCIONAR mesmo com allow_custom_breaks=False)
        owner2_break = client.post(
            "/api/v1/professionals/me/breaks/recurring",
            json={
                "day_of_week": 1,
                "start_time": "12:00:00",
                "end_time": "13:00:00",
                "reason": "Lunch"
            },
            headers={"Authorization": f"Bearer {owner2_token}"}
        )
        assert owner2_break.status_code == 201, "Owner SEMPRE deve poder criar break"

        logger.info("\n✅ Controle de permissões do salão validado!")
        logger.info("   - allow_custom_breaks=True: Professional ✅ | Owner ✅")
        logger.info("   - allow_custom_breaks=False: Professional ❌ | Owner ✅")

    def test_e2e_smoke_test_all_endpoints(self, e2e_setup):
        """
        Smoke Test: Validar todos os endpoints sequencialmente

        Testa todos os 5 endpoints do CRUD de forma sequencial:
        1. POST /recurring - Criar recorrente
        2. POST /ponctual - Criar pontual
        3. GET / - Listar breaks
        4. PUT /{id} - Atualizar break
        5. DELETE /{id} - Deletar break
        """
        setup = e2e_setup
        headers = setup["headers"]

        tomorrow = date.today() + timedelta(days=1)

        # ====================================================================
        # ENDPOINT 1: POST /recurring
        # ====================================================================
        recurring_response = client.post(
            "/api/v1/professionals/me/breaks/recurring",
            json={
                "day_of_week": 0,
                "start_time": "12:00:00",
                "end_time": "13:00:00",
                "reason": "Lunch break"
            },
            headers=headers
        )
        assert recurring_response.status_code == 201
        recurring_data = recurring_response.json()
        recurring_id = recurring_data["id"]

        # ====================================================================
        # ENDPOINT 2: POST /ponctual
        # ====================================================================
        ponctual_response = client.post(
            "/api/v1/professionals/me/breaks/ponctual",
            json={
                "break_date": tomorrow.isoformat(),
                "start_time": "15:00:00",
                "end_time": "16:00:00",
                "reason": "Doctor appointment"
            },
            headers=headers
        )
        assert ponctual_response.status_code == 201
        ponctual_data = ponctual_response.json()
        ponctual_id = ponctual_data["id"]

        # ====================================================================
        # ENDPOINT 3: GET /
        # ====================================================================
        list_response = client.get(
            "/api/v1/professionals/me/breaks",
            headers=headers
        )
        assert list_response.status_code == 200
        list_data = list_response.json()
        assert list_data["total"] == 2
        assert len(list_data["breaks"]) == 2

        # ====================================================================
        # ENDPOINT 4: PUT /{id}
        # ====================================================================
        update_response = client.put(
            f"/api/v1/professionals/me/breaks/{recurring_id}",
            json={
                "start_time": "11:00:00",
                "end_time": "12:00:00",
                "reason": "Updated lunch time"
            },
            headers=headers
        )
        assert update_response.status_code == 200
        update_data = update_response.json()
        assert update_data["start_time"] == "11:00:00"
        assert update_data["end_time"] == "12:00:00"

        # ====================================================================
        # ENDPOINT 5: DELETE /{id}
        # ====================================================================
        delete_response = client.delete(
            f"/api/v1/professionals/me/breaks/{ponctual_id}",
            headers=headers
        )
        assert delete_response.status_code == 204

        # Verificar que foi desativado (soft delete)
        list_after_delete = client.get(
            "/api/v1/professionals/me/breaks",
            headers=headers
        )
        assert list_after_delete.status_code == 200
        assert list_after_delete.json()["total"] == 1  # Apenas o recurring ativo

        # Verificar que aparece com include_inactive
        list_with_inactive = client.get(
            "/api/v1/professionals/me/breaks?include_inactive=true",
            headers=headers
        )
        assert list_with_inactive.status_code == 200
        assert list_with_inactive.json()["total"] == 2  # Ambos (1 ativo + 1 inativo)

        logger.info("\n✅ Smoke test de todos os endpoints passou!")
        logger.info("   - POST /recurring ✅")
        logger.info("   - POST /ponctual ✅")
        logger.info("   - GET / ✅")
        logger.info("   - PUT /{id} ✅")
        logger.info("   - DELETE /{id} ✅")
