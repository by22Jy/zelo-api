# Fase 3: Algoritmos de Disponibilidade
## Modificação do Core do Sistema de Agendamentos

**Duração Estimada:** 2-3 dias
**Dependências:** Fases 1 e 2 completas
**⚠️ FASE CRÍTICA:** Modifica algoritmo core com cache

---

## 🎯 Objetivos

1. ✅ Modificar `is_slot_available()` para aceitar múltiplos breaks
2. ✅ Atualizar `AvailabilityService._calculate_slots_for_professional()`
3. ✅ Implementar cache para `get_active_breaks_for_date()`
4. ✅ Garantir performance igual ou melhor
5. ✅ Manter backward compatibility temporária

---

## 📦 Modificações

### 1. app/utils/time_slots.py

```python
def is_slot_available(
    slot_start: time,
    slot_end: time,
    break_ranges: List[Tuple[time, time]],  # ✨ NOVO: lista de breaks
    occupied_ranges: List[Tuple[time, time]],
    # DEPRECATED: manter temporariamente para backward compatibility
    break_start: Optional[time] = None,
    break_end: Optional[time] = None
) -> bool:
    """
    Verifica se slot está disponível considerando breaks e ocupações.

    Args:
        slot_start: Início do slot
        slot_end: Fim do slot
        break_ranges: Lista de tuplas (start, end) de intervalos/breaks
        occupied_ranges: Lista de tuplas (start, end) de agendamentos
        break_start: DEPRECATED - usar break_ranges
        break_end: DEPRECATED - usar break_ranges
    """
    import warnings

    # Backward compatibility: converter break antigo
    if break_start and break_end:
        warnings.warn(
            "break_start/break_end deprecated. Use break_ranges",
            DeprecationWarning,
            stacklevel=2
        )
        if break_ranges is None:
            break_ranges = []
        break_ranges = list(break_ranges) + [(break_start, break_end)]

    # Garantir que break_ranges não é None
    if break_ranges is None:
        break_ranges = []

    # Verificar conflitos com TODOS os breaks
    for break_start_iter, break_end_iter in break_ranges:
        if time_range_overlaps(slot_start, slot_end, break_start_iter, break_end_iter):
            return False

    # Verificar conflitos com agendamentos
    for occupied_start, occupied_end in occupied_ranges:
        if time_range_overlaps(slot_start, slot_end, occupied_start, occupied_end):
            return False

    return True
```

---

### 2. app/services/availability_service.py

```python
from app.services.professional_break_service import ProfessionalBreakService

class AvailabilityService:

    @staticmethod
    def _calculate_slots_for_professional(
        db: Session,
        professional: Professional,
        service: Service,
        target_date: date,
        interval_minutes: int,
        salon: Salon
    ) -> List[Dict]:
        """
        MODIFICADO: Usa ProfessionalBreak ao invés de WorkSchedule.break_start/end
        """

        # Camada 2: Buscar WorkSchedule
        day_of_week = target_date.weekday()
        work_schedule = db.query(WorkSchedule).filter(
            WorkSchedule.professional_id == professional.id,
            WorkSchedule.day_of_week == day_of_week,
            WorkSchedule.is_available
        ).first()

        if not work_schedule:
            return []

        # Camada 3: Gerar slots base
        candidate_slots = get_time_slots_between(
            start_time=work_schedule.start_time,
            end_time=work_schedule.end_time,
            slot_duration_minutes=service.duration_minutes,
            interval_minutes=interval_minutes
        )

        # ✨ NOVO: Buscar intervalos customizados
        professional_breaks = ProfessionalBreakService.get_active_breaks_for_date(
            db, professional.id, target_date
        )

        # Converter breaks para ranges
        break_ranges = [
            (pb.start_time, pb.end_time)
            for pb in professional_breaks
        ]

        # Camada 4: Buscar agendamentos existentes
        existing_appointments = db.query(Appointment).filter(
            Appointment.professional_id == professional.id,
            Appointment.appointment_date == target_date,
            Appointment.status.in_([
                AppointmentStatus.CONFIRMED,
                AppointmentStatus.COMPLETED
            ])
        ).all()

        occupied_ranges = [
            (appt.appointment_time, appt.end_time)
            for appt in existing_appointments
        ]

        # Camada 5: Filtrar slots disponíveis
        available_slots = []

        for slot_start, slot_end in candidate_slots:
            # ✨ MODIFICADO: usar break_ranges
            if is_slot_available(
                slot_start=slot_start,
                slot_end=slot_end,
                break_ranges=break_ranges,      # ✨ Nova lista
                occupied_ranges=occupied_ranges
            ):
                available_slots.append({
                    "time": slot_start.strftime("%H:%M"),
                    "end_time": slot_end.strftime("%H:%M"),
                    "professional_id": professional.id,
                    "slot_start_obj": slot_start,
                })

        # Camada 6: Validar antecedência mínima
        if target_date == date.today():
            available_slots = AvailabilityService._filter_by_min_advance(
                slots=available_slots,
                min_booking_minutes=salon.min_booking_minutes,
                target_date=target_date
            )

        return available_slots

    # Mesmo para check_slot_availability, find_available_professional, etc
```

---

### 3. Cache para get_active_breaks_for_date()

```python
# Em app/services/professional_break_service.py

from app.core.cache import cached

@staticmethod
@cached(ttl_seconds=300, key_prefix="prof_breaks")
def get_active_breaks_for_date(
    db: Session,
    professional_id: int,
    target_date: date
) -> List[ProfessionalBreak]:
    """Busca intervalos ativos (CACHED 5min)"""
    # ... código existente
```

---

### 4. Cache Invalidation

```python
# Em app/services/professional_break_service.py

from app.core.cache import invalidate_cache

@staticmethod
def create_recurring_break(...):
    # ... criar break
    db.commit()

    # Invalidar cache de disponibilidade
    invalidate_cache(f"availability:*:professional_id={professional_id}:*")
    invalidate_cache(f"prof_breaks:professional_id={professional_id}:*")

    return break_obj

# Mesmo para update_break(), delete_break()
```

---

## ✅ Checklist

- [ ] `is_slot_available()` modificado
- [ ] Backward compatibility implementada
- [ ] `_calculate_slots_for_professional()` usando breaks customizados
- [ ] Cache em `get_active_breaks_for_date()`
- [ ] Invalidação de cache implementada
- [ ] Testes de performance (comparar antes/depois)
- [ ] Testes de availability passando
- [ ] Smoke tests em staging

---

## 🚨 Rollback Plan

Se algo der errado:
```python
# Feature flag para voltar ao sistema antigo
if not settings.USE_CUSTOM_BREAKS:
    # Usar WorkSchedule.break_start/break_end (sistema antigo)
    break_ranges = []
    if work_schedule.break_start and work_schedule.break_end:
        break_ranges = [(work_schedule.break_start, work_schedule.break_end)]
else:
    # Usar ProfessionalBreak (sistema novo)
    professional_breaks = ProfessionalBreakService.get_active_breaks_for_date(...)
    break_ranges = [(pb.start_time, pb.end_time) for pb in professional_breaks]
```

---

**Próximo:** [Fase 4 - Migration de Dados](./fase4_migration.md)
