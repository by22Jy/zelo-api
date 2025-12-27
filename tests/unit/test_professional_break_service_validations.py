"""
Testes unitários para validações de ProfessionalBreakService.

Cobre:
- validate_salon_permission()
- get_affected_dates_for_recurring()
- validate_no_overlap()
- validate_no_appointment_conflicts()
"""

import pytest
from datetime import date, time, timedelta
from app.services.professional_break_service import ProfessionalBreakService
from app.models.professional import Professional, ProfessionalRole
from app.models.salon import Salon
from app.models.professional_break import ProfessionalBreak, BreakType
from app.models.appointment import Appointment, AppointmentStatus
from app.models.customer import Customer
from app.models.service import Service


# ============================================
# FIXTURES
# ============================================

@pytest.fixture
def salon_allows_breaks(test_db):
    """Salão que permite intervalos customizados"""
    salon = Salon(
        name="Salão Permite",
        slug="salao-permite-test",
        phone="11999999999",
        allow_custom_breaks=True
    )
    test_db.add(salon)
    test_db.commit()
    test_db.refresh(salon)
    return salon


@pytest.fixture
def salon_denies_breaks(test_db):
    """Salão que NÃO permite intervalos customizados"""
    salon = Salon(
        name="Salão Nega",
        slug="salao-nega-test",
        phone="11888888888",
        allow_custom_breaks=False
    )
    test_db.add(salon)
    test_db.commit()
    test_db.refresh(salon)
    return salon


@pytest.fixture
def professional(test_db, salon_allows_breaks):
    """Profissional para testes"""
    prof = Professional(
        name="João",
        email="joao@teste.com",
        password_hash="hash",
        role=ProfessionalRole.PROFESSIONAL,
        salon_id=salon_allows_breaks.id
    )
    test_db.add(prof)
    test_db.commit()
    test_db.refresh(prof)
    return prof


@pytest.fixture
def customer(test_db, salon_allows_breaks):
    """Cliente para testes de agendamento"""
    cust = Customer(
        name="Maria Silva",
        phone="11987654321",
        email="maria@teste.com",
        salon_id=salon_allows_breaks.id
    )
    test_db.add(cust)
    test_db.commit()
    test_db.refresh(cust)
    return cust


@pytest.fixture
def service(test_db, salon_allows_breaks):
    """Serviço para testes de agendamento"""
    svc = Service(
        name="Corte de cabelo",
        duration_minutes=60,
        price=50.00,
        salon_id=salon_allows_breaks.id
    )
    test_db.add(svc)
    test_db.commit()
    test_db.refresh(svc)
    return svc


# ============================================
# TESTES DE PERMISSÃO (validate_salon_permission)
# ============================================

def test_validate_permission_owner_always_can(test_db, salon_denies_breaks):
    """OWNER pode criar intervalos mesmo se salão não permite"""
    owner = Professional(
        name="Owner",
        email="owner@teste.com",
        password_hash="hash",
        role=ProfessionalRole.OWNER,
        salon_id=salon_denies_breaks.id
    )
    test_db.add(owner)
    test_db.commit()

    can_create, reason = ProfessionalBreakService.validate_salon_permission(
        test_db, owner.id
    )

    assert can_create is True
    assert reason is None


def test_validate_permission_admin_always_can(test_db, salon_denies_breaks):
    """ADMIN pode criar intervalos mesmo se salão não permite"""
    admin = Professional(
        name="Admin",
        email="admin@teste.com",
        password_hash="hash",
        role=ProfessionalRole.ADMIN,
        salon_id=salon_denies_breaks.id
    )
    test_db.add(admin)
    test_db.commit()

    can_create, reason = ProfessionalBreakService.validate_salon_permission(
        test_db, admin.id
    )

    assert can_create is True
    assert reason is None


def test_validate_permission_professional_denied_if_salon_denies(
    test_db, salon_denies_breaks
):
    """PROFESSIONAL não pode criar se salão não permite"""
    professional = Professional(
        name="Professional",
        email="prof@teste.com",
        password_hash="hash",
        role=ProfessionalRole.PROFESSIONAL,
        salon_id=salon_denies_breaks.id
    )
    test_db.add(professional)
    test_db.commit()

    can_create, reason = ProfessionalBreakService.validate_salon_permission(
        test_db, professional.id
    )

    assert can_create is False
    assert "não permite" in reason.lower()


