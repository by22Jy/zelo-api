"""
Testes unitários para o modelo ProfessionalBreak.

Cobre:
- Criação de intervalos recorrentes
- Criação de intervalos pontuais
- Validação de constraints
- Métodos auxiliares (is_recurring, is_ponctual, applies_to_date)
"""

import pytest
from datetime import time, date, datetime, timezone
from sqlalchemy.exc import IntegrityError

from app.models.professional_break import ProfessionalBreak, BreakType
from app.models.professional import Professional, ProfessionalRole
from app.models.salon import Salon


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


# ==================== TESTES DE CRIAÇÃO ====================


def test_create_recurring_break(test_db, professional):
    """
    Testa criação de intervalo recorrente.

    Fluxo:
    1. Criar intervalo recorrente (Segunda, 12-13h)
    2. Verificar campos
    3. Verificar métodos auxiliares
    """
    # ARRANGE
    break_data = {
        'professional_id': professional.id,
        'break_type': BreakType.RECURRING,
        'day_of_week': 0,  # Segunda
        'start_time': time(12, 0),
        'end_time': time(13, 0),
        'reason': 'Almoço',
        'is_active': True
    }

    # ACT
    break_obj = ProfessionalBreak(**break_data)
    test_db.add(break_obj)
    test_db.commit()
    test_db.refresh(break_obj)

    # ASSERT
    assert break_obj.id is not None
    assert break_obj.professional_id == professional.id
    assert break_obj.break_type == BreakType.RECURRING
    assert break_obj.day_of_week == 0
    assert break_obj.break_date is None
    assert break_obj.start_time == time(12, 0)
    assert break_obj.end_time == time(13, 0)
    assert break_obj.reason == 'Almoço'
    assert break_obj.is_active is True
    assert break_obj.is_recurring() is True
    assert break_obj.is_ponctual() is False
    assert break_obj.created_at is not None
    assert break_obj.updated_at is not None


def test_create_ponctual_break(test_db, professional):
    """
    Testa criação de intervalo pontual.

    Fluxo:
    1. Criar intervalo pontual (15/11/2025, 10-12h)
    2. Verificar campos
    3. Verificar métodos auxiliares
    """
    # ARRANGE
    target_date = date(2025, 11, 15)
    break_data = {
        'professional_id': professional.id,
        'break_type': BreakType.PONCTUAL,
        'break_date': target_date,
        'start_time': time(10, 0),
        'end_time': time(12, 0),
        'reason': 'Reunião externa',
        'is_active': True
    }

    # ACT
    break_obj = ProfessionalBreak(**break_data)
    test_db.add(break_obj)
    test_db.commit()
    test_db.refresh(break_obj)

    # ASSERT
    assert break_obj.id is not None
    assert break_obj.break_type == BreakType.PONCTUAL
    assert break_obj.break_date == target_date
    assert break_obj.day_of_week is None
    assert break_obj.is_ponctual() is True
    assert break_obj.is_recurring() is False


# ==================== TESTES DE CONSTRAINTS ====================


def test_constraint_end_time_must_be_after_start_time(test_db, professional):
    """
    Testa que end_time deve ser maior que start_time.

    Deve falhar com IntegrityError.
    """
    with pytest.raises(IntegrityError):
        break_obj = ProfessionalBreak(
            professional_id=professional.id,
            break_type=BreakType.RECURRING,
            day_of_week=0,
            start_time=time(13, 0),  # Maior que end_time
            end_time=time(12, 0),    # Menor que start_time
            is_active=True
        )
        test_db.add(break_obj)
        test_db.commit()


def test_constraint_recurring_requires_day_of_week(test_db, professional):
    """
    Testa que intervalo RECURRING deve ter day_of_week.

    Deve falhar com IntegrityError.
    """
    with pytest.raises(IntegrityError):
        break_obj = ProfessionalBreak(
            professional_id=professional.id,
            break_type=BreakType.RECURRING,
            day_of_week=None,  # ← Deve falhar
            start_time=time(12, 0),
            end_time=time(13, 0),
            is_active=True
        )
        test_db.add(break_obj)
        test_db.commit()


def test_constraint_ponctual_requires_break_date(test_db, professional):
    """Testa que intervalo PONCTUAL deve ter break_date."""
    with pytest.raises(IntegrityError):
        break_obj = ProfessionalBreak(
            professional_id=professional.id,
            break_type=BreakType.PONCTUAL,
            break_date=None,  # ← Deve falhar
            start_time=time(10, 0),
            end_time=time(12, 0),
            is_active=True
        )
        test_db.add(break_obj)
        test_db.commit()


def test_constraint_recurring_cannot_have_break_date(test_db, professional):
    """Testa que intervalo RECURRING não pode ter break_date."""
    with pytest.raises(IntegrityError):
        break_obj = ProfessionalBreak(
            professional_id=professional.id,
            break_type=BreakType.RECURRING,
            day_of_week=0,
            break_date=date(2025, 11, 15),  # ← Deve falhar
            start_time=time(12, 0),
            end_time=time(13, 0),
            is_active=True
        )
        test_db.add(break_obj)
        test_db.commit()


