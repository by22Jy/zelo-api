"""
Fixtures e Helpers para Testes de ProfessionalBreak - Fase 3.

⚠️ NOTA (Fase 5.4): Para novos testes, prefira usar as fixtures do pytest
disponíveis em `tests/conftest.py`:
    - create_recurring_break (fixture factory)
    - create_ponctual_break (fixture factory)
    - create_appointment_helper (fixture factory)

As funções neste módulo ainda estão disponíveis para compatibilidade
e para cenários mais complexos (múltiplos breaks, cenários pré-definidos).

Uso das fixtures (RECOMENDADO para novos testes):
    def test_something(create_recurring_break, professional):
        break1 = create_recurring_break(professional, 0, time(12,0), time(13,0))

Uso das funções helper (para cenários complexos):
    from tests.fixtures.professional_break_fixtures import (
        create_multiple_breaks_scenario,
        create_standard_lunch_break
    )
"""

from datetime import time, date, timedelta
from typing import List, Dict, Optional
from sqlalchemy.orm import Session

from app.models.professional_break import ProfessionalBreak, BreakType


# ============================================
# HELPERS: CRIAÇÃO DE BREAKS
# ============================================

def create_recurring_break(
    db: Session,
    professional_id: int,
    day_of_week: int,
    start_time: time,
    end_time: time,
    reason: Optional[str] = None,
    is_active: bool = True
) -> ProfessionalBreak:
    """
    Cria um break recorrente (semanal).

    Args:
        db: Sessão do banco de dados
        professional_id: ID do profissional
        day_of_week: Dia da semana (0=Monday, 6=Sunday)
        start_time: Horário de início
        end_time: Horário de término
        reason: Motivo do intervalo (opcional)
        is_active: Se o intervalo está ativo

    Returns:
        ProfessionalBreak criado

    Example:
        >>> # Criar break recorrente toda Segunda das 12:00-13:00
        >>> break_lunch = create_recurring_break(
        ...     db, professional_id=1, day_of_week=0,
        ...     start_time=time(12, 0), end_time=time(13, 0),
        ...     reason="Almoço"
        ... )
    """
    break_obj = ProfessionalBreak(
        professional_id=professional_id,
        break_type=BreakType.RECURRING,
        start_time=start_time,
        end_time=end_time,
        day_of_week=day_of_week,
        break_date=None,
        reason=reason,
        is_active=is_active
    )

    db.add(break_obj)
    db.commit()
    db.refresh(break_obj)

    return break_obj


def create_ponctual_break(
    db: Session,
    professional_id: int,
    break_date: date,
    start_time: time,
    end_time: time,
    reason: Optional[str] = None,
    is_active: bool = True
) -> ProfessionalBreak:
    """
    Cria um break pontual (data específica).

    Args:
        db: Sessão do banco de dados
        professional_id: ID do profissional
        break_date: Data específica do intervalo
        start_time: Horário de início
        end_time: Horário de término
        reason: Motivo do intervalo (opcional)
        is_active: Se o intervalo está ativo

    Returns:
        ProfessionalBreak criado

    Example:
        >>> # Criar break pontual para 2025-12-25 (Natal)
        >>> break_natal = create_ponctual_break(
        ...     db, professional_id=1,
        ...     break_date=date(2025, 12, 25),
        ...     start_time=time(9, 0), end_time=time(18, 0),
        ...     reason="Feriado de Natal"
        ... )
    """
    break_obj = ProfessionalBreak(
        professional_id=professional_id,
        break_type=BreakType.PONCTUAL,
        start_time=start_time,
        end_time=end_time,
        day_of_week=None,
        break_date=break_date,
        reason=reason,
        is_active=is_active
    )

    db.add(break_obj)
    db.commit()
    db.refresh(break_obj)

    return break_obj


# ============================================
# CENÁRIOS PRÉ-DEFINIDOS
# ============================================

def create_standard_lunch_break(
    db: Session,
    professional_id: int,
    day_of_week: int
) -> ProfessionalBreak:
    """
    Cria intervalo de almoço padrão (12:00-13:00).

    Args:
        db: Sessão do banco
        professional_id: ID do profissional
        day_of_week: Dia da semana

    Returns:
        ProfessionalBreak criado
    """
    return create_recurring_break(
        db, professional_id, day_of_week,
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Almoço"
    )


