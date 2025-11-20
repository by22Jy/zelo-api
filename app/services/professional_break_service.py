"""
Service para operações de ProfessionalBreak.

Responsabilidades:
- Validações de permissão do salão
- Validações de sobreposição de intervalos
- Validações de conflitos com agendamentos
- CRUD completo de intervalos customizados
- Helper para AvailabilityService
"""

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
from app.core.cache import cached, cache
from app.utils.time_slots import time_range_overlaps


class ProfessionalBreakService:
    """
    Service para gerenciar intervalos customizados de profissionais.

    Métodos de Validação:
    - validate_salon_permission(): Verifica se profissional pode criar intervalos
    - validate_no_overlap(): Verifica sobreposição com outros intervalos
    - validate_no_appointment_conflicts(): Verifica conflitos com agendamentos
    - get_affected_dates_for_recurring(): Calcula datas afetadas por recorrente

    Métodos CRUD:
    - create_recurring_break(): Cria intervalo recorrente
    - create_ponctual_break(): Cria intervalo pontual
    - list_breaks(): Lista intervalos do profissional
    - get_recurring_break(): Busca intervalo recorrente por dia da semana
    - update_break(): Atualiza intervalo
    - delete_break(): Soft delete de intervalo

    Helper para Availability:
    - get_active_breaks_for_date(): Busca intervalos ativos para uma data
    """

    # ============================================
    # VALIDAÇÕES
    # ============================================

    @staticmethod
    def validate_salon_permission(
        db: Session,
        professional_id: int
    ) -> Tuple[bool, Optional[str]]:
        """
        Verifica se profissional pode criar intervalos customizados.

        Regras:
        1. OWNER sempre pode (independente da flag do salão)
        2. ADMIN sempre pode (independente da flag do salão)
        3. PROFESSIONAL só pode se salon.allow_custom_breaks = True

        Args:
            db: Sessão do banco de dados
            professional_id: ID do profissional

        Returns:
            Tuple[bool, Optional[str]]: (pode_criar, motivo_se_nao_pode)

        Examples:
            >>> can_create, reason = validate_salon_permission(db, prof_id)
            >>> if not can_create:
            >>>     raise PermissionDeniedException(reason)
        """
        # Buscar profissional com salon
        professional = db.query(Professional).filter(
            Professional.id == professional_id
        ).first()

        if not professional:
            return False, "Profissional não encontrado"

        salon = professional.salon

        # OWNER sempre pode
        if professional.role == ProfessionalRole.OWNER:
            return True, None

        # ADMIN sempre pode
        if professional.role == ProfessionalRole.ADMIN:
            return True, None

        # PROFESSIONAL depende da flag do salão
        if not salon.allow_custom_breaks:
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
        """
        Valida que não há sobreposição com intervalos existentes.

        Regras:
        1. RECURRING: Não pode sobrepor outros RECURRING do mesmo dia da semana
        2. PONCTUAL: Não pode sobrepor:
           - Outros PONCTUAL da mesma data
           - RECURRING do dia da semana correspondente

        Args:
            db: Sessão do banco de dados
            professional_id: ID do profissional
            start_time: Horário de início do novo intervalo
            end_time: Horário de fim do novo intervalo
            break_type: Tipo do intervalo (RECURRING | PONCTUAL)
            day_of_week: Dia da semana (0-6) para RECURRING
            break_date: Data específica para PONCTUAL
            exclude_break_id: ID do intervalo a excluir (para updates)

        Returns:
            Tuple[bool, Optional[ProfessionalBreak]]:
                (nao_sobrepoe, intervalo_conflitante_se_houver)

        Examples:
            >>> # Validar intervalo recorrente
            >>> no_overlap, conflicting = validate_no_overlap(
            >>>     db, prof_id, time(12,0), time(13,0),
            >>>     BreakType.RECURRING, day_of_week=0
            >>> )
            >>> if not no_overlap:
            >>>     raise ConflictException(f"Conflita com: {conflicting}")
        """
        # Query base: intervalos ativos do profissional
        query = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.professional_id == professional_id,
            ProfessionalBreak.is_active == True
        )

        # Excluir self em caso de update
        if exclude_break_id:
            query = query.filter(ProfessionalBreak.id != exclude_break_id)

        existing_breaks = []

        if break_type == BreakType.RECURRING:
            # Buscar outros RECURRING do mesmo dia da semana
            existing_breaks = query.filter(
                ProfessionalBreak.break_type == BreakType.RECURRING,
                ProfessionalBreak.day_of_week == day_of_week
            ).all()

        else:  # PONCTUAL
            # Buscar PONCTUAL da mesma data + RECURRING do dia da semana
            day_of_week_from_date = break_date.weekday()

            existing_breaks = query.filter(
                (
                    (ProfessionalBreak.break_type == BreakType.PONCTUAL) &
                    (ProfessionalBreak.break_date == break_date)
                ) | (
                    (ProfessionalBreak.break_type == BreakType.RECURRING) &
                    (ProfessionalBreak.day_of_week == day_of_week_from_date)
                )
            ).all()

        # Verificar sobreposições usando time_range_overlaps
        for existing_break in existing_breaks:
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
        """
        Valida que não há agendamentos confirmados conflitantes.

        Regras:
        1. Busca agendamentos CONFIRMED do profissional nas datas afetadas
        2. Verifica se horário do intervalo sobrepõe com horário dos agendamentos
        3. Retorna lista de agendamentos conflitantes

        Args:
            db: Sessão do banco de dados
            professional_id: ID do profissional
            start_time: Horário de início do intervalo
            end_time: Horário de fim do intervalo
            target_dates: Lista de datas a verificar

        Returns:
            Tuple[bool, List[Appointment]]:
                (nao_ha_conflitos, lista_de_agendamentos_conflitantes)

        Examples:
            >>> # Validar intervalo pontual
            >>> no_conflicts, conflicts = validate_no_appointment_conflicts(
            >>>     db, prof_id, time(10,0), time(12,0), [date(2025,11,15)]
            >>> )
            >>> if not no_conflicts:
            >>>     raise ConflictException(f"Há {len(conflicts)} agendamentos conflitantes")
        """
        conflicts = []

        for target_date in target_dates:
            # Buscar agendamentos CONFIRMED do profissional na data
            appointments = db.query(Appointment).filter(
                Appointment.professional_id == professional_id,
                Appointment.appointment_date == target_date,
                Appointment.status == AppointmentStatus.CONFIRMED
            ).all()

            # Verificar sobreposição de horários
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
        """
        Retorna próximas N ocorrências de um dia da semana.

        Usado para validar conflitos de intervalos recorrentes com agendamentos.
        Por padrão, valida as próximas 4 semanas.

        Args:
            day_of_week: Dia da semana (0=segunda, 6=domingo)
            weeks_ahead: Número de semanas a considerar (default: 4)

        Returns:
            List[date]: Lista de datas das próximas N ocorrências

        Examples:
            >>> # Próximas 4 segundas-feiras
            >>> dates = get_affected_dates_for_recurring(day_of_week=0, weeks_ahead=4)
            >>> # [date(2025,11,18), date(2025,11,25), date(2025,12,2), date(2025,12,9)]
        """
        today = date.today()
        affected_dates = []

        # Calcular dias até próxima ocorrência
        days_ahead = (day_of_week - today.weekday()) % 7

        # Se é hoje, pegar a próxima semana
        if days_ahead == 0:
            days_ahead = 7

        # Data da próxima ocorrência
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
        """
        Cria intervalo recorrente (padrão semanal).

        Validações aplicadas:
        1. Profissional tem permissão (validate_salon_permission)
        2. Não sobrepõe intervalos existentes (validate_no_overlap)
        3. Não conflita com agendamentos nas próximas 4 semanas

        Args:
            db: Sessão do banco de dados
            professional_id: ID do profissional
            data: Dados do intervalo recorrente

        Returns:
            ProfessionalBreak: Intervalo criado

        Raises:
            PermissionDeniedException: Se profissional não tem permissão
            ConflictException: Se houver sobreposição ou agendamentos conflitantes

        Examples:
            >>> from datetime import time
            >>> data = RecurringBreakCreate(
            >>>     day_of_week=0,
            >>>     start_time=time(12,0),
            >>>     end_time=time(13,0),
            >>>     reason="Almoço"
            >>> )
            >>> break_obj = ProfessionalBreakService.create_recurring_break(
            >>>     db, prof_id, data
            >>> )
        """
        # 1. Validar permissão
        can_create, reason = ProfessionalBreakService.validate_salon_permission(
            db, professional_id
        )
        if not can_create:
            raise PermissionDeniedException(reason)

        # 2. Validar sobreposição
        no_overlap, overlapping = ProfessionalBreakService.validate_no_overlap(
            db, professional_id,
            data.start_time, data.end_time,
            BreakType.RECURRING, day_of_week=data.day_of_week
        )
        if not no_overlap:
            raise ConflictException(
                f"Já existe intervalo neste horário: "
                f"{overlapping.start_time.strftime('%H:%M')}-"
                f"{overlapping.end_time.strftime('%H:%M')}"
            )

        # 3. Validar conflitos com agendamentos (próximas 4 semanas)
        affected_dates = ProfessionalBreakService.get_affected_dates_for_recurring(
            data.day_of_week, weeks_ahead=4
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

        # 4. Criar intervalo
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

        # Invalidar cache de breaks e availability
        cache.delete_by_prefix("professional_breaks:get_active_breaks_for_date")
        cache.delete_by_prefix("availability:get_available_slots")

        return break_obj

    @staticmethod
    def create_ponctual_break(
        db: Session,
        professional_id: int,
        data: PonctualBreakCreate
    ) -> ProfessionalBreak:
        """
        Cria intervalo pontual (data específica).

        Similar ao recurring, mas valida apenas a data específica.

        Validações aplicadas:
        1. Profissional tem permissão
        2. Não sobrepõe intervalos existentes (pontuais + recorrentes do dia)
        3. Não conflita com agendamentos na data específica

        Args:
            db: Sessão do banco de dados
            professional_id: ID do profissional
            data: Dados do intervalo pontual

        Returns:
            ProfessionalBreak: Intervalo criado

        Raises:
            PermissionDeniedException: Se profissional não tem permissão
            ConflictException: Se houver sobreposição ou agendamentos conflitantes
        """
        # 1. Validar permissão
        can_create, reason = ProfessionalBreakService.validate_salon_permission(
            db, professional_id
        )
        if not can_create:
            raise PermissionDeniedException(reason)

        # 2. Validar sobreposição (com pontuais e recorrentes do dia)
        no_overlap, overlapping = ProfessionalBreakService.validate_no_overlap(
            db, professional_id,
            data.start_time, data.end_time,
            BreakType.PONCTUAL, break_date=data.break_date
        )
        if not no_overlap:
            raise ConflictException(
                f"Já existe intervalo neste horário: "
                f"{overlapping.start_time.strftime('%H:%M')}-"
                f"{overlapping.end_time.strftime('%H:%M')}"
            )

        # 3. Validar conflitos com agendamentos (apenas a data específica)
        no_conflicts, conflicts = ProfessionalBreakService.validate_no_appointment_conflicts(
            db, professional_id,
            data.start_time, data.end_time,
            [data.break_date]  # Lista com 1 data
        )
        if not no_conflicts:
            raise ConflictException(
                f"Há {len(conflicts)} agendamento(s) neste horário. "
                f"Cancele-os antes de criar o intervalo."
            )

        # 4. Criar intervalo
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

        # Invalidar cache de breaks e availability
        cache.delete_by_prefix("professional_breaks:get_active_breaks_for_date")
        cache.delete_by_prefix("availability:get_available_slots")

        return break_obj

    @staticmethod
    def list_breaks(
        db: Session,
        professional_id: int,
        include_inactive: bool = False
    ) -> List[ProfessionalBreak]:
        """
        Lista intervalos do profissional.

        Args:
            db: Sessão do banco de dados
            professional_id: ID do profissional
            include_inactive: Se True, inclui intervalos inativos (default: False)

        Returns:
            List[ProfessionalBreak]: Lista de intervalos ordenados

        Ordenação:
        1. break_type (RECURRING primeiro, PONCTUAL depois)
        2. day_of_week (para RECURRING)
        3. break_date (para PONCTUAL)
        4. start_time

        Examples:
            >>> # Listar apenas ativos
            >>> breaks = ProfessionalBreakService.list_breaks(db, prof_id)

            >>> # Listar todos (incluindo inativos)
            >>> all_breaks = ProfessionalBreakService.list_breaks(
            >>>     db, prof_id, include_inactive=True
            >>> )
        """
        query = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.professional_id == professional_id
        )

        # Filtrar apenas ativos (default)
        if not include_inactive:
            query = query.filter(ProfessionalBreak.is_active == True)

        # Ordenar logicamente
        return query.order_by(
            ProfessionalBreak.break_type,      # RECURRING primeiro
            ProfessionalBreak.day_of_week,     # Depois por dia (seg, ter, ...)
            ProfessionalBreak.break_date,      # Depois por data (pontuais)
            ProfessionalBreak.start_time       # Depois por horário
        ).all()

    @staticmethod
    def get_recurring_break(
        db: Session,
        professional_id: int,
        day_of_week: int
    ) -> Optional[ProfessionalBreak]:
        """
        Busca intervalo recorrente ativo de um profissional para um dia da semana.

        Usado pelo dual-write em WorkScheduleService para sincronização.
        Se existem múltiplos breaks recorrentes para o mesmo dia, retorna o primeiro
        criado (critério de desempate por created_at).

        Args:
            db: Sessão do banco de dados
            professional_id: ID do profissional
            day_of_week: Dia da semana (0=segunda, 6=domingo)

        Returns:
            Optional[ProfessionalBreak]: Intervalo encontrado ou None

        Examples:
            >>> # Buscar intervalo recorrente de segunda-feira
            >>> break_obj = ProfessionalBreakService.get_recurring_break(
            >>>     db, prof_id, day_of_week=0
            >>> )
            >>> if break_obj:
            >>>     print(f"Break: {break_obj.start_time}-{break_obj.end_time}")
            >>> else:
            >>>     print("Nenhum intervalo recorrente para este dia")
        """
        return db.query(ProfessionalBreak).filter(
            ProfessionalBreak.professional_id == professional_id,
            ProfessionalBreak.break_type == BreakType.RECURRING,
            ProfessionalBreak.day_of_week == day_of_week,
            ProfessionalBreak.is_active == True
        ).order_by(
            ProfessionalBreak.created_at.asc()  # Primeiro criado tem precedência
        ).first()

    @staticmethod
    def update_break(
        db: Session,
        break_id: int,
        data: ProfessionalBreakUpdate,
        professional_id: int
    ) -> ProfessionalBreak:
        """
        Atualiza intervalo existente.

        Se alterar horários (start_time ou end_time), re-valida:
        - Sobreposição com outros intervalos
        - Conflitos com agendamentos

        Não permite alterar: break_type, day_of_week, break_date
        Para isso, deve deletar e criar novo.

        Args:
            db: Sessão do banco de dados
            break_id: ID do intervalo a atualizar
            data: Dados a atualizar (campos opcionais)
            professional_id: ID do profissional (validação de ownership)

        Returns:
            ProfessionalBreak: Intervalo atualizado

        Raises:
            InvalidOperationException: Se intervalo não existe
            PermissionDeniedException: Se intervalo não pertence ao profissional
            ConflictException: Se houver sobreposição/conflitos após update
        """
        # Buscar intervalo
        break_obj = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.id == break_id
        ).first()

        if not break_obj:
            raise InvalidOperationException("Intervalo não encontrado")

        # Validar ownership
        if break_obj.professional_id != professional_id:
            raise PermissionDeniedException(
                "Intervalo não pertence ao profissional"
            )

        # Se alterar horários, re-validar
        if data.start_time is not None or data.end_time is not None:
            new_start = data.start_time or break_obj.start_time
            new_end = data.end_time or break_obj.end_time

            # Validar sobreposição (excluindo self)
            if break_obj.break_type == BreakType.RECURRING:
                no_overlap, overlapping = ProfessionalBreakService.validate_no_overlap(
                    db, professional_id,
                    new_start, new_end,
                    BreakType.RECURRING,
                    day_of_week=break_obj.day_of_week,
                    exclude_break_id=break_id  # Excluir self
                )
            else:  # PONCTUAL
                no_overlap, overlapping = ProfessionalBreakService.validate_no_overlap(
                    db, professional_id,
                    new_start, new_end,
                    BreakType.PONCTUAL,
                    break_date=break_obj.break_date,
                    exclude_break_id=break_id
                )

            if not no_overlap:
                raise ConflictException(
                    f"Horário conflita com outro intervalo: "
                    f"{overlapping.start_time.strftime('%H:%M')}-"
                    f"{overlapping.end_time.strftime('%H:%M')}"
                )

            # Validar conflitos com agendamentos
            if break_obj.break_type == BreakType.RECURRING:
                affected_dates = ProfessionalBreakService.get_affected_dates_for_recurring(
                    break_obj.day_of_week, weeks_ahead=4
                )
            else:
                affected_dates = [break_obj.break_date]

            no_conflicts, conflicts = ProfessionalBreakService.validate_no_appointment_conflicts(
                db, professional_id,
                new_start, new_end,
                affected_dates
            )

            if not no_conflicts:
                raise ConflictException(
                    f"Horário conflita com {len(conflicts)} agendamento(s)"
                )

        # Atualizar campos
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(break_obj, key, value)

        db.commit()
        db.refresh(break_obj)

        # Invalidar cache de breaks e availability
        cache.delete_by_prefix("professional_breaks:get_active_breaks_for_date")
        cache.delete_by_prefix("availability:get_available_slots")

        return break_obj

    @staticmethod
    def delete_break(
        db: Session,
        break_id: int,
        professional_id: int
    ) -> bool:
        """
        Deleta intervalo (soft delete).

        Não remove do banco, apenas marca como inativo (is_active = False).
        Permite manter histórico e possível reativação futura.

        Args:
            db: Sessão do banco de dados
            break_id: ID do intervalo a deletar
            professional_id: ID do profissional (validação de ownership)

        Returns:
            bool: True se deletado com sucesso, False se não encontrado

        Raises:
            PermissionDeniedException: Se intervalo não pertence ao profissional

        Examples:
            >>> deleted = ProfessionalBreakService.delete_break(
            >>>     db, break_id, prof_id
            >>> )
            >>> if deleted:
            >>>     print("Intervalo removido")
        """
        # Buscar intervalo
        break_obj = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.id == break_id
        ).first()

        if not break_obj:
            return False

        # Validar ownership
        if break_obj.professional_id != professional_id:
            raise PermissionDeniedException(
                "Intervalo não pertence ao profissional"
            )

        # Soft delete
        break_obj.is_active = False
        db.commit()

        # Invalidar cache de breaks e availability
        cache.delete_by_prefix("professional_breaks:get_active_breaks_for_date")
        cache.delete_by_prefix("availability:get_available_slots")

        return True

    # ============================================
    # HELPER para Availability
    # ============================================

    @staticmethod
    @cached(ttl_seconds=300, key_prefix="professional_breaks")
    def get_active_breaks_for_date(
        db: Session,
        professional_id: int,
        target_date: date
    ) -> List[ProfessionalBreak]:
        """
        Busca intervalos ativos para uma data específica.

        Usado pelo AvailabilityService para calcular slots disponíveis.

        Retorna:
        1. Intervalos recorrentes do dia da semana correspondente
        2. Intervalos pontuais da data exata

        Args:
            db: Sessão do banco de dados
            professional_id: ID do profissional
            target_date: Data a verificar

        Returns:
            List[ProfessionalBreak]: Lista de intervalos ativos que se aplicam

        Examples:
            >>> # Buscar intervalos para 15/11/2025 (sexta)
            >>> breaks = ProfessionalBreakService.get_active_breaks_for_date(
            >>>     db, prof_id, date(2025, 11, 15)
            >>> )
            >>> # Retorna: recorrentes de sexta + pontuais de 15/11/2025

        Note:
            Se houver sobreposição entre pontual e recorrente,
            ambos são retornados. O AvailabilityService deve tratar.
        """
        day_of_week = target_date.weekday()

        # Buscar intervalos recorrentes do dia da semana
        recurring = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.professional_id == professional_id,
            ProfessionalBreak.break_type == BreakType.RECURRING,
            ProfessionalBreak.day_of_week == day_of_week,
            ProfessionalBreak.is_active == True
        ).all()

        # Buscar intervalos pontuais da data específica
        ponctual = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.professional_id == professional_id,
            ProfessionalBreak.break_type == BreakType.PONCTUAL,
            ProfessionalBreak.break_date == target_date,
            ProfessionalBreak.is_active == True
        ).all()

        # Combinar e retornar
        # Pontual + Recurring (ordem não importa, ambos são bloqueios)
        return recurring + ponctual