def test_validate_permission_professional_allowed_if_salon_allows(
    test_db, salon_allows_breaks
):
    """PROFESSIONAL pode criar se salão permite"""
    professional = Professional(
        name="Professional",
        email="prof2@teste.com",
        password_hash="hash",
        role=ProfessionalRole.PROFESSIONAL,
        salon_id=salon_allows_breaks.id
    )
    test_db.add(professional)
    test_db.commit()

    can_create, reason = ProfessionalBreakService.validate_salon_permission(
        test_db, professional.id
    )

    assert can_create is True
    assert reason is None


# ============================================
# TESTES DE CÁLCULO DE DATAS (get_affected_dates_for_recurring)
# ============================================

def test_get_affected_dates_returns_4_dates_by_default():
    """Retorna 4 datas por padrão"""
    dates = ProfessionalBreakService.get_affected_dates_for_recurring(
        day_of_week=0  # Segunda
    )

    assert len(dates) == 4
    assert all(isinstance(d, date) for d in dates)


def test_get_affected_dates_returns_correct_day_of_week():
    """Retorna datas do dia da semana correto"""
    dates = ProfessionalBreakService.get_affected_dates_for_recurring(
        day_of_week=0,  # Segunda (weekday=0)
        weeks_ahead=3
    )

    assert len(dates) == 3
    assert all(d.weekday() == 0 for d in dates)


def test_get_affected_dates_sequential_weeks():
    """Retorna datas em semanas sequenciais"""
    dates = ProfessionalBreakService.get_affected_dates_for_recurring(
        day_of_week=0,
        weeks_ahead=4
    )

    # Verificar que são sequenciais (7 dias de diferença)
    for i in range(len(dates) - 1):
        diff = (dates[i+1] - dates[i]).days
        assert diff == 7


# ============================================
# TESTES DE SOBREPOSIÇÃO (validate_no_overlap)
# ============================================

def test_validate_no_overlap_recurring_no_conflicts(test_db, professional):
    """Intervalo recorrente sem conflitos"""
    # Criar intervalo existente: Segunda 12-13h
    existing = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        is_active=True
    )
    test_db.add(existing)
    test_db.commit()

    # Validar novo intervalo: Segunda 14-15h (não sobrepõe)
    no_overlap, conflicting = ProfessionalBreakService.validate_no_overlap(
        test_db, professional.id,
        time(14, 0), time(15, 0),
        BreakType.RECURRING, day_of_week=0
    )

    assert no_overlap is True
    assert conflicting is None


def test_validate_no_overlap_recurring_with_conflict(test_db, professional):
    """Intervalo recorrente com conflito"""
    # Criar intervalo existente: Segunda 12-13h
    existing = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        is_active=True
    )
    test_db.add(existing)
    test_db.commit()

    # Validar novo intervalo: Segunda 12:30-13:30 (sobrepõe)
    no_overlap, conflicting = ProfessionalBreakService.validate_no_overlap(
        test_db, professional.id,
        time(12, 30), time(13, 30),
        BreakType.RECURRING, day_of_week=0
    )

    assert no_overlap is False
    assert conflicting is not None
    assert conflicting.id == existing.id


def test_validate_no_overlap_ponctual_vs_recurring(test_db, professional):
    """Intervalo pontual deve verificar recorrente do mesmo dia"""
    # Criar recorrente: Segunda 12-13h
    existing = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # Segunda
        start_time=time(12, 0),
        end_time=time(13, 0),
        is_active=True
    )
    test_db.add(existing)
    test_db.commit()

    # Validar pontual em uma segunda: 12:30-13:30 (deve conflitar)
    target_date = date(2025, 11, 17)  # Segunda
    no_overlap, conflicting = ProfessionalBreakService.validate_no_overlap(
        test_db, professional.id,
        time(12, 30), time(13, 30),
        BreakType.PONCTUAL, break_date=target_date
    )

    assert no_overlap is False
    assert conflicting is not None


# ============================================
# TESTES DE CONFLITOS COM AGENDAMENTOS (validate_no_appointment_conflicts)
# ============================================

def test_validate_no_appointment_conflicts_no_conflicts(test_db, professional, customer, service):
    """Sem agendamentos conflitantes"""
    # Criar agendamento: 15/11/2025 10-11h
    appt = Appointment(
        professional_id=professional.id,
        salon_id=professional.salon_id,
        customer_id=customer.id,
        service_id=service.id,
        appointment_date=date(2025, 11, 15),
        appointment_time=time(10, 0),
        end_time=time(11, 0),
        duration_minutes=60,
        price=50.00,
        status=AppointmentStatus.CONFIRMED
    )
    test_db.add(appt)
    test_db.commit()

    # Validar intervalo: 15/11/2025 12-13h (não conflita)
    no_conflicts, conflicts = ProfessionalBreakService.validate_no_appointment_conflicts(
        test_db, professional.id,
        time(12, 0), time(13, 0),
        [date(2025, 11, 15)]
    )

    assert no_conflicts is True
    assert len(conflicts) == 0


