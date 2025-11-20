# ============================================
# app/utils/time_slots.py
# ============================================
"""
Utilitários para manipulação de horários e slots de tempo.

Funções essenciais para o sistema de agendamentos:
- Geração de slots de tempo
- Verificação de conflitos
- Cálculos de duração
- Formatação de horários
"""

from datetime import time, datetime, timedelta, date
from typing import List, Tuple, Optional


def generate_time_slots(
    start_time: time,
    end_time: time,
    interval_minutes: int = 15
) -> List[time]:
    """
    Gera lista de horários em intervalos regulares.
    
    Args:
        start_time: Horário de início (ex: 09:00)
        end_time: Horário de término (ex: 18:00)
        interval_minutes: Intervalo em minutos (padrão: 15)
        
    Returns:
        Lista de objetos time
        
    Examples:
        >>> slots = generate_time_slots(time(9, 0), time(10, 0), 15)
        >>> [str(s) for s in slots]
        ['09:00:00', '09:15:00', '09:30:00', '09:45:00', '10:00:00']
        
        >>> slots = generate_time_slots(time(14, 0), time(15, 0), 30)
        >>> [str(s) for s in slots]
        ['14:00:00', '14:30:00', '15:00:00']
    """
    slots = []
    
    # Converter time para datetime para facilitar cálculos
    current_datetime = datetime.combine(date.today(), start_time)
    end_datetime = datetime.combine(date.today(), end_time)
    
    # Gerar slots
    while current_datetime <= end_datetime:
        slots.append(current_datetime.time())
        current_datetime += timedelta(minutes=interval_minutes)
    
    return slots


def add_minutes_to_time(base_time: time, minutes: int) -> time:
    """
    Adiciona minutos a um horário.
    
    Args:
        base_time: Horário base
        minutes: Minutos a adicionar (pode ser negativo)
        
    Returns:
        Novo horário
        
    Examples:
        >>> add_minutes_to_time(time(9, 0), 30)
        datetime.time(9, 30)
        
        >>> add_minutes_to_time(time(9, 45), 20)
        datetime.time(10, 5)
        
        >>> add_minutes_to_time(time(10, 0), -15)
        datetime.time(9, 45)
    """
    dt = datetime.combine(date.today(), base_time)
    dt += timedelta(minutes=minutes)
    return dt.time()


def time_range_overlaps(
    start1: time,
    end1: time,
    start2: time,
    end2: time
) -> bool:
    """
    Verifica se dois intervalos de tempo se sobrepõem.
    
    Args:
        start1: Início do intervalo 1
        end1: Fim do intervalo 1
        start2: Início do intervalo 2
        end2: Fim do intervalo 2
        
    Returns:
        True se há sobreposição, False caso contrário
        
    Examples:
        >>> time_range_overlaps(
        ...     time(9, 0), time(10, 0),    # 09:00-10:00
        ...     time(9, 30), time(10, 30)   # 09:30-10:30
        ... )
        True
        
        >>> time_range_overlaps(
        ...     time(9, 0), time(10, 0),    # 09:00-10:00
        ...     time(10, 0), time(11, 0)    # 10:00-11:00
        ... )
        False  # Apenas tocam, não sobrepõem
        
        >>> time_range_overlaps(
        ...     time(9, 0), time(10, 0),    # 09:00-10:00
        ...     time(11, 0), time(12, 0)    # 11:00-12:00
        ... )
        False
    """
    # Converter para datetime para comparação
    dt1_start = datetime.combine(date.today(), start1)
    dt1_end = datetime.combine(date.today(), end1)
    dt2_start = datetime.combine(date.today(), start2)
    dt2_end = datetime.combine(date.today(), end2)
    
    # Verificar sobreposição
    # NÃO sobrepõe se: fim1 <= início2 OU fim2 <= início1
    # Sobrepõe se: NOT (acima)
    return not (dt1_end <= dt2_start or dt2_end <= dt1_start)


def is_time_in_range(
    check_time: time,
    start_time: time,
    end_time: time,
    inclusive_start: bool = True,
    inclusive_end: bool = False
) -> bool:
    """
    Verifica se um horário está dentro de um intervalo.
    
    Args:
        check_time: Horário a verificar
        start_time: Início do intervalo
        end_time: Fim do intervalo
        inclusive_start: Se True, start_time está incluído
        inclusive_end: Se True, end_time está incluído
        
    Returns:
        True se está no intervalo, False caso contrário
        
    Examples:
        >>> is_time_in_range(time(9, 30), time(9, 0), time(10, 0))
        True
        
        >>> is_time_in_range(time(9, 0), time(9, 0), time(10, 0))
        True  # inclusive_start=True por padrão
        
        >>> is_time_in_range(time(10, 0), time(9, 0), time(10, 0))
        False  # inclusive_end=False por padrão
        
        >>> is_time_in_range(
        ...     time(10, 0), time(9, 0), time(10, 0),
        ...     inclusive_end=True
        ... )
        True
    """
    if inclusive_start and inclusive_end:
        return start_time <= check_time <= end_time
    elif inclusive_start:
        return start_time <= check_time < end_time
    elif inclusive_end:
        return start_time < check_time <= end_time
    else:
        return start_time < check_time < end_time


