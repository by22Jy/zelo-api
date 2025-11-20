"""
Testes unitários para app/utils/time_slots.py

OBJETIVO: Safety net antes das modificações da Fase 3.

Cobre:
- Todas as funções em time_slots.py
- Casos edge importantes
- is_slot_available() com foco especial (será modificado na Fase 3)
"""

import pytest
from datetime import time
from app.utils.time_slots import (
    generate_time_slots,
    add_minutes_to_time,
    time_range_overlaps,
    is_time_in_range,
    calculate_duration_minutes,
    format_time_range,
    format_minutes_to_text,
    get_time_slots_between,
    is_slot_available,
    round_time_to_interval
)


# ============================================
# TESTES: generate_time_slots()
# ============================================

class TestGenerateTimeSlots:
    """Testes para geração de slots de tempo."""

    def test_generate_15min_intervals(self):
        """Testa geração de slots com intervalo de 15 minutos."""
        slots = generate_time_slots(time(9, 0), time(10, 0), interval_minutes=15)

        assert len(slots) == 5
        assert slots[0] == time(9, 0)
        assert slots[1] == time(9, 15)
        assert slots[2] == time(9, 30)
        assert slots[3] == time(9, 45)
        assert slots[4] == time(10, 0)

    def test_generate_30min_intervals(self):
        """Testa geração de slots com intervalo de 30 minutos."""
        slots = generate_time_slots(time(14, 0), time(15, 0), interval_minutes=30)

        assert len(slots) == 3
        assert slots == [time(14, 0), time(14, 30), time(15, 0)]

    def test_generate_single_hour(self):
        """Testa geração para uma hora completa."""
        slots = generate_time_slots(time(8, 0), time(9, 0), interval_minutes=60)

        assert len(slots) == 2
        assert slots == [time(8, 0), time(9, 0)]

    def test_generate_no_slots(self):
        """Testa quando start_time == end_time."""
        slots = generate_time_slots(time(10, 0), time(10, 0), interval_minutes=15)

        assert len(slots) == 1
        assert slots == [time(10, 0)]


# ============================================
# TESTES: add_minutes_to_time()
# ============================================

class TestAddMinutesToTime:
    """Testes para adição de minutos a horários."""

    def test_add_positive_minutes(self):
        """Testa adição de minutos positivos."""
        result = add_minutes_to_time(time(9, 0), 30)
        assert result == time(9, 30)

    def test_add_minutes_across_hour(self):
        """Testa adição que cruza hora."""
        result = add_minutes_to_time(time(9, 45), 20)
        assert result == time(10, 5)

    def test_add_negative_minutes(self):
        """Testa subtração de minutos."""
        result = add_minutes_to_time(time(10, 0), -15)
        assert result == time(9, 45)

    def test_add_zero_minutes(self):
        """Testa adição de zero minutos."""
        result = add_minutes_to_time(time(14, 30), 0)
        assert result == time(14, 30)


# ============================================
# TESTES: time_range_overlaps()
# ============================================

class TestTimeRangeOverlaps:
    """Testes para verificação de sobreposição de intervalos."""

    def test_overlaps_completely_inside(self):
        """Testa intervalo completamente dentro de outro."""
        assert time_range_overlaps(
            time(9, 0), time(12, 0),   # 09:00-12:00
            time(10, 0), time(11, 0)   # 10:00-11:00 (dentro)
        ) is True

    def test_overlaps_partial_start(self):
        """Testa sobreposição parcial no início."""
        assert time_range_overlaps(
            time(9, 0), time(10, 0),    # 09:00-10:00
            time(9, 30), time(10, 30)   # 09:30-10:30 (sobrepõe)
        ) is True

    def test_overlaps_partial_end(self):
        """Testa sobreposição parcial no fim."""
        assert time_range_overlaps(
            time(9, 30), time(10, 30),  # 09:30-10:30
            time(9, 0), time(10, 0)     # 09:00-10:00 (sobrepõe)
        ) is True

    def test_no_overlap_adjacent(self):
        """Testa intervalos adjacentes (tocam mas não sobrepõem)."""
        assert time_range_overlaps(
            time(9, 0), time(10, 0),    # 09:00-10:00
            time(10, 0), time(11, 0)    # 10:00-11:00 (toca)
        ) is False

    def test_no_overlap_separated(self):
        """Testa intervalos separados."""
        assert time_range_overlaps(
            time(9, 0), time(10, 0),    # 09:00-10:00
            time(11, 0), time(12, 0)    # 11:00-12:00 (separado)
        ) is False

    def test_overlaps_exact_same(self):
        """Testa intervalos idênticos."""
        assert time_range_overlaps(
            time(9, 0), time(10, 0),
            time(9, 0), time(10, 0)
        ) is True