def test_constraint_ponctual_cannot_have_day_of_week(test_db, professional):
    """Testa que intervalo PONCTUAL não pode ter day_of_week."""
    with pytest.raises(IntegrityError):
        break_obj = ProfessionalBreak(
            professional_id=professional.id,
            break_type=BreakType.PONCTUAL,
            break_date=date(2025, 11, 15),
            day_of_week=0,  # ← Deve falhar
            start_time=time(10, 0),
            end_time=time(12, 0),
            is_active=True
        )
        test_db.add(break_obj)
        test_db.commit()


# ==================== TESTES DE applies_to_date() ====================


def test_applies_to_date_recurring(test_db, professional):
    """
    Testa applies_to_date() para intervalo recorrente.

    Intervalo: Segundas (day_of_week=0), 12-13h
    Verificar: Aplica apenas às segundas
    """
    # ARRANGE
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # Segunda
        start_time=time(12, 0),
        end_time=time(13, 0),
        is_active=True
    )
    test_db.add(break_obj)
    test_db.commit()

    # ACT & ASSERT
    # 03/11/2025 é segunda (weekday=0)
    segunda = date(2025, 11, 3)
    assert break_obj.applies_to_date(segunda) is True

    # 04/11/2025 é terça (weekday=1)
    terca = date(2025, 11, 4)
    assert break_obj.applies_to_date(terca) is False

    # 10/11/2025 é segunda (weekday=0)
    outra_segunda = date(2025, 11, 10)
    assert break_obj.applies_to_date(outra_segunda) is True


def test_applies_to_date_ponctual(test_db, professional):
    """
    Testa applies_to_date() para intervalo pontual.

    Intervalo: 15/11/2025, 10-12h
    Verificar: Aplica apenas nesta data
    """
    # ARRANGE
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

    # ACT & ASSERT
    assert break_obj.applies_to_date(target_date) is True
    assert break_obj.applies_to_date(date(2025, 11, 14)) is False
    assert break_obj.applies_to_date(date(2025, 11, 16)) is False


def test_applies_to_date_respects_is_active(test_db, professional):
    """
    Testa que applies_to_date retorna False se is_active=False.
    """
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        is_active=False  # ← Inativo
    )
    test_db.add(break_obj)
    test_db.commit()

    segunda = date(2025, 11, 3)
    assert break_obj.applies_to_date(segunda) is False


# ==================== TESTES DE RELACIONAMENTO ====================


def test_relationship_with_professional(test_db, professional):
    """
    Testa relacionamento bidirecional Professional <-> ProfessionalBreak.

    Verificar:
    1. break.professional acessa o profissional
    2. professional.custom_breaks acessa os intervalos
    """
    # ARRANGE & ACT
    break1 = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0)
    )
    break2 = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.PONCTUAL,
        break_date=date(2025, 11, 15),
        start_time=time(10, 0),
        end_time=time(12, 0)
    )
    test_db.add_all([break1, break2])
    test_db.commit()
    test_db.refresh(professional)

    # ASSERT
    # 1. break -> professional
    assert break1.professional.id == professional.id
    assert break1.professional.name == professional.name

    # 2. professional -> breaks
    assert len(professional.custom_breaks) == 2
    assert break1 in professional.custom_breaks
    assert break2 in professional.custom_breaks


def test_cascade_delete_professional(test_db, professional):
    """
    Testa que deletar profissional deleta intervalos (CASCADE).
    """
    # ARRANGE
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0)
    )
    test_db.add(break_obj)
    test_db.commit()
    break_id = break_obj.id

    # ACT
    test_db.delete(professional)
    test_db.commit()

    # ASSERT
    deleted_break = test_db.query(ProfessionalBreak).filter(
        ProfessionalBreak.id == break_id
    ).first()
    assert deleted_break is None


# ==================== TESTES DE REPRESENTAÇÃO ====================


def test_repr_recurring_break(test_db, professional):
    """
    Testa representação em string de um break recorrente.

    Cobertura: app/models/professional_break.py:290-296
    """
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # Segunda-feira
        start_time=time(12, 0),
        end_time=time(13, 0)
    )
    test_db.add(break_obj)
    test_db.commit()

    repr_str = repr(break_obj)

    assert "ProfessionalBreak" in repr_str
    assert "RECURRING" in repr_str
    assert "Seg" in repr_str  # Segunda-feira
    assert "12:00" in repr_str
    assert "13:00" in repr_str


def test_repr_ponctual_break(test_db, professional):
    """
    Testa representação em string de um break pontual.

    Cobertura: app/models/professional_break.py:298-301
    """
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.PONCTUAL,
        break_date=date(2025, 11, 15),
        start_time=time(10, 0),
        end_time=time(12, 0)
    )
    test_db.add(break_obj)
    test_db.commit()

    repr_str = repr(break_obj)

    assert "ProfessionalBreak" in repr_str
    assert "PONCTUAL" in repr_str
    assert "2025-11-15" in repr_str
    assert "10:00" in repr_str
    assert "12:00" in repr_str