def calculate_duration_minutes(start_time: time, end_time: time) -> int:
    """
    Calcula duração em minutos entre dois horários.
    
    Args:
        start_time: Horário de início
        end_time: Horário de término
        
    Returns:
        Duração em minutos (sempre positivo)
        
    Examples:
        >>> calculate_duration_minutes(time(9, 0), time(10, 30))
        90
        
        >>> calculate_duration_minutes(time(14, 15), time(15, 0))
        45
        
        >>> calculate_duration_minutes(time(10, 0), time(10, 0))
        0
    """
    dt_start = datetime.combine(date.today(), start_time)
    dt_end = datetime.combine(date.today(), end_time)
    
    # Se end_time for menor que start_time, assumir dia seguinte
    if dt_end < dt_start:
        dt_end += timedelta(days=1)
    
    duration = dt_end - dt_start
    return int(duration.total_seconds() / 60)


def format_time_range(start_time: time, end_time: time) -> str:
    """
    Formata intervalo de tempo para exibição.
    
    Args:
        start_time: Horário de início
        end_time: Horário de término
        
    Returns:
        String formatada
        
    Examples:
        >>> format_time_range(time(9, 0), time(10, 30))
        '09:00 - 10:30'
        
        >>> format_time_range(time(14, 15), time(15, 0))
        '14:15 - 15:00'
    """
    return f"{start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}"


def format_minutes_to_text(minutes: int, short: bool = False) -> str:
    """
    Converte minutos para texto legível.
    
    Args:
        minutes: Quantidade de minutos
        short: Se True, usa formato curto (2h30min vs 2 horas e 30 minutos)
        
    Returns:
        Texto formatado
        
    Examples:
        >>> format_minutes_to_text(15)
        '15 minutos'
        
        >>> format_minutes_to_text(60)
        '1 hora'
        
        >>> format_minutes_to_text(90)
        '1 hora e 30 minutos'
        
        >>> format_minutes_to_text(150)
        '2 horas e 30 minutos'
        
        >>> format_minutes_to_text(150, short=True)
        '2h30min'
        
        >>> format_minutes_to_text(120, short=True)
        '2h'
    """
    if minutes < 60:
        return f"{minutes} minutos" if not short else f"{minutes}min"
    
    hours = minutes // 60
    remaining_minutes = minutes % 60
    
    if short:
        if remaining_minutes == 0:
            return f"{hours}h"
        return f"{hours}h{remaining_minutes}min"
    
    # Formato longo
    hour_text = "hora" if hours == 1 else "horas"
    
    if remaining_minutes == 0:
        return f"{hours} {hour_text}"
    
    minute_text = "minuto" if remaining_minutes == 1 else "minutos"
    return f"{hours} {hour_text} e {remaining_minutes} {minute_text}"


def get_time_slots_between(
    start_time: time,
    end_time: time,
    slot_duration_minutes: int,
    interval_minutes: int = 15
) -> List[Tuple[time, time]]:
    """
    Gera slots de tempo (início, fim) entre dois horários.
    
    Útil para gerar horários disponíveis considerando a duração do serviço.
    
    Args:
        start_time: Horário de início do período
        end_time: Horário de término do período
        slot_duration_minutes: Duração de cada slot (ex: 30min para um corte)
        interval_minutes: Intervalo entre início de slots (ex: 15min)
        
    Returns:
        Lista de tuplas (início_slot, fim_slot)
        
    Examples:
        >>> slots = get_time_slots_between(
        ...     time(9, 0), time(10, 0),
        ...     slot_duration_minutes=30,
        ...     interval_minutes=15
        ... )
        >>> [(s.strftime('%H:%M'), e.strftime('%H:%M')) for s, e in slots]
        [('09:00', '09:30'), ('09:15', '09:45'), ('09:30', '10:00')]
    """
    slots = []
    
    current_datetime = datetime.combine(date.today(), start_time)
    end_datetime = datetime.combine(date.today(), end_time)
    
    while True:
        slot_start = current_datetime.time()
        slot_end_datetime = current_datetime + timedelta(minutes=slot_duration_minutes)
        slot_end = slot_end_datetime.time()
        
        # Verificar se o slot completo cabe no período
        if slot_end_datetime <= end_datetime:
            slots.append((slot_start, slot_end))
        else:
            break
        
        # Avançar para próximo slot
        current_datetime += timedelta(minutes=interval_minutes)
    
    return slots


