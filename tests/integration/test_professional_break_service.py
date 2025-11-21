"""
Testes de integração para ProfessionalBreakService.

Cobre:
- CRUD completo de intervalos recorrentes
- CRUD completo de intervalos pontuais
- Validações de permissão
- Validações de sobreposição
- Validações de conflitos com agendamentos
- Helper get_active_breaks_for_date
- Edge cases e cenários especiais

Total de testes: ~25
Duração estimada: ~8 horas de desenvolvimento
"""

import pytest
from datetime import date, time, timedelta
from sqlalchemy.orm import Session

from app.services.professional_break_service import ProfessionalBreakService
from app.models.professional_break import ProfessionalBreak, BreakType
from app.models.professional import Professional, ProfessionalRole
from app.models.salon import Salon
from app.models.appointment import Appointment, AppointmentStatus
from app.schemas.professional_break import (
    RecurringBreakCreate,
    PonctualBreakCreate,
    ProfessionalBreakUpdate
)
from app.core.exceptions import (
    InvalidOperationException,
    ConflictException,
    PermissionDeniedException
)


# ============================================
# FIXTURES - Salões
# ============================================

@pytest.fixture
def salon_allows_breaks(test_db: Session):
    """Salão que PERMITE intervalos customizados para profissionais."""
    salon = Salon(
        name="Salão Permite Breaks",
        slug="salao-permite-breaks",
        phone="11999990001",
        allow_custom_breaks=True  # Permite
    )
    test_db.add(salon)
    test_db.commit()
    test_db.refresh(salon)
    return salon


@pytest.fixture
def salon_denies_breaks(test_db: Session):
    """Salão que NÃO permite intervalos customizados para profissionais."""
    salon = Salon(
        name="Salão Nega Breaks",
        slug="salao-nega-breaks",
        phone="11999990002",
        allow_custom_breaks=False  # Não permite
    )
    test_db.add(salon)
    test_db.commit()
    test_db.refresh(salon)
    return salon


# ============================================
# FIXTURES - Profissionais
# ============================================

@pytest.fixture
def owner_professional(test_db: Session, salon_denies_breaks: Salon):
    """OWNER - Sempre pode criar intervalos (mesmo se salão nega)."""
    professional = Professional(
        name="Owner Teste",
        email="owner@teste.com",
        password_hash="hashed_password",
        role=ProfessionalRole.OWNER,
        salon_id=salon_denies_breaks.id
    )
    test_db.add(professional)
    test_db.commit()
    test_db.refresh(professional)
    return professional


@pytest.fixture
def allowed_professional(test_db: Session, salon_allows_breaks: Salon):
    """PROFESSIONAL em salão que permite intervalos customizados."""
    professional = Professional(
        name="Professional Permitido",
        email="permitido@teste.com",
        password_hash="hashed_password",
        role=ProfessionalRole.PROFESSIONAL,
        salon_id=salon_allows_breaks.id
    )
    test_db.add(professional)
    test_db.commit()
    test_db.refresh(professional)
    return professional


@pytest.fixture
def denied_professional(test_db: Session, salon_denies_breaks: Salon):
    """PROFESSIONAL em salão que NÃO permite intervalos customizados."""
    professional = Professional(
        name="Professional Negado",
        email="negado@teste.com",
        password_hash="hashed_password",
        role=ProfessionalRole.PROFESSIONAL,
        salon_id=salon_denies_breaks.id
    )
    test_db.add(professional)
    test_db.commit()
    test_db.refresh(professional)
    return professional


# ============================================
# FIXTURES - Dados de Teste
# ============================================

@pytest.fixture
def recurring_break_data():
    """Dados para criar intervalo recorrente (Segunda 12-13h)."""
    return RecurringBreakCreate(
        day_of_week=0,  # Segunda-feira
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Almoço",
        is_active=True
    )


@pytest.fixture
def pontual_break_data():
    """Dados para criar intervalo pontual (data específica 14-15h)."""
    # Data futura para evitar conflitos com datas passadas
    future_date = date.today() + timedelta(days=7)
    return PonctualBreakCreate(
        break_date=future_date,
        start_time=time(14, 0),
        end_time=time(15, 0),
        reason="Compromisso médico",
        is_active=True
    )