# ============================================
# TESTES: is_time_in_range()
# ============================================

class TestIsTimeInRange:
    """Testes para verificação de horário em intervalo."""

    def test_time_inside_range(self):
        """Testa horário dentro do intervalo."""
        assert is_time_in_range(
            time(9, 30),
            time(9, 0),
            time(10, 0)
        ) is True

    def test_time_at_start_inclusive(self):
        """Testa horário no início (inclusive por padrão)."""
        assert is_time_in_range(
            time(9, 0),
            time(9, 0),
            time(10, 0),
            inclusive_start=True
        ) is True

    def test_time_at_end_exclusive(self):
        """Testa horário no fim (exclusive por padrão)."""
        assert is_time_in_range(
            time(10, 0),
            time(9, 0),
            time(10, 0),
            inclusive_end=False
        ) is False

    def test_time_at_end_inclusive(self):
        """Testa horário no fim (inclusive quando especificado)."""
        assert is_time_in_range(
            time(10, 0),
            time(9, 0),
            time(10, 0),
            inclusive_end=True
        ) is True

    def test_time_before_range(self):
        """Testa horário antes do intervalo."""
        assert is_time_in_range(
            time(8, 0),
            time(9, 0),
            time(10, 0)
        ) is False

    def test_time_after_range(self):
        """Testa horário depois do intervalo."""
        assert is_time_in_range(
            time(11, 0),
            time(9, 0),
            time(10, 0)
        ) is False


# ============================================
# TESTES: calculate_duration_minutes()
# ============================================

class TestCalculateDurationMinutes:
    """Testes para cálculo de duração em minutos."""

    def test_duration_90_minutes(self):
        """Testa duração de 1h30min."""
        duration = calculate_duration_minutes(time(9, 0), time(10, 30))
        assert duration == 90

    def test_duration_45_minutes(self):
        """Testa duração de 45 minutos."""
        duration = calculate_duration_minutes(time(14, 15), time(15, 0))
        assert duration == 45

    def test_duration_zero(self):
        """Testa duração zero (mesmo horário)."""
        duration = calculate_duration_minutes(time(10, 0), time(10, 0))
        assert duration == 0

    def test_duration_full_day(self):
        """Testa duração de um dia inteiro."""
        duration = calculate_duration_minutes(time(0, 0), time(23, 59))
        assert duration == 1439  # 24h - 1min


# ============================================
# TESTES: format_time_range()
# ============================================

class TestFormatTimeRange:
    """Testes para formatação de intervalos de tempo."""

    def test_format_morning_range(self):
        """Testa formatação de intervalo da manhã."""
        formatted = format_time_range(time(9, 0), time(10, 30))
        assert formatted == "09:00 - 10:30"

    def test_format_afternoon_range(self):
        """Testa formatação de intervalo da tarde."""
        formatted = format_time_range(time(14, 15), time(15, 0))
        assert formatted == "14:15 - 15:00"


# ============================================
# TESTES: format_minutes_to_text()
# ============================================