def test_validate_no_appointment_conflicts_with_conflict(test_db, professional, customer, service):
    """Com agendamento conflitante"""
    # Criar agendamento: 15/11/2025 10-11h
    appt = Appointment(
        professional_id=professional.id,
        salon_id=professional.salon_id,
        customer_id=customer.id,
        service_id=service.id,
        appointment_date=date(2025, 11, 15),
        appointment_time=time(10, 0),
        end_time=time(11, 0),
        duration_minutes=60,
        price=50.00,
        status=AppointmentStatus.CONFIRMED
    )
    test_db.add(appt)
    test_db.commit()

    # Validar intervalo: 15/11/2025 10:30-11:30 (conflita)
    no_conflicts, conflicts = ProfessionalBreakService.validate_no_appointment_conflicts(
        test_db, professional.id,
        time(10, 30), time(11, 30),
        [date(2025, 11, 15)]
    )

    assert no_conflicts is False
    assert len(conflicts) == 1
    assert conflicts[0].id == appt.id


# ============================================
# get_recurring_break()
# ============================================

def test_get_recurring_break_found(test_db, professional):
    """Encontra break recorrente existente"""
    # Criar intervalo recorrente para segunda-feira (0)
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Almoço",
        is_active=True
    )
    test_db.add(break_obj)
    test_db.commit()
    test_db.refresh(break_obj)

    # Buscar
    found = ProfessionalBreakService.get_recurring_break(
        test_db, professional.id, day_of_week=0
    )

    assert found is not None
    assert found.id == break_obj.id
    assert found.day_of_week == 0
    assert found.start_time == time(12, 0)
    assert found.end_time == time(13, 0)


def test_get_recurring_break_not_found(test_db, professional):
    """Retorna None quando não existe break para o dia"""
    # Criar intervalo para segunda (0), buscar terça (1)
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Almoço",
        is_active=True
    )
    test_db.add(break_obj)
    test_db.commit()

    # Buscar terça-feira (não existe)
    found = ProfessionalBreakService.get_recurring_break(
        test_db, professional.id, day_of_week=1
    )

    assert found is None


def test_get_recurring_break_ignores_inactive(test_db, professional):
    """Ignora breaks inativos (soft deleted)"""
    # Criar intervalo inativo
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Almoço",
        is_active=False  # INATIVO
    )
    test_db.add(break_obj)
    test_db.commit()

    # Buscar (não deve encontrar)
    found = ProfessionalBreakService.get_recurring_break(
        test_db, professional.id, day_of_week=0
    )

    assert found is None


def test_get_recurring_break_ignores_ponctual(test_db, professional):
    """Ignora breaks pontuais (só retorna recorrentes)"""
    # Criar intervalo pontual para segunda-feira
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.PONCTUAL,  # PONTUAL, não RECURRING
        break_date=date(2025, 11, 17),   # Segunda-feira
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Reunião",
        is_active=True
    )
    test_db.add(break_obj)
    test_db.commit()

    # Buscar recorrente de segunda (não deve encontrar)
    found = ProfessionalBreakService.get_recurring_break(
        test_db, professional.id, day_of_week=0
    )

    assert found is None


def test_get_recurring_break_multiple_returns_first_created(test_db, professional):
    """Com múltiplos breaks recorrentes, retorna o primeiro criado (por created_at)"""
    import time as time_module

    # Criar primeiro break
    break1 = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Primeiro",
        is_active=True
    )
    test_db.add(break1)
    test_db.commit()
    test_db.refresh(break1)

    # Aguardar um pouco para garantir created_at diferente
    time_module.sleep(0.01)

    # Criar segundo break (mais recente)
    break2 = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # MESMO dia
        start_time=time(15, 0),  # Horário diferente para evitar overlap
        end_time=time(16, 0),
        reason="Segundo",
        is_active=True
    )
    test_db.add(break2)
    test_db.commit()
    test_db.refresh(break2)

    # Buscar (deve retornar o PRIMEIRO criado)
    found = ProfessionalBreakService.get_recurring_break(
        test_db, professional.id, day_of_week=0
    )

    assert found is not None
    assert found.id == break1.id  # Primeiro criado
    assert found.reason == "Primeiro"