# ============================================
# TESTES - T2.18: create_recurring_break
# ============================================

def test_create_recurring_break_success(
    test_db: Session,
    allowed_professional: Professional,
    recurring_break_data: RecurringBreakCreate
):
    """
    Teste 1: Criar intervalo recorrente com sucesso.

    Cenário:
    - Profissional tem permissão (salão permite custom breaks)
    - Dados válidos
    - Sem sobreposições
    - Sem conflitos com agendamentos

    Resultado esperado:
    - Intervalo criado com sucesso
    - Todos os campos salvos corretamente
    """
    # Act
    break_obj = ProfessionalBreakService.create_recurring_break(
        test_db,
        allowed_professional.id,
        recurring_break_data
    )

    # Assert
    assert break_obj is not None
    assert break_obj.id is not None
    assert break_obj.professional_id == allowed_professional.id
    assert break_obj.break_type == BreakType.RECURRING
    assert break_obj.day_of_week == recurring_break_data.day_of_week
    assert break_obj.start_time == recurring_break_data.start_time
    assert break_obj.end_time == recurring_break_data.end_time
    assert break_obj.reason == recurring_break_data.reason
    assert break_obj.is_active is True


def test_create_recurring_break_permission_denied(
    test_db: Session,
    denied_professional: Professional,
    recurring_break_data: RecurringBreakCreate
):
    """
    Teste 2: Negação de permissão quando salão não permite custom breaks.

    Cenário:
    - Profissional PROFESSIONAL em salão que NÃO permite custom breaks
    - Dados válidos

    Resultado esperado:
    - Lança PermissionDeniedException
    - Mensagem clara sobre falta de permissão
    """
    # Act & Assert
    with pytest.raises(PermissionDeniedException) as exc_info:
        ProfessionalBreakService.create_recurring_break(
            test_db,
            denied_professional.id,
            recurring_break_data
        )

    assert "não permite" in str(exc_info.value).lower()


def test_create_recurring_break_overlap_conflict(
    test_db: Session,
    allowed_professional: Professional,
    recurring_break_data: RecurringBreakCreate
):
    """
    Teste 3: Conflito de sobreposição com intervalo existente.

    Cenário:
    - Já existe intervalo recorrente no mesmo dia da semana
    - Novo intervalo sobrepõe o existente

    Resultado esperado:
    - Lança ConflictException
    - Mensagem indica sobreposição de horário
    """
    # Arrange: Criar intervalo existente (Segunda 12-13h)
    existing_break = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # Segunda
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Intervalo existente",
        is_active=True
    )
    test_db.add(existing_break)
    test_db.commit()

    # Criar dados que sobrepõem (Segunda 12:30-13:30)
    overlapping_data = RecurringBreakCreate(
        day_of_week=0,  # Mesma segunda
        start_time=time(12, 30),  # Sobrepõe
        end_time=time(13, 30),
        reason="Tentativa de sobreposição",
        is_active=True
    )

    # Act & Assert
    with pytest.raises(ConflictException) as exc_info:
        ProfessionalBreakService.create_recurring_break(
            test_db,
            allowed_professional.id,
            overlapping_data
        )

    assert "já existe intervalo" in str(exc_info.value).lower()