class TestFormatMinutesToText:
    """Testes para formatação de minutos em texto."""

    def test_format_15_minutes(self):
        """Testa formatação de 15 minutos."""
        assert format_minutes_to_text(15) == "15 minutos"

    def test_format_1_hour(self):
        """Testa formatação de 1 hora."""
        assert format_minutes_to_text(60) == "1 hora"

    def test_format_2_hours(self):
        """Testa formatação de 2 horas."""
        assert format_minutes_to_text(120) == "2 horas"

    def test_format_1_hour_30_minutes(self):
        """Testa formatação de 1h30min."""
        assert format_minutes_to_text(90) == "1 hora e 30 minutos"

    def test_format_2_hours_30_minutes(self):
        """Testa formatação de 2h30min."""
        assert format_minutes_to_text(150) == "2 horas e 30 minutos"

    def test_format_short_2h30min(self):
        """Testa formatação curta de 2h30min."""
        assert format_minutes_to_text(150, short=True) == "2h30min"

    def test_format_short_2h(self):
        """Testa formatação curta de 2h."""
        assert format_minutes_to_text(120, short=True) == "2h"

    def test_format_short_15min(self):
        """Testa formatação curta de 15min."""
        assert format_minutes_to_text(15, short=True) == "15min"


# ============================================
# TESTES: get_time_slots_between()
# ============================================

class TestGetTimeSlotsBetween:
    """Testes para geração de slots (início, fim)."""

    def test_get_slots_30min_service_15min_interval(self):
        """Testa slots de 30min com intervalo de 15min."""
        slots = get_time_slots_between(
            time(9, 0), time(10, 0),
            slot_duration_minutes=30,
            interval_minutes=15
        )

        assert len(slots) == 3
        assert slots[0] == (time(9, 0), time(9, 30))
        assert slots[1] == (time(9, 15), time(9, 45))
        assert slots[2] == (time(9, 30), time(10, 0))

    def test_get_slots_60min_service_30min_interval(self):
        """Testa slots de 60min com intervalo de 30min."""
        slots = get_time_slots_between(
            time(8, 0), time(10, 0),
            slot_duration_minutes=60,
            interval_minutes=30
        )

        assert len(slots) == 3
        assert slots[0] == (time(8, 0), time(9, 0))
        assert slots[1] == (time(8, 30), time(9, 30))
        assert slots[2] == (time(9, 0), time(10, 0))

    def test_get_slots_service_longer_than_period(self):
        """Testa quando duração do serviço é maior que o período."""
        slots = get_time_slots_between(
            time(9, 0), time(9, 30),
            slot_duration_minutes=60,
            interval_minutes=15
        )

        assert len(slots) == 0  # Nenhum slot cabe

    def test_get_slots_exact_fit(self):
        """Testa quando apenas um slot cabe exatamente."""
        slots = get_time_slots_between(
            time(9, 0), time(10, 0),
            slot_duration_minutes=60,
            interval_minutes=30
        )

        # Com intervalo de 30min, cabem 3 slots:
        # 09:00-10:00, 09:30-10:30 (não cabe), 10:00-11:00 (não cabe)
        assert len(slots) == 1
        assert slots[0] == (time(9, 0), time(10, 0))


# ============================================
# TESTES: is_slot_available() - CRÍTICO PARA FASE 3
# ============================================

