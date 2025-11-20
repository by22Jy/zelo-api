"""
Teste de demonstração das novas fixtures da Fase 5.4.

Este arquivo demonstra o uso das fixtures factory criadas em conftest.py:
- create_recurring_break
- create_ponctual_break
- create_appointment_helper
"""

import pytest
from datetime import time, date, timedelta

from app.models.professional import Professional, ProfessionalRole
from app.models.salon import Salon
from app.models.professional_break import BreakType
from app.models.appointment import AppointmentStatus


# ================================================
# FIXTURES DE SETUP
# ================================================

@pytest.fixture
def salon(test_db):
    """Salão de teste"""
    salon = Salon(
        name="Salão Teste Fixtures",
        slug="salao-teste-fixtures",
        phone="11999999999",
        allow_custom_breaks=True
    )
    test_db.add(salon)
    test_db.commit()
    test_db.refresh(salon)
    return salon


@pytest.fixture
def professional(test_db, salon):
    """Profissional de teste"""
    prof = Professional(
        name="João Teste",
        email="joao@fixtures.com",
        password_hash="hashed_password",
        role=ProfessionalRole.PROFESSIONAL,
        salon_id=salon.id
    )
    test_db.add(prof)
    test_db.commit()
    test_db.refresh(prof)
    return prof


# ================================================
# TESTES DE DEMONSTRAÇÃO
# ================================================

def test_create_recurring_break_fixture(create_recurring_break, professional):
    """
    Demonstra uso da fixture create_recurring_break.

    A fixture retorna uma factory function que pode ser chamada
    múltiplas vezes no mesmo teste.
    """
    # Criar break de almoço toda segunda-feira
    lunch_break = create_recurring_break(
        professional,
        day_of_week=0,  # Segunda
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Almoço"
    )

    # Validações
    assert lunch_break.id is not None
    assert lunch_break.professional_id == professional.id
    assert lunch_break.break_type == BreakType.RECURRING
    assert lunch_break.day_of_week == 0
    assert lunch_break.start_time == time(12, 0)
    assert lunch_break.end_time == time(13, 0)
    assert lunch_break.reason == "Almoço"
    assert lunch_break.is_active is True

    # Criar múltiplos breaks no mesmo teste
    coffee_break = create_recurring_break(
        professional,
        day_of_week=0,
        start_time=time(10, 0),
        end_time=time(10, 15),
        reason="Café"
    )

    assert coffee_break.id is not None
    assert coffee_break.id != lunch_break.id  # IDs diferentes


def test_create_ponctual_break_fixture(create_ponctual_break, professional):
    """
    Demonstra uso da fixture create_ponctual_break.
    """
    # Criar break pontual para amanhã
    tomorrow = date.today() + timedelta(days=1)

    medical_break = create_ponctual_break(
        professional,
        break_date=tomorrow,
        start_time=time(14, 0),
        end_time=time(15, 0),
        reason="Consulta médica"
    )

    # Validações
    assert medical_break.id is not None
    assert medical_break.professional_id == professional.id
    assert medical_break.break_type == BreakType.PONCTUAL
    assert medical_break.break_date == tomorrow
    assert medical_break.start_time == time(14, 0)
    assert medical_break.end_time == time(15, 0)
    assert medical_break.reason == "Consulta médica"
    assert medical_break.day_of_week is None  # Pontual não tem day_of_week


def test_create_appointment_helper_fixture(
    create_appointment_helper,
    professional,
    test_db
):
    """
    Demonstra uso da fixture create_appointment_helper.

    Nota: Este teste requer que customer_id e service_id existam.
    Para simplicidade, a fixture usa IDs padrão (1).
    """
    # Criar customer e service primeiro (necessário para FK constraints)
    from app.models.customer import Customer
    from app.models.service import Service

    customer = Customer(
        name="Cliente Teste",
        phone="11988887777",
        salon_id=professional.salon_id
    )
    test_db.add(customer)

    service = Service(
        name="Corte",
        duration_minutes=30,
        price=50.0,
        salon_id=professional.salon_id
    )
    test_db.add(service)
    test_db.commit()
    test_db.refresh(customer)
    test_db.refresh(service)

    # Criar appointment usando a fixture
    next_monday = date.today() + timedelta(days=(0 - date.today().weekday() + 7) % 7)

    appointment = create_appointment_helper(
        professional,
        appointment_date=next_monday,
        appointment_time=time(10, 0),
        duration_minutes=30,
        customer_id=customer.id,
        service_id=service.id
    )

    # Validações
    assert appointment.id is not None
    assert appointment.professional_id == professional.id
    assert appointment.salon_id == professional.salon_id
    assert appointment.customer_id == customer.id
    assert appointment.service_id == service.id
    assert appointment.appointment_date == next_monday
    assert appointment.appointment_time == time(10, 0)
    assert appointment.duration_minutes == 30
    assert appointment.end_time == time(10, 30)  # Calculado automaticamente
    assert appointment.status == AppointmentStatus.CONFIRMED


def test_multiple_fixtures_together(
    create_recurring_break,
    create_ponctual_break,
    create_appointment_helper,
    professional,
    test_db
):
    """
    Demonstra uso de múltiplas fixtures juntas.

    Cenário: Criar breaks e appointment, validar que não há conflitos.
    """
    # Criar customer e service
    from app.models.customer import Customer
    from app.models.service import Service

    customer = Customer(
        name="Cliente Multi",
        phone="11977776666",
        salon_id=professional.salon_id
    )
    service = Service(
        name="Serviço Multi",
        duration_minutes=60,
        price=100.0,
        salon_id=professional.salon_id
    )
    test_db.add(customer)
    test_db.add(service)
    test_db.commit()
    test_db.refresh(customer)
    test_db.refresh(service)

    # Criar break recorrente de almoço (12-13h)
    lunch = create_recurring_break(
        professional,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0)
    )

    # Criar break pontual amanhã
    tomorrow = date.today() + timedelta(days=1)
    ponctual = create_ponctual_break(
        professional,
        break_date=tomorrow,
        start_time=time(9, 0),
        end_time=time(10, 0)
    )

    # Criar appointment em horário diferente dos breaks
    next_monday = date.today() + timedelta(days=(0 - date.today().weekday() + 7) % 7)
    appointment = create_appointment_helper(
        professional,
        appointment_date=next_monday,
        appointment_time=time(14, 0),  # Após o almoço
        duration_minutes=60,
        customer_id=customer.id,
        service_id=service.id
    )

    # Validar que todos foram criados
    assert lunch.id is not None
    assert ponctual.id is not None
    assert appointment.id is not None

    # Validar que pertencem ao mesmo profissional
    assert lunch.professional_id == professional.id
    assert ponctual.professional_id == professional.id
    assert appointment.professional_id == professional.id


def test_string_conversion_support(create_recurring_break, professional):
    """
    Demonstra que as fixtures aceitam strings para datas/horas.
    """
    # Criar break usando strings
    break_obj = create_recurring_break(
        professional,
        day_of_week=0,
        start_time="12:00:00",  # String ao invés de time object
        end_time="13:00:00",
        reason="Teste string"
    )

    assert break_obj.start_time == time(12, 0)
    assert break_obj.end_time == time(13, 0)