def test_create_recurring_break_appointment_conflict(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 4: Conflito com agendamento confirmado.

    Cenário:
    - Profissional tem agendamento CONFIRMED em uma das próximas 4 semanas
    - Horário do agendamento sobrepõe o intervalo recorrente

    Resultado esperado:
    - Lança ConflictException
    - Mensagem indica conflito com agendamentos
    """
    # Arrange: Criar customer e service necessários para o agendamento
    from app.models.customer import Customer
    from app.models.service import Service

    customer = Customer(
        name="Cliente Teste",
        phone="11999999999",
        salon_id=allowed_professional.salon_id
    )
    test_db.add(customer)
    test_db.commit()
    test_db.refresh(customer)

    service = Service(
        name="Serviço Teste",
        duration_minutes=60,
        price=100.0,
        salon_id=allowed_professional.salon_id
    )
    test_db.add(service)
    test_db.commit()
    test_db.refresh(service)

    # Criar agendamento confirmado na próxima segunda
    today = date.today()
    days_until_monday = (0 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)

    appointment = Appointment(
        professional_id=allowed_professional.id,
        salon_id=allowed_professional.salon_id,
        customer_id=customer.id,
        service_id=service.id,
        appointment_date=next_monday,
        appointment_time=time(12, 0),
        end_time=time(13, 0),
        duration_minutes=60,
        price=100.0,
        status=AppointmentStatus.CONFIRMED
    )
    test_db.add(appointment)
    test_db.commit()

    # Criar dados de intervalo recorrente que conflitam
    conflicting_data = RecurringBreakCreate(
        day_of_week=0,  # Segunda
        start_time=time(12, 0),  # Mesmo horário do agendamento
        end_time=time(13, 0),
        reason="Conflita com agendamento",
        is_active=True
    )

    # Act & Assert
    with pytest.raises(ConflictException) as exc_info:
        ProfessionalBreakService.create_recurring_break(
            test_db,
            allowed_professional.id,
            conflicting_data
        )

    assert "agendamento" in str(exc_info.value).lower()
    assert "conflitante" in str(exc_info.value).lower()


# ============================================
# TESTES - T2.19: create_ponctual_break
# ============================================

def test_create_ponctual_break_success(
    test_db: Session,
    allowed_professional: Professional,
    pontual_break_data: PonctualBreakCreate
):
    """
    Teste 1: Criar intervalo pontual (data específica) com sucesso.

    Cenário:
    - Profissional tem permissão
    - Data futura válida
    - Sem sobreposições
    - Sem conflitos com agendamentos

    Resultado esperado:
    - Intervalo pontual criado com sucesso
    - Todos os campos salvos corretamente
    """
    # Act
    break_obj = ProfessionalBreakService.create_ponctual_break(
        test_db,
        allowed_professional.id,
        pontual_break_data
    )

    # Assert
    assert break_obj is not None
    assert break_obj.id is not None
    assert break_obj.professional_id == allowed_professional.id
    assert break_obj.break_type == BreakType.PONCTUAL
    assert break_obj.break_date == pontual_break_data.break_date
    assert break_obj.start_time == pontual_break_data.start_time
    assert break_obj.end_time == pontual_break_data.end_time
    assert break_obj.reason == pontual_break_data.reason
    assert break_obj.is_active is True
    assert break_obj.day_of_week is None  # Pontual não tem day_of_week


def test_create_ponctual_break_conflict_with_recurring(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 2: Conflito com intervalo recorrente no mesmo dia da semana.

    Cenário:
    - Já existe intervalo recorrente para segundas-feiras 14-15h
    - Tentativa de criar intervalo pontual em uma segunda 14:30-15:30h

    Resultado esperado:
    - Lança ConflictException
    - Mensagem indica sobreposição de horário
    """
    # Arrange: Criar intervalo recorrente (Segunda 14-15h)
    recurring_break = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # Segunda-feira
        start_time=time(14, 0),
        end_time=time(15, 0),
        reason="Intervalo recorrente segunda",
        is_active=True
    )
    test_db.add(recurring_break)
    test_db.commit()

    # Calcular próxima segunda-feira
    today = date.today()
    days_until_monday = (0 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)

    # Tentar criar pontual que sobrepõe o recorrente
    conflicting_data = PonctualBreakCreate(
        break_date=next_monday,  # Uma segunda
        start_time=time(14, 30),  # Sobrepõe 14-15h
        end_time=time(15, 30),
        reason="Tentativa de sobreposição",
        is_active=True
    )

    # Act & Assert
    with pytest.raises(ConflictException) as exc_info:
        ProfessionalBreakService.create_ponctual_break(
            test_db,
            allowed_professional.id,
            conflicting_data
        )

    assert "já existe intervalo" in str(exc_info.value).lower()