class TestIsSlotAvailable:
    """
    Testes para is_slot_available() - FUNÇÃO CORE.

    Esta função será modificada na Fase 3 para suportar múltiplos breaks.
    Estes testes servem como safety net.
    """

    # --- Testes Básicos ---

    def test_slot_available_no_conflicts(self):
        """Testa slot disponível sem conflitos."""
        assert is_slot_available(
            slot_start=time(9, 0),
            slot_end=time(9, 30),
            break_start=time(12, 0),
            break_end=time(13, 0),
            occupied_ranges=[]
        ) is True

    def test_slot_conflicts_with_break(self):
        """Testa slot que conflita com break."""
        assert is_slot_available(
            slot_start=time(12, 0),
            slot_end=time(12, 30),
            break_start=time(12, 0),
            break_end=time(13, 0),
            occupied_ranges=[]
        ) is False

    def test_slot_conflicts_with_occupied(self):
        """Testa slot que conflita com horário ocupado."""
        assert is_slot_available(
            slot_start=time(10, 0),
            slot_end=time(10, 30),
            break_start=None,
            break_end=None,
            occupied_ranges=[(time(10, 0), time(10, 30))]
        ) is False

    # --- Testes com Break None ---

    def test_slot_available_no_break(self):
        """Testa slot quando não há break."""
        assert is_slot_available(
            slot_start=time(9, 0),
            slot_end=time(9, 30),
            break_start=None,
            break_end=None,
            occupied_ranges=[]
        ) is True

    def test_slot_with_only_break_start_none(self):
        """Testa com apenas break_start None."""
        # Comportamento atual: Se um é None, ignora break
        assert is_slot_available(
            slot_start=time(12, 15),
            slot_end=time(12, 45),
            break_start=None,
            break_end=time(13, 0),
            occupied_ranges=[]
        ) is True

    def test_slot_with_only_break_end_none(self):
        """Testa com apenas break_end None."""
        assert is_slot_available(
            slot_start=time(12, 15),
            slot_end=time(12, 45),
            break_start=time(12, 0),
            break_end=None,
            occupied_ranges=[]
        ) is True

    # --- Testes de Sobreposição Parcial ---

    def test_slot_partial_overlap_with_break(self):
        """Testa sobreposição parcial com break."""
        # Slot 11:30-12:30, Break 12:00-13:00
        assert is_slot_available(
            slot_start=time(11, 30),
            slot_end=time(12, 30),
            break_start=time(12, 0),
            break_end=time(13, 0),
            occupied_ranges=[]
        ) is False

    def test_slot_adjacent_to_break_before(self):
        """Testa slot adjacente ao break (antes)."""
        # Slot 11:30-12:00, Break 12:00-13:00
        assert is_slot_available(
            slot_start=time(11, 30),
            slot_end=time(12, 0),
            break_start=time(12, 0),
            break_end=time(13, 0),
            occupied_ranges=[]
        ) is True  # Não sobrepõe (apenas toca)

    def test_slot_adjacent_to_break_after(self):
        """Testa slot adjacente ao break (depois)."""
        # Slot 13:00-13:30, Break 12:00-13:00
        assert is_slot_available(
            slot_start=time(13, 0),
            slot_end=time(13, 30),
            break_start=time(12, 0),
            break_end=time(13, 0),
            occupied_ranges=[]
        ) is True  # Não sobrepõe

    # --- Testes com Múltiplos Ocupados ---

    def test_slot_with_multiple_occupied_no_conflict(self):
        """Testa slot com múltiplos ocupados mas sem conflito."""
        assert is_slot_available(
            slot_start=time(10, 30),
            slot_end=time(11, 0),
            break_start=None,
            break_end=None,
            occupied_ranges=[
                (time(9, 0), time(9, 30)),
                (time(10, 0), time(10, 30)),
                (time(11, 0), time(11, 30))
            ]
        ) is True

    def test_slot_with_multiple_occupied_with_conflict(self):
        """Testa slot com múltiplos ocupados com conflito."""
        assert is_slot_available(
            slot_start=time(10, 15),
            slot_end=time(10, 45),
            break_start=None,
            break_end=None,
            occupied_ranges=[
                (time(9, 0), time(9, 30)),
                (time(10, 0), time(10, 30)),  # Conflita
                (time(11, 0), time(11, 30))
            ]
        ) is False

    # --- Testes Combinados (Break + Ocupados) ---

    def test_slot_available_with_break_and_occupied(self):
        """Testa slot disponível com break e ocupados."""
        assert is_slot_available(
            slot_start=time(9, 30),
            slot_end=time(10, 0),
            break_start=time(12, 0),
            break_end=time(13, 0),
            occupied_ranges=[
                (time(9, 0), time(9, 30)),
                (time(10, 0), time(10, 30))
            ]
        ) is True

    def test_slot_conflicts_break_not_occupied(self):
        """Testa slot que conflita com break mas não com ocupados."""
        assert is_slot_available(
            slot_start=time(12, 15),
            slot_end=time(12, 45),
            break_start=time(12, 0),
            break_end=time(13, 0),
            occupied_ranges=[
                (time(9, 0), time(9, 30)),
                (time(10, 0), time(10, 30))
            ]
        ) is False  # Conflita com break

    def test_slot_conflicts_occupied_not_break(self):
        """Testa slot que conflita com ocupado mas não com break."""
        assert is_slot_available(
            slot_start=time(10, 15),
            slot_end=time(10, 45),
            break_start=time(12, 0),
            break_end=time(13, 0),
            occupied_ranges=[
                (time(10, 0), time(10, 30))
            ]
        ) is False  # Conflita com ocupado

    # --- Testes de Lista Vazia ---

    def test_slot_with_empty_occupied_list(self):
        """Testa slot com lista de ocupados vazia."""
        assert is_slot_available(
            slot_start=time(9, 0),
            slot_end=time(9, 30),
            break_start=None,
            break_end=None,
            occupied_ranges=[]
        ) is True


