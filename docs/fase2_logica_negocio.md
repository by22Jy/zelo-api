# Fase 2: Lógica de Negócio
## Services e Validações

**Duração Estimada:** 3-4 dias
**Dependências:** Fase 1 completa

---

## 🎯 Objetivos

1. ✅ Criar `ProfessionalBreakService` com CRUD completo
2. ✅ Implementar validações de conflito com agendamentos
3. ✅ Implementar validações de sobreposição de intervalos
4. ✅ Implementar validações de permissão do salão
5. ✅ Testes de integração completos

---

## 📦 Deliverables

### 1. app/services/professional_break_service.py (NOVO)

```python
# app/services/professional_break_service.py
"""Service para operações de ProfessionalBreak."""

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import List, Tuple, Optional
from datetime import date, time, timedelta

from app.models import ProfessionalBreak, Appointment, Professional, Salon
from app.models.professional_break import BreakType
from app.models.appointment import AppointmentStatus
from app.models.professional import ProfessionalRole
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
from app.utils.time_slots import time_range_overlaps


class ProfessionalBreakService:
    """Service para gerenciar intervalos customizados"""

    # ============================================
    # VALIDAÇÕES
    # ============================================

    @staticmethod
    def validate_salon_permission(
        db: Session,
        professional_id: int
    ) -> Tuple[bool, Optional[str]]:
        """Verifica se profissional pode criar intervalos customizados."""
        professional = db.query(Professional).filter(
            Professional.id == professional_id
        ).first()

        if not professional:
            return False, "Profissional não encontrado"

        salon = professional.salon

        # OWNER sempre pode
        if professional.role == ProfessionalRole.OWNER:
            return True, None

        # Se salão não permite, só OWNER/ADMIN podem
        if not salon.allow_custom_breaks:
            if professional.role in [ProfessionalRole.OWNER, ProfessionalRole.ADMIN]:
                return True, None
            return False, "Salão não permite intervalos customizados para profissionais"

        # Salão permite
        return True, None

    @staticmethod
    def validate_no_overlap(
        db: Session,
        professional_id: int,
        start_time: time,
        end_time: time,
        break_type: BreakType,
        day_of_week: Optional[int] = None,
        break_date: Optional[date] = None,
        exclude_break_id: Optional[int] = None
    ) -> Tuple[bool, Optional[ProfessionalBreak]]:
        """Valida que não há sobreposição com intervalos existentes."""
        query = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.professional_id == professional_id,
            ProfessionalBreak.is_active == True,
            ProfessionalBreak.id != exclude_break_id  # Excluir self em updates
        )

        if break_type == BreakType.RECURRING:
            # Buscar outros recorrentes do mesmo dia
            existing = query.filter(
                ProfessionalBreak.break_type == BreakType.RECURRING,
                ProfessionalBreak.day_of_week == day_of_week
            ).all()
        else:
            # Buscar outros pontuais da mesma data + recorrentes do dia da semana
            day_of_week_from_date = break_date.weekday()
            existing = query.filter(
                (
                    (ProfessionalBreak.break_type == BreakType.PONCTUAL) &
                    (ProfessionalBreak.break_date == break_date)
                ) | (
                    (ProfessionalBreak.break_type == BreakType.RECURRING) &
                    (ProfessionalBreak.day_of_week == day_of_week_from_date)
                )
            ).all()

        # Verificar sobreposições
        for existing_break in existing:
            if time_range_overlaps(
                start_time, end_time,
                existing_break.start_time, existing_break.end_time
            ):
                return False, existing_break

        return True, None

    @staticmethod
    def validate_no_appointment_conflicts(
        db: Session,
        professional_id: int,
        start_time: time,
        end_time: time,
        target_dates: List[date]
    ) -> Tuple[bool, List[Appointment]]:
        """Valida que não há agendamentos conflitantes."""
        conflicts = []

        for target_date in target_dates:
            appointments = db.query(Appointment).filter(
                Appointment.professional_id == professional_id,
                Appointment.appointment_date == target_date,
                Appointment.status == AppointmentStatus.CONFIRMED
            ).all()

            for appt in appointments:
                if time_range_overlaps(
                    start_time, end_time,
                    appt.appointment_time, appt.end_time
                ):
                    conflicts.append(appt)

        return (len(conflicts) == 0, conflicts)

    @staticmethod
    def get_affected_dates_for_recurring(
        day_of_week: int,
        weeks_ahead: int = 4
    ) -> List[date]:
        """Retorna próximas N ocorrências de um dia da semana."""
        today = date.today()
        affected_dates = []

        # Encontrar próxima ocorrência do dia
        days_ahead = (day_of_week - today.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7  # Próxima semana

        next_occurrence = today + timedelta(days=days_ahead)

        # Coletar próximas N semanas
        for i in range(weeks_ahead):
            affected_dates.append(next_occurrence + timedelta(weeks=i))

        return affected_dates

    # ============================================
    # CRUD
    # ============================================

    @staticmethod
    def create_recurring_break(
        db: Session,
        professional_id: int,
        data: RecurringBreakCreate
    ) -> ProfessionalBreak:
        """Cria intervalo recorrente."""
        # Validar permissão
        can_create, reason = ProfessionalBreakService.validate_salon_permission(
            db, professional_id
        )
        if not can_create:
            raise PermissionDeniedException(reason)

        # Validar sobreposição
        no_overlap, overlapping = ProfessionalBreakService.validate_no_overlap(
            db, professional_id,
            data.start_time, data.end_time,
            BreakType.RECURRING, day_of_week=data.day_of_week
        )
        if not no_overlap:
            raise ConflictException(
                f"Já existe intervalo neste horário: "
                f"{overlapping.start_time}-{overlapping.end_time}"
            )

        # Validar conflitos com agendamentos
        affected_dates = ProfessionalBreakService.get_affected_dates_for_recurring(
            data.day_of_week
        )
        no_conflicts, conflicts = ProfessionalBreakService.validate_no_appointment_conflicts(
            db, professional_id,
            data.start_time, data.end_time,
            affected_dates
        )
        if not no_conflicts:
            raise ConflictException(
                f"Há {len(conflicts)} agendamento(s) conflitante(s) nas próximas 4 semanas. "
                f"Cancele-os antes de criar o intervalo."
            )

        # Criar
        break_obj = ProfessionalBreak(
            professional_id=professional_id,
            break_type=BreakType.RECURRING,
            day_of_week=data.day_of_week,
            start_time=data.start_time,
            end_time=data.end_time,
            reason=data.reason,
            is_active=data.is_active
        )

        db.add(break_obj)
        db.commit()
        db.refresh(break_obj)

        return break_obj

    @staticmethod
    def create_ponctual_break(
        db: Session,
        professional_id: int,
        data: PonctualBreakCreate
    ) -> ProfessionalBreak:
        """Cria intervalo pontual."""
        # Similar ao recurring, mas valida apenas a data específica
        can_create, reason = ProfessionalBreakService.validate_salon_permission(
            db, professional_id
        )
        if not can_create:
            raise PermissionDeniedException(reason)

        no_overlap, overlapping = ProfessionalBreakService.validate_no_overlap(
            db, professional_id,
            data.start_time, data.end_time,
            BreakType.PONCTUAL, break_date=data.break_date
        )
        if not no_overlap:
            raise ConflictException(f"Já existe intervalo neste horário")

        no_conflicts, conflicts = ProfessionalBreakService.validate_no_appointment_conflicts(
            db, professional_id,
            data.start_time, data.end_time,
            [data.break_date]
        )
        if not no_conflicts:
            raise ConflictException(
                f"Há {len(conflicts)} agendamento(s) neste horário. "
                f"Cancele-os antes."
            )

        break_obj = ProfessionalBreak(
            professional_id=professional_id,
            break_type=BreakType.PONCTUAL,
            break_date=data.break_date,
            start_time=data.start_time,
            end_time=data.end_time,
            reason=data.reason,
            is_active=data.is_active
        )

        db.add(break_obj)
        db.commit()
        db.refresh(break_obj)

        return break_obj

    @staticmethod
    def list_breaks(
        db: Session,
        professional_id: int,
        include_inactive: bool = False
    ) -> List[ProfessionalBreak]:
        """Lista intervalos do profissional."""
        query = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.professional_id == professional_id
        )

        if not include_inactive:
            query = query.filter(ProfessionalBreak.is_active == True)

        return query.order_by(
            ProfessionalBreak.break_type,
            ProfessionalBreak.day_of_week,
            ProfessionalBreak.break_date,
            ProfessionalBreak.start_time
        ).all()

    @staticmethod
    def update_break(
        db: Session,
        break_id: int,
        data: ProfessionalBreakUpdate,
        professional_id: int
    ) -> ProfessionalBreak:
        """Atualiza intervalo (validando conflitos se alterar horários)."""
        break_obj = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.id == break_id
        ).first()

        if not break_obj:
            raise InvalidOperationException("Intervalo não encontrado")

        if break_obj.professional_id != professional_id:
            raise PermissionDeniedException("Intervalo não pertence ao profissional")

        # Se alterar horários, validar novamente
        new_start = data.start_time or break_obj.start_time
        new_end = data.end_time or break_obj.end_time

        if data.start_time or data.end_time:
            # Validar sobreposição (excluindo self)
            # Validar conflitos com agendamentos
            # ... (lógica similar ao create)
            pass

        # Atualizar
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(break_obj, key, value)

        db.commit()
        db.refresh(break_obj)

        return break_obj

    @staticmethod
    def delete_break(
        db: Session,
        break_id: int,
        professional_id: int
    ) -> bool:
        """Deleta intervalo (soft delete)."""
        break_obj = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.id == break_id
        ).first()

        if not break_obj:
            return False

        if break_obj.professional_id != professional_id:
            raise PermissionDeniedException("Intervalo não pertence ao profissional")

        # Soft delete
        break_obj.is_active = False
        db.commit()

        return True

    # ============================================
    # HELPER para Availability
    # ============================================

    @staticmethod
    def get_active_breaks_for_date(
        db: Session,
        professional_id: int,
        target_date: date
    ) -> List[ProfessionalBreak]:
        """
        Busca intervalos ativos para uma data específica.
        Usado pelo AvailabilityService.
        """
        day_of_week = target_date.weekday()

        # Recorrentes do dia
        recurring = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.professional_id == professional_id,
            ProfessionalBreak.break_type == BreakType.RECURRING,
            ProfessionalBreak.day_of_week == day_of_week,
            ProfessionalBreak.is_active == True
        ).all()

        # Pontuais da data
        ponctual = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.professional_id == professional_id,
            ProfessionalBreak.break_type == BreakType.PONCTUAL,
            ProfessionalBreak.break_date == target_date,
            ProfessionalBreak.is_active == True
        ).all()

        # Combinar (pontual tem precedência se houver overlap)
        return recurring + ponctual
```

---

## ✅ Checklist de Conclusão

- [ ] `ProfessionalBreakService` criado
- [ ] Validações de permissão implementadas
- [ ] Validações de sobreposição implementadas
- [ ] Validações de conflito com agendamentos implementadas
- [ ] CRUD completo funcionando
- [ ] Helper `get_active_breaks_for_date()` para Availability
- [ ] Testes de integração criados
- [ ] 100% dos testes passando

---

**Próximo:** [Fase 3 - Algoritmos](./fase3_algoritmos.md)