def test_create_ponctual_break_appointment_conflict(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 3: Conflito com agendamento na data específica.

    Cenário:
    - Profissional tem agendamento CONFIRMED em data específica
    - Tentativa de criar intervalo pontual no mesmo horário

    Resultado esperado:
    - Lança ConflictException
    - Mensagem indica conflito com agendamentos
    """
    # Arrange: Criar customer e service
    from app.models.customer import Customer
    from app.models.service import Service

    customer = Customer(
        name="Cliente Teste",
        phone="11999999999",
        salon_id=allowed_professional.salon_id
    )
    test_db.add(customer)
    test_db.commit()

    service = Service(
        name="Serviço Teste",
        duration_minutes=60,
        price=100.0,
        salon_id=allowed_professional.salon_id
    )
    test_db.add(service)
    test_db.commit()

    # Data específica (próxima segunda)
    today = date.today()
    days_until_monday = (0 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)

    # Criar agendamento
    appointment = Appointment(
        professional_id=allowed_professional.id,
        salon_id=allowed_professional.salon_id,
        customer_id=customer.id,
        service_id=service.id,
        appointment_date=next_monday,
        appointment_time=time(10, 0),
        end_time=time(11, 0),
        duration_minutes=60,
        price=100.0,
        status=AppointmentStatus.CONFIRMED
    )
    test_db.add(appointment)
    test_db.commit()

    # Tentar criar intervalo pontual que conflita
    conflicting_data = PonctualBreakCreate(
        break_date=next_monday,
        start_time=time(10, 30),  # Sobrepõe 10-11h
        end_time=time(11, 30),
        reason="Conflita com agendamento",
        is_active=True
    )

    # Act & Assert
    with pytest.raises(ConflictException) as exc_info:
        ProfessionalBreakService.create_ponctual_break(
            test_db,
            allowed_professional.id,
            conflicting_data
        )

    assert "agendamento" in str(exc_info.value).lower()


# ============================================
# TESTES - T2.20: list_breaks
# ============================================

def test_list_breaks_default_active_only(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 1: Listagem padrão mostra apenas intervalos ativos.

    Cenário:
    - Criar 2 intervalos ativos
    - Criar 1 intervalo inativo
    - Listar sem parâmetros (default)

    Resultado esperado:
    - Retorna apenas os 2 ativos
    - Não retorna o inativo
    """
    # Arrange: Criar intervalos ativos
    active_recurring = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Ativo recorrente",
        is_active=True
    )
    active_ponctual = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.PONCTUAL,
        break_date=date.today() + timedelta(days=7),
        start_time=time(14, 0),
        end_time=time(15, 0),
        reason="Ativo pontual",
        is_active=True
    )
    inactive = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=1,
        start_time=time(10, 0),
        end_time=time(11, 0),
        reason="Inativo",
        is_active=False
    )
    test_db.add_all([active_recurring, active_ponctual, inactive])
    test_db.commit()

    # Act
    breaks = ProfessionalBreakService.list_breaks(
        test_db,
        allowed_professional.id
    )

    # Assert
    assert len(breaks) == 2
    assert all(b.is_active for b in breaks)
    assert inactive not in breaks


def test_list_breaks_include_inactive(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 2: Listar com include_inactive=True retorna todos.

    Cenário:
    - Criar 2 intervalos ativos
    - Criar 1 intervalo inativo
    - Listar com include_inactive=True

    Resultado esperado:
    - Retorna todos os 3 intervalos
    """
    # Arrange
    active = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Ativo",
        is_active=True
    )
    inactive = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=1,
        start_time=time(10, 0),
        end_time=time(11, 0),
        reason="Inativo",
        is_active=False
    )
    test_db.add_all([active, inactive])
    test_db.commit()

    # Act
    breaks = ProfessionalBreakService.list_breaks(
        test_db,
        allowed_professional.id,
        include_inactive=True
    )

    # Assert
    assert len(breaks) >= 2
    active_count = sum(1 for b in breaks if b.is_active)
    inactive_count = sum(1 for b in breaks if not b.is_active)
    assert active_count >= 1
    assert inactive_count >= 1


def test_list_breaks_ordering(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 3: Ordenação correta (RECURRING antes de PONCTUAL).

    Cenário:
    - Criar 1 PONCTUAL
    - Criar 2 RECURRING (diferentes dias da semana)
    - Listar

    Resultado esperado:
    - RECURRING vêm antes de PONCTUAL
    - RECURRING ordenados por day_of_week
    """
    # Arrange: Criar em ordem inversa para testar ordenação
    ponctual = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.PONCTUAL,
        break_date=date.today() + timedelta(days=10),
        start_time=time(14, 0),
        end_time=time(15, 0),
        reason="Pontual",
        is_active=True
    )
    recurring_tuesday = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=1,  # Terça
        start_time=time(10, 0),
        end_time=time(11, 0),
        reason="Terça recorrente",
        is_active=True
    )
    recurring_monday = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # Segunda
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Segunda recorrente",
        is_active=True
    )
    # Adicionar em ordem inversa
    test_db.add_all([ponctual, recurring_tuesday, recurring_monday])
    test_db.commit()

    # Act
    breaks = ProfessionalBreakService.list_breaks(
        test_db,
        allowed_professional.id
    )

    # Assert
    assert len(breaks) == 3

    # Verificar que RECURRING vem antes de PONCTUAL
    recurring_indices = [
        i for i, b in enumerate(breaks)
        if b.break_type == BreakType.RECURRING
    ]
    ponctual_indices = [
        i for i, b in enumerate(breaks)
        if b.break_type == BreakType.PONCTUAL
    ]

    assert len(recurring_indices) == 2
    assert len(ponctual_indices) == 1

    # Todos RECURRING devem vir antes de PONCTUAL
    assert all(r < ponctual_indices[0] for r in recurring_indices)

    # RECURRING devem estar ordenados por day_of_week (0, 1)
    assert breaks[recurring_indices[0]].day_of_week == 0  # Segunda
    assert breaks[recurring_indices[1]].day_of_week == 1  # Terça