def create_coffee_breaks(
    db: Session,
    professional_id: int,
    day_of_week: int
) -> List[ProfessionalBreak]:
    """
    Cria intervalos de café manhã e tarde.

    Args:
        db: Sessão do banco
        professional_id: ID do profissional
        day_of_week: Dia da semana

    Returns:
        Lista com 2 breaks criados (manhã e tarde)

    Example:
        >>> breaks = create_coffee_breaks(db, professional_id=1, day_of_week=0)
        >>> len(breaks)
        2
        >>> breaks[0].start_time
        datetime.time(10, 0)
    """
    morning_break = create_recurring_break(
        db, professional_id, day_of_week,
        start_time=time(10, 0),
        end_time=time(10, 15),
        reason="Café da Manhã"
    )

    afternoon_break = create_recurring_break(
        db, professional_id, day_of_week,
        start_time=time(15, 0),
        end_time=time(15, 15),
        reason="Café da Tarde"
    )

    return [morning_break, afternoon_break]


def create_multiple_breaks_scenario(
    db: Session,
    professional_id: int,
    day_of_week: int,
    scenario: str = "standard"
) -> List[ProfessionalBreak]:
    """
    Cria cenários pré-definidos de múltiplos breaks.

    Args:
        db: Sessão do banco
        professional_id: ID do profissional
        day_of_week: Dia da semana
        scenario: Tipo de cenário ("standard", "heavy", "light")

    Returns:
        Lista de ProfessionalBreak criados

    Scenarios:
        - "standard": Almoço (12:00-13:00)
        - "heavy": Almoço + 2 cafés (10:00-10:15, 12:00-13:00, 15:00-15:15)
        - "light": Apenas café rápido (10:30-10:45)

    Example:
        >>> # Criar cenário pesado com 3 breaks
        >>> breaks = create_multiple_breaks_scenario(
        ...     db, professional_id=1, day_of_week=0, scenario="heavy"
        ... )
        >>> len(breaks)
        3
    """
    if scenario == "standard":
        return [create_standard_lunch_break(db, professional_id, day_of_week)]

    elif scenario == "heavy":
        lunch = create_standard_lunch_break(db, professional_id, day_of_week)
        coffee_breaks = create_coffee_breaks(db, professional_id, day_of_week)
        return [coffee_breaks[0], lunch, coffee_breaks[1]]

    elif scenario == "light":
        return [create_recurring_break(
            db, professional_id, day_of_week,
            start_time=time(10, 30),
            end_time=time(10, 45),
            reason="Café Rápido"
        )]

    else:
        raise ValueError(f"Cenário desconhecido: {scenario}")


# ============================================
# HELPERS: BREAK RANGES
# ============================================

def breaks_to_ranges(breaks: List[ProfessionalBreak]) -> List[tuple[time, time]]:
    """
    Converte lista de ProfessionalBreak para lista de ranges (start, end).

    Útil para passar para is_slot_available() na Fase 3.

    Args:
        breaks: Lista de ProfessionalBreak

    Returns:
        Lista de tuplas (start_time, end_time)

    Example:
        >>> breaks = create_coffee_breaks(db, 1, 0)
        >>> ranges = breaks_to_ranges(breaks)
        >>> ranges
        [(time(10, 0), time(10, 15)), (time(15, 0), time(15, 15))]
    """
    return [(b.start_time, b.end_time) for b in breaks if b.is_active]


# ============================================
# HELPERS: CÁLCULOS E VALIDAÇÕES
# ============================================