# ============================================
# TESTES: is_slot_available() - MÚLTIPLOS BREAKS (FASE 3)
# ============================================

class TestIsSlotAvailableMultipleBreaks:
    """
    Testes para novo parâmetro break_ranges de is_slot_available().

    Estes testes validam a funcionalidade de múltiplos breaks
    implementada na Fase 3 - Etapa 2.
    """

    def test_multiple_breaks_no_conflict(self):
        """Testa slot que não conflita com nenhum dos múltiplos breaks."""
        assert is_slot_available(
            slot_start=time(9, 0),
            slot_end=time(9, 30),
            break_ranges=[
                (time(10, 0), time(10, 30)),  # Break 1
                (time(15, 0), time(15, 30)),  # Break 2
            ],
            occupied_ranges=[]
        ) is True

    def test_multiple_breaks_conflict_first(self):
        """Testa slot que conflita com o primeiro break."""
        assert is_slot_available(
            slot_start=time(10, 15),
            slot_end=time(10, 45),
            break_ranges=[
                (time(10, 0), time(10, 30)),  # Conflita com este
                (time(15, 0), time(15, 30)),
            ],
            occupied_ranges=[]
        ) is False

    def test_multiple_breaks_conflict_second(self):
        """Testa slot que conflita com o segundo break."""
        assert is_slot_available(
            slot_start=time(15, 15),
            slot_end=time(15, 45),
            break_ranges=[
                (time(10, 0), time(10, 30)),
                (time(15, 0), time(15, 30)),  # Conflita com este
            ],
            occupied_ranges=[]
        ) is False

    def test_empty_break_ranges(self):
        """Testa com lista vazia de breaks."""
        assert is_slot_available(
            slot_start=time(9, 0),
            slot_end=time(9, 30),
            break_ranges=[],
            occupied_ranges=[]
        ) is True

    def test_backward_compatibility_with_warning(self):
        """Testa que parâmetros antigos ainda funcionam mas emitem warning."""
        import warnings

        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")

            result = is_slot_available(
                slot_start=time(12, 0),
                slot_end=time(12, 30),
                break_start=time(12, 0),
                break_end=time(13, 0),
                occupied_ranges=[]
            )

            assert result is False
            assert len(w) == 1
            assert issubclass(w[0].category, DeprecationWarning)
            assert "deprecated" in str(w[0].message).lower()

    def test_break_ranges_overrides_legacy(self):
        """Testa que break_ranges tem prioridade sobre parâmetros antigos."""
        # Se ambos forem fornecidos, break_ranges deve ter prioridade
        assert is_slot_available(
            slot_start=time(9, 0),
            slot_end=time(9, 30),
            break_start=time(12, 0),      # Não conflitaria
            break_end=time(13, 0),
            break_ranges=[                # Mas este CONFLITA
                (time(9, 0), time(9, 30))
            ],
            occupied_ranges=[]
        ) is False

    def test_multiple_breaks_with_occupied(self):
        """Testa múltiplos breaks combinados com horários ocupados."""
        assert is_slot_available(
            slot_start=time(11, 0),
            slot_end=time(11, 30),
            break_ranges=[
                (time(10, 0), time(10, 30)),
                (time(15, 0), time(15, 30)),
            ],
            occupied_ranges=[
                (time(9, 0), time(9, 30)),
                (time(12, 0), time(12, 30))
            ]
        ) is True

    def test_three_breaks_middle_conflict(self):
        """Testa com três breaks e conflito no do meio."""
        assert is_slot_available(
            slot_start=time(12, 15),
            slot_end=time(12, 45),
            break_ranges=[
                (time(10, 0), time(10, 30)),
                (time(12, 0), time(13, 0)),  # Conflita
                (time(15, 0), time(15, 30)),
            ],
            occupied_ranges=[]
        ) is False