# ============================================
# TESTES - T2.21: update_break
# ============================================

def test_update_break_simple_fields(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 1: Atualizar campos simples (reason, is_active).

    Cenário:
    - Criar intervalo
    - Atualizar apenas reason e is_active
    - Não alterar horários

    Resultado esperado:
    - Campos atualizados com sucesso
    - Sem re-validação de conflitos
    """
    # Arrange: Criar intervalo
    break_obj = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Motivo original",
        is_active=True
    )
    test_db.add(break_obj)
    test_db.commit()
    test_db.refresh(break_obj)

    # Dados para atualização
    update_data = ProfessionalBreakUpdate(
        reason="Motivo atualizado",
        is_active=False
    )

    # Act
    updated = ProfessionalBreakService.update_break(
        test_db,
        break_obj.id,
        update_data,
        allowed_professional.id
    )

    # Assert
    assert updated.reason == "Motivo atualizado"
    assert updated.is_active is False
    # Horários não mudaram
    assert updated.start_time == time(12, 0)
    assert updated.end_time == time(13, 0)


def test_update_break_times_with_revalidation(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 2: Atualizar horários re-valida conflitos.

    Cenário:
    - Criar intervalo 12-13h
    - Criar outro intervalo 14-15h
    - Tentar atualizar primeiro para 14:30-15:30h (conflita com segundo)

    Resultado esperado:
    - Lança ConflictException
    - Detecta sobreposição com o segundo intervalo
    """
    # Arrange: Criar dois intervalos sem conflito
    break1 = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Intervalo 1",
        is_active=True
    )
    break2 = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(14, 0),
        end_time=time(15, 0),
        reason="Intervalo 2",
        is_active=True
    )
    test_db.add_all([break1, break2])
    test_db.commit()
    test_db.refresh(break1)

    # Tentar atualizar break1 para conflitar com break2
    update_data = ProfessionalBreakUpdate(
        start_time=time(14, 30),  # Sobrepõe 14-15h
        end_time=time(15, 30)
    )

    # Act & Assert
    with pytest.raises(ConflictException) as exc_info:
        ProfessionalBreakService.update_break(
            test_db,
            break1.id,
            update_data,
            allowed_professional.id
        )

    assert "conflita" in str(exc_info.value).lower()


def test_update_break_ownership_validation(
    test_db: Session,
    allowed_professional: Professional,
    owner_professional: Professional
):
    """
    Teste 3: Validação de propriedade (ownership).

    Cenário:
    - Professional 1 cria intervalo
    - Professional 2 tenta atualizar o intervalo do Professional 1

    Resultado esperado:
    - Lança PermissionDeniedException
    - Mensagem indica que intervalo não pertence ao profissional
    """
    # Arrange: Professional 1 cria intervalo
    break_obj = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Intervalo do professional 1",
        is_active=True
    )
    test_db.add(break_obj)
    test_db.commit()
    test_db.refresh(break_obj)

    # Professional 2 (owner) tenta atualizar
    update_data = ProfessionalBreakUpdate(
        reason="Tentativa de alteração"
    )

    # Act & Assert
    with pytest.raises(PermissionDeniedException) as exc_info:
        ProfessionalBreakService.update_break(
            test_db,
            break_obj.id,
            update_data,
            owner_professional.id  # Outro profissional
        )

    assert "não pertence" in str(exc_info.value).lower()