def count_available_slots_with_breaks(
    work_start: time,
    work_end: time,
    service_duration: int,
    interval_minutes: int,
    breaks: List[ProfessionalBreak],
    occupied_ranges: List[tuple[time, time]] = None
) -> int:
    """
    Calcula quantos slots estarão disponíveis considerando breaks.

    Útil para validar expectativas em testes.

    Args:
        work_start: Início do expediente
        work_end: Fim do expediente
        service_duration: Duração do serviço em minutos
        interval_minutes: Intervalo entre slots
        breaks: Lista de breaks
        occupied_ranges: Lista de horários ocupados (opcional)

    Returns:
        Número de slots disponíveis

    Example:
        >>> # Calcular slots disponíveis com 1 break de almoço
        >>> breaks = [create_standard_lunch_break(db, 1, 0)]
        >>> count = count_available_slots_with_breaks(
        ...     time(8, 0), time(18, 0),
        ...     service_duration=30, interval_minutes=15,
        ...     breaks=breaks
        ... )
    """
    from app.utils.time_slots import get_time_slots_between, is_slot_available

    if occupied_ranges is None:
        occupied_ranges = []

    # Gerar slots candidatos
    candidate_slots = get_time_slots_between(
        work_start, work_end,
        service_duration, interval_minutes
    )

    # Converter breaks para ranges
    break_ranges = breaks_to_ranges(breaks)

    # Contar slots disponíveis
    available_count = 0
    for slot_start, slot_end in candidate_slots:
        # Para cada slot, verificar contra TODOS os breaks
        slot_blocked = False

        # Verificar break ranges
        for break_start, break_end in break_ranges:
            from app.utils.time_slots import time_range_overlaps
            if time_range_overlaps(slot_start, slot_end, break_start, break_end):
                slot_blocked = True
                break

        # Verificar occupied ranges
        if not slot_blocked:
            for occ_start, occ_end in occupied_ranges:
                from app.utils.time_slots import time_range_overlaps
                if time_range_overlaps(slot_start, slot_end, occ_start, occ_end):
                    slot_blocked = True
                    break

        if not slot_blocked:
            available_count += 1

    return available_count


# ============================================
# DADOS DE TESTE SAMPLE
# ============================================

SAMPLE_BREAKS_DATA = {
    "lunch_only": [
        {"start_time": time(12, 0), "end_time": time(13, 0), "reason": "Almoço"}
    ],

    "coffee_and_lunch": [
        {"start_time": time(10, 0), "end_time": time(10, 15), "reason": "Café Manhã"},
        {"start_time": time(12, 0), "end_time": time(13, 0), "reason": "Almoço"},
        {"start_time": time(15, 0), "end_time": time(15, 15), "reason": "Café Tarde"}
    ],

    "split_shifts": [
        {"start_time": time(8, 0), "end_time": time(12, 0), "reason": "Intervalo Matutino"},
        {"start_time": time(14, 0), "end_time": time(18, 0), "reason": "Retorno Tarde"}
    ],

    "quick_breaks": [
        {"start_time": time(10, 30), "end_time": time(10, 45), "reason": "Pausa 1"},
        {"start_time": time(14, 30), "end_time": time(14, 45), "reason": "Pausa 2"}
    ]
}


def get_sample_breaks_data(scenario: str) -> List[Dict]:
    """
    Retorna dados de exemplo para criar breaks.

    Args:
        scenario: Nome do cenário (veja SAMPLE_BREAKS_DATA)

    Returns:
        Lista de dicionários com dados de breaks

    Example:
        >>> data = get_sample_breaks_data("lunch_only")
        >>> data[0]["reason"]
        'Almoço'
    """
    if scenario not in SAMPLE_BREAKS_DATA:
        raise ValueError(f"Cenário '{scenario}' não encontrado. Disponíveis: {list(SAMPLE_BREAKS_DATA.keys())}")

    return SAMPLE_BREAKS_DATA[scenario]


# ============================================
# EXEMPLO DE USO
# ============================================
"""
# Em um teste de integração:

def test_availability_with_multiple_breaks(client, test_db):
    # Setup: criar profissional, serviço, etc.
    ...

    # Criar múltiplos breaks usando helper
    breaks = create_multiple_breaks_scenario(
        test_db,
        professional_id=prof_id,
        day_of_week=0,  # Segunda
        scenario="heavy"  # Almoço + 2 cafés
    )

    # Fazer requisição de availability
    response = client.post(f"/api/v1/public/salon/{slug}/availability", ...)

    # Validar que breaks estão sendo respeitados
    available_slots = response.json()["available_slots"]

    # Verificar que nenhum slot sobrepõe com breaks
    break_ranges = breaks_to_ranges(breaks)
    for slot in available_slots:
        slot_time = datetime.strptime(slot["time"], "%H:%M").time()
        # ... validações
"""