# ============================================
# TESTES: round_time_to_interval()
# ============================================

class TestRoundTimeToInterval:
    """Testes para arredondamento de horário."""

    def test_round_down_7min_to_15min(self):
        """Testa arredondamento para baixo (7 → 0)."""
        result = round_time_to_interval(time(9, 7), 15)
        assert result == time(9, 0)

    def test_round_up_8min_to_15min(self):
        """Testa arredondamento para cima (8 → 15)."""
        result = round_time_to_interval(time(9, 8), 15)
        assert result == time(9, 15)

    def test_round_exact_15min(self):
        """Testa horário já arredondado."""
        result = round_time_to_interval(time(9, 15), 15)
        assert result == time(9, 15)

    def test_round_23min_to_15min(self):
        """Testa arredondamento de 23min (arredonda para cima → 30)."""
        result = round_time_to_interval(time(9, 23), 15)
        assert result == time(9, 30)  # 23 está mais próximo de 30 que de 15

    def test_round_38min_to_15min(self):
        """Testa arredondamento de 38min (arredonda para cima → 45)."""
        result = round_time_to_interval(time(9, 38), 15)
        assert result == time(9, 45)  # 38 está mais próximo de 45 que de 30

    def test_round_to_30min_interval(self):
        """Testa arredondamento com intervalo de 30min."""
        result = round_time_to_interval(time(9, 20), 30)
        assert result == time(9, 30)


# ============================================
# TESTES DE REGRESSÃO
# ============================================

class TestRegressionTests:
    """
    Testes de regressão para garantir comportamento após Fase 3.

    IMPORTANTE: Todos estes testes devem CONTINUAR PASSANDO após
    as modificações da Fase 3 (backward compatibility).
    """

    def test_backward_compatibility_single_break(self):
        """
        Testa que comportamento atual (single break) continua funcionando.

        Após Fase 3, break_start e break_end devem ser deprecated mas funcionais.
        """
        # Cenário: Dia de trabalho 09:00-18:00, break 12:00-13:00
        # Ocupados: 10:00-10:30, 14:00-14:30

        occupied = [
            (time(10, 0), time(10, 30)),
            (time(14, 0), time(14, 30))
        ]

        # Slots que devem estar disponíveis
        assert is_slot_available(time(9, 0), time(9, 30), time(12, 0), time(13, 0), occupied) is True
        assert is_slot_available(time(11, 30), time(12, 0), time(12, 0), time(13, 0), occupied) is True
        assert is_slot_available(time(13, 0), time(13, 30), time(12, 0), time(13, 0), occupied) is True

        # Slots que devem estar indisponíveis
        assert is_slot_available(time(12, 0), time(12, 30), time(12, 0), time(13, 0), occupied) is False  # Break
        assert is_slot_available(time(10, 0), time(10, 30), time(12, 0), time(13, 0), occupied) is False  # Ocupado
        assert is_slot_available(time(14, 0), time(14, 30), time(12, 0), time(13, 0), occupied) is False  # Ocupado


# ============================================
# EXECUÇÃO
# ============================================
"""
Para executar os testes:

pytest tests/unit/test_time_slots.py -v

Para executar com coverage:

pytest tests/unit/test_time_slots.py -v --cov=app.utils.time_slots --cov-report=term-missing

IMPORTANTE:
- Execute ANTES de modificar is_slot_available() na Fase 3
- Todos os testes devem passar antes e depois das modificações
- Se algum teste quebrar após Fase 3, é sinal de breaking change
"""