# ============================================
# TESTES - T2.22: delete_break
# ============================================

def test_delete_break_soft_delete(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 1: Soft delete - marca is_active=False, registro permanece.

    Cenário:
    - Criar intervalo ativo
    - Deletar intervalo
    - Verificar que registro ainda existe mas está inativo

    Resultado esperado:
    - Retorna True (deletado)
    - Registro ainda existe no banco
    - is_active = False
    """
    # Arrange: Criar intervalo
    break_obj = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="A ser deletado",
        is_active=True
    )
    test_db.add(break_obj)
    test_db.commit()
    test_db.refresh(break_obj)
    break_id = break_obj.id

    # Act
    deleted = ProfessionalBreakService.delete_break(
        test_db,
        break_id,
        allowed_professional.id
    )

    # Assert
    assert deleted is True

    # Verificar que registro ainda existe
    still_exists = test_db.query(ProfessionalBreak).filter(
        ProfessionalBreak.id == break_id
    ).first()

    assert still_exists is not None
    assert still_exists.is_active is False  # Marcado como inativo


def test_delete_break_not_found(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 2: Deletar intervalo inexistente retorna False.

    Cenário:
    - Tentar deletar ID que não existe

    Resultado esperado:
    - Retorna False
    - Não lança exceção
    """
    # Act
    deleted = ProfessionalBreakService.delete_break(
        test_db,
        99999,  # ID inexistente
        allowed_professional.id
    )

    # Assert
    assert deleted is False


def test_delete_break_ownership_validation(
    test_db: Session,
    allowed_professional: Professional,
    owner_professional: Professional
):
    """
    Teste 3: Validação de propriedade na deleção.

    Cenário:
    - Professional 1 cria intervalo
    - Professional 2 tenta deletar

    Resultado esperado:
    - Lança PermissionDeniedException
    - Mensagem indica falta de permissão
    """
    # Arrange: Professional 1 cria intervalo
    break_obj = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Intervalo do professional 1",
        is_active=True
    )
    test_db.add(break_obj)
    test_db.commit()
    test_db.refresh(break_obj)

    # Act & Assert: Professional 2 tenta deletar
    with pytest.raises(PermissionDeniedException) as exc_info:
        ProfessionalBreakService.delete_break(
            test_db,
            break_obj.id,
            owner_professional.id  # Outro profissional
        )

    assert "não pertence" in str(exc_info.value).lower()


# ============================================
# TESTES - T2.23: Edge Cases & get_active_breaks_for_date
# ============================================

def test_get_active_breaks_for_date_recurring_only(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 1: Buscar intervalos para data com apenas recorrentes.

    Cenário:
    - Criar intervalo recorrente para segundas-feiras
    - Buscar intervalos para uma segunda específica

    Resultado esperado:
    - Retorna o intervalo recorrente
    - Apenas intervalos ativos são retornados
    """
    # Arrange: Criar intervalo recorrente (Segunda)
    recurring = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # Segunda
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Almoço recorrente",
        is_active=True
    )
    test_db.add(recurring)
    test_db.commit()

    # Calcular próxima segunda
    today = date.today()
    days_until_monday = (0 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)

    # Act
    breaks = ProfessionalBreakService.get_active_breaks_for_date(
        test_db,
        allowed_professional.id,
        next_monday
    )

    # Assert
    assert len(breaks) == 1
    assert breaks[0].break_type == BreakType.RECURRING
    assert breaks[0].day_of_week == 0


def test_get_active_breaks_for_date_combined(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 2: Combinar intervalos recorrentes e pontuais.

    Cenário:
    - Criar intervalo recorrente para segundas 12-13h
    - Criar intervalo pontual em uma segunda específica 14-15h
    - Buscar intervalos para essa segunda

    Resultado esperado:
    - Retorna ambos (recurring + pontual)
    """
    # Calcular próxima segunda
    today = date.today()
    days_until_monday = (0 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)

    # Arrange
    recurring = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # Segunda
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Recorrente",
        is_active=True
    )
    ponctual = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.PONCTUAL,
        break_date=next_monday,
        start_time=time(14, 0),
        end_time=time(15, 0),
        reason="Pontual",
        is_active=True
    )
    test_db.add_all([recurring, ponctual])
    test_db.commit()

    # Act
    breaks = ProfessionalBreakService.get_active_breaks_for_date(
        test_db,
        allowed_professional.id,
        next_monday
    )

    # Assert
    assert len(breaks) == 2
    break_types = [b.break_type for b in breaks]
    assert BreakType.RECURRING in break_types
    assert BreakType.PONCTUAL in break_types