def is_slot_available(
    slot_start: time,
    slot_end: time,
    break_start: Optional[time] = None,
    break_end: Optional[time] = None,
    occupied_ranges: Optional[List[Tuple[time, time]]] = None,
    break_ranges: Optional[List[Tuple[time, time]]] = None
) -> bool:
    """
    Verifica se um slot está disponível considerando intervalos e ocupações.

    Args:
        slot_start: Início do slot a verificar
        slot_end: Fim do slot a verificar
        break_start: [DEPRECATED] Use break_ranges. Início do intervalo de descanso
        break_end: [DEPRECATED] Use break_ranges. Fim do intervalo de descanso
        occupied_ranges: Lista de tuplas (início, fim) de horários ocupados
        break_ranges: Lista de tuplas (início, fim) de intervalos de descanso

    Returns:
        True se slot está disponível, False caso contrário

    Examples:
        >>> # Verificar slot 09:00-09:30 (parâmetros antigos)
        >>> # Break: 12:00-13:00
        >>> # Ocupado: [(10:00, 10:30)]
        >>> is_slot_available(
        ...     time(9, 0), time(9, 30),
        ...     time(12, 0), time(13, 0),
        ...     [(time(10, 0), time(10, 30))]
        ... )
        True

        >>> # Verificar slot 10:00-10:30 (conflita com ocupado)
        >>> is_slot_available(
        ...     time(10, 0), time(10, 30),
        ...     time(12, 0), time(13, 0),
        ...     [(time(10, 0), time(10, 30))]
        ... )
        False

        >>> # Verificar slot 12:00-12:30 (conflita com break)
        >>> is_slot_available(
        ...     time(12, 0), time(12, 30),
        ...     time(12, 0), time(13, 0),
        ...     []
        ... )
        False

        >>> # Verificar slot com múltiplos breaks (novo parâmetro)
        >>> is_slot_available(
        ...     time(9, 0), time(9, 30),
        ...     break_ranges=[
        ...         (time(10, 0), time(10, 30)),
        ...         (time(15, 0), time(15, 30))
        ...     ],
        ...     occupied_ranges=[]
        ... )
        True

        >>> # Conflito com segundo break
        >>> is_slot_available(
        ...     time(15, 15), time(15, 45),
        ...     break_ranges=[
        ...         (time(10, 0), time(10, 30)),
        ...         (time(15, 0), time(15, 30))
        ...     ],
        ...     occupied_ranges=[]
        ... )
        False
    """
    # Handle defaults
    if occupied_ranges is None:
        occupied_ranges = []

    # Determine which break logic to use
    breaks_to_check = []

    if break_ranges is not None:
        # New logic: use multiple breaks
        breaks_to_check = break_ranges
    elif break_start and break_end:
        # Legacy logic: convert single break to list
        import warnings
        warnings.warn(
            "break_start and break_end are deprecated. Use break_ranges instead.",
            DeprecationWarning,
            stacklevel=2
        )
        breaks_to_check = [(break_start, break_end)]

    # Verificar conflito com todos os breaks
    for brk_start, brk_end in breaks_to_check:
        if time_range_overlaps(slot_start, slot_end, brk_start, brk_end):
            return False

    # Verificar conflito com horários ocupados
    for occupied_start, occupied_end in occupied_ranges:
        if time_range_overlaps(slot_start, slot_end, occupied_start, occupied_end):
            return False

    return True


def round_time_to_interval(t: time, interval_minutes: int = 15) -> time:
    """
    Arredonda horário para o intervalo mais próximo.
    
    Args:
        t: Horário a arredondar
        interval_minutes: Intervalo em minutos
        
    Returns:
        Horário arredondado
        
    Examples:
        >>> round_time_to_interval(time(9, 7), 15)
        datetime.time(9, 0)
        
        >>> round_time_to_interval(time(9, 8), 15)
        datetime.time(9, 15)
        
        >>> round_time_to_interval(time(9, 23), 15)
        datetime.time(9, 15)
        
        >>> round_time_to_interval(time(9, 38), 15)
        datetime.time(9, 30)
    """
    dt = datetime.combine(date.today(), t)
    
    # Calcular minutos totais desde meia-noite
    total_minutes = dt.hour * 60 + dt.minute
    
    # Arredondar para o intervalo mais próximo
    rounded_minutes = round(total_minutes / interval_minutes) * interval_minutes
    
    # Converter de volta para time
    hours = rounded_minutes // 60
    minutes = rounded_minutes % 60
    
    return time(hours, minutes)