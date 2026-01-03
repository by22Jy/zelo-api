"""
Testes unitários para schemas de ProfessionalBreak.

Cobre:
- Validação de schemas Pydantic
- Conversão ORM → Schema (model_validate)
"""

import pytest
from datetime import time, date, timedelta
from pydantic import ValidationError

from app.schemas.professional_break import (
    RecurringBreakCreate,
    PonctualBreakCreate,
    ProfessionalBreakUpdate,
    ProfessionalBreakResponse
)
from app.models.professional_break import BreakType, ProfessionalBreak
from app.models.professional import Professional, ProfessionalRole
from app.models.salon import Salon


# ==================== FIXTURES ====================


@pytest.fixture
def salon(test_db):
    """Fixture de salão para testes."""
    salon = Salon(
        name="Salão Teste",
        phone="(41) 99999-9999",
        slug="salao-teste",
        allow_custom_breaks=True
    )
    test_db.add(salon)
    test_db.commit()
    test_db.refresh(salon)
    return salon


@pytest.fixture
def professional(test_db, salon):
    """Fixture de profissional para testes."""
    professional = Professional(
        name="João Silva",
        email="joao@teste.com",
        password_hash="hash123",
        role=ProfessionalRole.PROFESSIONAL,
        salon_id=salon.id
    )
    test_db.add(professional)
    test_db.commit()
    test_db.refresh(professional)
    return professional


# ==================== TESTES DE VALIDAÇÃO DE SCHEMAS ====================


def test_recurring_break_create_valid():
    """Testa criação válida de intervalo recorrente."""
    data = {
        'break_type': BreakType.RECURRING,
        'day_of_week': 0,
        'start_time': time(12, 0),
        'end_time': time(13, 0),
        'reason': 'Almoço'
    }
    schema = RecurringBreakCreate(**data)
    assert schema.break_type == BreakType.RECURRING
    assert schema.day_of_week == 0
    assert schema.is_active is True  # default


def test_recurring_break_create_invalid_day_of_week():
    """Testa validação de day_of_week (deve estar entre 0-6)."""
    with pytest.raises(ValidationError) as exc_info:
        RecurringBreakCreate(
            day_of_week=7,  # Inválido
            start_time=time(12, 0),
            end_time=time(13, 0)
        )
    assert 'day_of_week' in str(exc_info.value)


def test_recurring_break_create_end_before_start():
    """Testa validação de horários (end_time deve ser após start_time)."""
    with pytest.raises(ValidationError) as exc_info:
        RecurringBreakCreate(
            day_of_week=0,
            start_time=time(13, 0),
            end_time=time(12, 0)  # Antes do start_time
        )
    assert 'posterior' in str(exc_info.value).lower()


def test_ponctual_break_create_valid():
    """Testa criação válida de intervalo pontual."""
    future_date = date.today() + timedelta(days=30)
    data = {
        'break_type': BreakType.PONCTUAL,
        'break_date': future_date,
        'start_time': time(10, 0),
        'end_time': time(12, 0)
    }
    schema = PonctualBreakCreate(**data)
    assert schema.break_type == BreakType.PONCTUAL
    assert schema.break_date == future_date


def test_ponctual_break_create_date_in_past():
    """Testa validação de data (não pode ser no passado)."""
    with pytest.raises(ValidationError) as exc_info:
        PonctualBreakCreate(
            break_date=date(2020, 1, 1),  # Passado
            start_time=time(10, 0),
            end_time=time(12, 0)
        )
    assert 'passado' in str(exc_info.value).lower()


def test_professional_break_update_partial():
    """Testa atualização parcial."""
    data = {'reason': 'Novo motivo'}
    schema = ProfessionalBreakUpdate(**data)
    assert schema.reason == 'Novo motivo'
    assert schema.start_time is None
    assert schema.end_time is None


# ==================== TESTES DE INTEGRAÇÃO ORM → SCHEMA ====================


def test_professional_break_response_from_orm_recurring(test_db, professional):
    """
    Testa conversão de modelo RECURRING para schema Response.

    Usa from_attributes=True do ConfigDict.
    """
    # ARRANGE
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason='Almoço',
        is_active=True
    )
    test_db.add(break_obj)
    test_db.commit()
    test_db.refresh(break_obj)

    # ACT
    schema = ProfessionalBreakResponse.model_validate(break_obj)

    # ASSERT
    assert schema.id == break_obj.id
    assert schema.professional_id == professional.id
    assert schema.break_type == BreakType.RECURRING
    assert schema.day_of_week == 0
    assert schema.break_date is None
    assert schema.start_time == time(12, 0)
    assert schema.end_time == time(13, 0)
    assert schema.reason == 'Almoço'
    assert schema.is_active is True
    assert schema.created_at is not None
    assert schema.updated_at is not None


def test_professional_break_response_from_orm_ponctual(test_db, professional):
    """Testa conversão de modelo PONCTUAL para schema Response."""
    target_date = date(2025, 11, 15)
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.PONCTUAL,
        break_date=target_date,
        start_time=time(10, 0),
        end_time=time(12, 0),
        is_active=True
    )
    test_db.add(break_obj)
    test_db.commit()
    test_db.refresh(break_obj)

    schema = ProfessionalBreakResponse.model_validate(break_obj)

    assert schema.break_type == BreakType.PONCTUAL
    assert schema.break_date == target_date
    assert schema.day_of_week is None