def test_get_active_breaks_for_date_excludes_inactive(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 3: Intervalos inativos não são retornados.

    Cenário:
    - Criar intervalo ativo
    - Criar intervalo inativo (mesmo dia)
    - Buscar intervalos

    Resultado esperado:
    - Retorna apenas o ativo
    - Inativo não aparece
    """
    # Calcular próxima segunda
    today = date.today()
    days_until_monday = (0 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)

    # Arrange
    active = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Ativo",
        is_active=True
    )
    inactive = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(14, 0),
        end_time=time(15, 0),
        reason="Inativo",
        is_active=False
    )
    test_db.add_all([active, inactive])
    test_db.commit()

    # Act
    breaks = ProfessionalBreakService.get_active_breaks_for_date(
        test_db,
        allowed_professional.id,
        next_monday
    )

    # Assert
    assert len(breaks) == 1
    assert breaks[0].is_active is True
    assert breaks[0].reason == "Ativo"


def test_get_active_breaks_for_date_multiple_recurring(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Teste 4: Múltiplos intervalos recorrentes no mesmo dia (sem sobreposição).

    Cenário:
    - Criar 2 intervalos recorrentes para segundas (horários diferentes)
    - Buscar intervalos para uma segunda

    Resultado esperado:
    - Retorna ambos os intervalos
    """
    # Calcular próxima segunda
    today = date.today()
    days_until_monday = (0 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)

    # Arrange: Criar 2 recorrentes sem sobreposição
    recurring1 = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(9, 0),
        end_time=time(10, 0),
        reason="Manhã",
        is_active=True
    )
    recurring2 = ProfessionalBreak(
        professional_id=allowed_professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,
        start_time=time(15, 0),
        end_time=time(16, 0),
        reason="Tarde",
        is_active=True
    )
    test_db.add_all([recurring1, recurring2])
    test_db.commit()

    # Act
    breaks = ProfessionalBreakService.get_active_breaks_for_date(
        test_db,
        allowed_professional.id,
        next_monday
    )

    # Assert
    assert len(breaks) == 2
    assert all(b.break_type == BreakType.RECURRING for b in breaks)
    assert all(b.day_of_week == 0 for b in breaks)

    # Verificar que são os corretos
    reasons = [b.reason for b in breaks]
    assert "Manhã" in reasons
    assert "Tarde" in reasons


# ============================================
# TESTES DE COBERTURA ADICIONAL
# ============================================


def test_get_affected_dates_when_today_is_same_day(
    test_db: Session,
    allowed_professional: Professional
):
    """
    Testa get_affected_dates_for_recurring quando hoje é o mesmo dia da semana.

    Cobertura: app/services/professional_break_service.py:283 (days_ahead = 7)

    Cenário:
    - Hoje é segunda-feira (day_of_week=0)
    - Break recorrente também é segunda-feira
    - Deve pular para a próxima semana (days_ahead = 7)
    """
    from datetime import date

    today = date.today()
    day_of_week = today.weekday()  # Usar dia de hoje

    # Act
    affected_dates = ProfessionalBreakService.get_affected_dates_for_recurring(
        day_of_week=day_of_week,
        weeks_ahead=4
    )

    # Assert
    # Primeira data deve ser daqui a 7 dias (próxima ocorrência)
    expected_first = today + timedelta(days=7)
    assert affected_dates[0] == expected_first

    # Deve retornar 4 semanas
    assert len(affected_dates) == 4

    # Todas devem ser do mesmo dia da semana
    for affected_date in affected_dates:
        assert affected_date.weekday() == day_of_week
