# app/services/work_schedule_service.py
"""
Service para operações de WorkSchedule.

Contém toda a lógica de negócio relacionada a horários de trabalho.

NOTA: Intervalos (breaks) agora são gerenciados exclusivamente via ProfessionalBreak.
      Este service não lida mais com break_start/break_end.
"""

import logging
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Optional, List, Dict
from datetime import time, datetime, timedelta

from app.models.work_schedule import WorkSchedule
from app.models.professional import Professional
from app.schemas.work_schedule import (
    WorkScheduleCreate,
    WorkScheduleUpdate,
    WorkScheduleBulkCreate
)
from app.core.exceptions import (
    WorkScheduleNotFoundException,
    DuplicateScheduleException,
    InvalidOperationException,
)
from app.core.cache import cache

logger = logging.getLogger(__name__)


class WorkScheduleService:
    """Service para gerenciar horários de trabalho"""

    @staticmethod
    def _invalidate_availability_cache(
        db: Session,
        professional_id: int,
        operation: str
    ) -> None:
        """
        Invalida cache de availability para um profissional.

        Args:
            db: Sessão do banco
            professional_id: ID do profissional
            operation: Nome da operação (para logging)
        """
        # Buscar professional para obter salon_id
        professional = db.query(Professional).filter(
            Professional.id == professional_id
        ).first()

        if not professional:
            logger.warning(
                f"Profissional {professional_id} não encontrado ao invalidar cache",
                extra={"professional_id": professional_id, "operation": operation}
            )
            return

        # Invalidar cache de availability do salão
        cache_prefix = f"availability:{professional.salon_id}"
        cache.delete_by_prefix(cache_prefix)

        logger.info(
            "Cache de availability invalidado após modificação de schedule",
            extra={
                "professional_id": professional_id,
                "salon_id": professional.salon_id,
                "operation": operation
            }
        )

    # Mapeamento de dias da semana
    WEEKDAY_NAMES = {
        0: "Segunda-feira",
        1: "Terça-feira",
        2: "Quarta-feira",
        3: "Quinta-feira",
        4: "Sexta-feira",
        5: "Sábado",
        6: "Domingo"
    }

    WEEKDAY_NAMES_SHORT = {
        0: "Seg",
        1: "Ter",
        2: "Qua",
        3: "Qui",
        4: "Sex",
        5: "Sáb",
        6: "Dom"
    }

    @staticmethod
    def get_weekday_name(day_of_week: int, short: bool = False) -> str:
        """
        Retorna nome amigável do dia da semana.

        Args:
            day_of_week: Número do dia (0-6)
            short: Se True, retorna versão abreviada

        Returns:
            Nome do dia em português

        Example:
            >>> get_weekday_name(0)
            'Segunda-feira'
            >>> get_weekday_name(0, short=True)
            'Seg'
        """
        names = WorkScheduleService.WEEKDAY_NAMES_SHORT if short else WorkScheduleService.WEEKDAY_NAMES
        return names.get(day_of_week, "Dia inválido")

    @staticmethod
    def get_total_work_minutes(schedule: WorkSchedule) -> int:
        """
        Calcula total de minutos de trabalho no dia.

        Args:
            schedule: Horário de trabalho

        Returns:
            Total de minutos trabalhados no dia

        Example:
            >>> get_total_work_minutes(schedule)  # 08:00-18:00
            600  # 10 horas = 600 minutos
        """
        # Calcula total de minutos do expediente
        start_datetime = datetime.combine(datetime.today(), schedule.start_time)
        end_datetime = datetime.combine(datetime.today(), schedule.end_time)
        total_minutes = int((end_datetime - start_datetime).total_seconds() / 60)

        return total_minutes

    @staticmethod
    def format_schedule_summary(schedule: WorkSchedule) -> str:
        """
        Retorna resumo formatado do horário.

        Args:
            schedule: Horário de trabalho

        Returns:
            String formatada com resumo

        Example:
            >>> format_schedule_summary(schedule)
            'Segunda-feira: 08:00 - 18:00'
        """
        day_name = WorkScheduleService.get_weekday_name(schedule.day_of_week)

        if not schedule.is_available:
            return f"{day_name}: Indisponível"

        summary = f"{day_name}: {schedule.start_time.strftime('%H:%M')} - {schedule.end_time.strftime('%H:%M')}"

        return summary

    @staticmethod
    def get_week_summary(schedules: List[WorkSchedule]) -> Dict[int, str]:
        """
        Retorna resumo da semana completa.

        Args:
            schedules: Lista de horários da semana

        Returns:
            Dicionário {dia: resumo}

        Example:
            >>> get_week_summary(schedules)
            {
                0: 'Segunda-feira: 08:00 - 18:00',
                1: 'Terça-feira: 08:00 - 18:00',
                ...
            }
        """
        return {
            schedule.day_of_week: WorkScheduleService.format_schedule_summary(schedule)
            for schedule in schedules
        }

    # ========== CRUD OPERATIONS ==========

    @staticmethod
    def create_schedule(
        db: Session,
        professional_id: int,
        data: WorkScheduleCreate
    ) -> WorkSchedule:
        """
        Cria um novo horário de trabalho.

        Args:
            db: Sessão do banco
            professional_id: ID do profissional
            data: Dados do horário

        Returns:
            Horário criado

        Raises:
            DuplicateScheduleException: Se já existe horário para este dia
        """
        # Verifica se já existe horário para este dia
        existing = db.query(WorkSchedule).filter(
            WorkSchedule.professional_id == professional_id,
            WorkSchedule.day_of_week == data.day_of_week
        ).first()

        if existing:
            day_name = WorkScheduleService.get_weekday_name(data.day_of_week)
            raise DuplicateScheduleException(
                f"Já existe horário cadastrado para {day_name}"
            )

        schedule = WorkSchedule(
            professional_id=professional_id,
            day_of_week=data.day_of_week,
            start_time=data.start_time,
            end_time=data.end_time,
            is_available=data.is_available
        )

        db.add(schedule)
        db.commit()
        db.refresh(schedule)

        # Invalidar cache de availability
        WorkScheduleService._invalidate_availability_cache(
            db, professional_id, "create_schedule"
        )

        return schedule

    @staticmethod
    def create_bulk_schedules(
        db: Session,
        professional_id: int,
        data: WorkScheduleBulkCreate
    ) -> List[WorkSchedule]:
        """
        Cria múltiplos horários de uma vez.

        Args:
            db: Sessão do banco
            professional_id: ID do profissional
            data: Dados com lista de horários

        Returns:
            Lista de horários criados
        """
        schedules = []

        try:
            for schedule_data in data.schedules:
                schedule = WorkSchedule(
                    professional_id=professional_id,
                    day_of_week=schedule_data.day_of_week,
                    start_time=schedule_data.start_time,
                    end_time=schedule_data.end_time,
                    is_available=schedule_data.is_available
                )
                schedules.append(schedule)
                db.add(schedule)

            db.commit()

            for schedule in schedules:
                db.refresh(schedule)

            # Invalidar cache de availability (uma única vez para todos os schedules)
            WorkScheduleService._invalidate_availability_cache(
                db, professional_id, "create_bulk_schedules"
            )

            return schedules

        except IntegrityError:
            db.rollback()
            raise DuplicateScheduleException(
                "Um ou mais horários já existem para os dias especificados"
            )

    @staticmethod
    def get_schedule_by_id(
        db: Session,
        schedule_id: int
    ) -> Optional[WorkSchedule]:
        """Busca horário por ID"""
        return db.query(WorkSchedule).filter(
            WorkSchedule.id == schedule_id
        ).first()

    @staticmethod
    def get_schedule_by_id_or_fail(
        db: Session,
        schedule_id: int
    ) -> WorkSchedule:
        """Busca horário por ID ou lança exceção"""
        schedule = WorkScheduleService.get_schedule_by_id(db, schedule_id)
        if not schedule:
            raise WorkScheduleNotFoundException()
        return schedule

    @staticmethod
    def get_schedules_by_professional(
        db: Session,
        professional_id: int
    ) -> List[WorkSchedule]:
        """
        Lista todos os horários de um profissional.

        Args:
            db: Sessão do banco
            professional_id: ID do profissional

        Returns:
            Lista de horários ordenados por dia da semana
        """
        return db.query(WorkSchedule).filter(
            WorkSchedule.professional_id == professional_id
        ).order_by(WorkSchedule.day_of_week).all()

    @staticmethod
    def get_schedule_by_day(
        db: Session,
        professional_id: int,
        day_of_week: int
    ) -> Optional[WorkSchedule]:
        """
        Busca horário de um dia específico.

        Args:
            db: Sessão do banco
            professional_id: ID do profissional
            day_of_week: Dia da semana (0-6)

        Returns:
            Horário ou None
        """
        return db.query(WorkSchedule).filter(
            WorkSchedule.professional_id == professional_id,
            WorkSchedule.day_of_week == day_of_week
        ).first()

    @staticmethod
    def update_schedule(
        db: Session,
        schedule_id: int,
        data: WorkScheduleUpdate,
        professional_id: int
    ) -> WorkSchedule:
        """
        Atualiza um horário.

        Args:
            db: Sessão do banco
            schedule_id: ID do horário
            data: Dados para atualizar
            professional_id: ID do profissional (validação)

        Returns:
            Horário atualizado
        """
        schedule = WorkScheduleService.get_schedule_by_id_or_fail(db, schedule_id)

        # Validar que o horário pertence ao profissional
        if schedule.professional_id != professional_id:
            raise InvalidOperationException(
                "Este horário não pertence ao profissional especificado"
            )

        # Atualizar campos
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(schedule, key, value)

        db.commit()
        db.refresh(schedule)

        # Invalidar cache de availability
        WorkScheduleService._invalidate_availability_cache(
            db, professional_id, "update_schedule"
        )

        return schedule

    @staticmethod
    def delete_schedule(
        db: Session,
        schedule_id: int,
        professional_id: int
    ) -> bool:
        """
        Deleta um horário.

        Args:
            db: Sessão do banco
            schedule_id: ID do horário
            professional_id: ID do profissional (validação)

        Returns:
            True se deletado
        """
        schedule = WorkScheduleService.get_schedule_by_id_or_fail(db, schedule_id)

        # Validar que o horário pertence ao profissional
        if schedule.professional_id != professional_id:
            raise InvalidOperationException(
                "Este horário não pertence ao profissional especificado"
            )

        # Deletar WorkSchedule
        db.delete(schedule)
        db.commit()

        # Invalidar cache de availability
        WorkScheduleService._invalidate_availability_cache(
            db, professional_id, "delete_schedule"
        )

        return True

    @staticmethod
    def delete_all_schedules(
        db: Session,
        professional_id: int
    ) -> int:
        """
        Deleta todos os horários de um profissional.

        Args:
            db: Sessão do banco
            professional_id: ID do profissional

        Returns:
            Número de horários deletados
        """
        deleted = db.query(WorkSchedule).filter(
            WorkSchedule.professional_id == professional_id
        ).delete()

        db.commit()

        # Invalidar cache de availability
        WorkScheduleService._invalidate_availability_cache(
            db, professional_id, "delete_all_schedules"
        )

        return deleted

    @staticmethod
    def get_available_time_slots(
        schedule: WorkSchedule,
        slot_duration_minutes: int = 30,
        professional_breaks: List = None
    ) -> List[time]:
        """
        Retorna lista de horários disponíveis no dia (slots).

        NOTA: Agora aceita lista de ProfessionalBreaks para calcular disponibilidade.

        Args:
            schedule: Horário de trabalho
            slot_duration_minutes: Duração de cada slot em minutos
            professional_breaks: Lista de ProfessionalBreak para este dia (opcional)

        Returns:
            Lista de horários disponíveis

        Example:
            >>> get_available_time_slots(schedule, 30, breaks)
            [time(8, 0), time(8, 30), time(9, 0), ...]
        """
        if not schedule.is_available:
            return []

        professional_breaks = professional_breaks or []

        slots = []
        current_datetime = datetime.combine(datetime.today(), schedule.start_time)
        end_datetime = datetime.combine(datetime.today(), schedule.end_time)

        while current_datetime < end_datetime:
            current_time = current_datetime.time()

            # Verifica se o slot completo cabe antes do fim do expediente
            slot_end = current_datetime + timedelta(minutes=slot_duration_minutes)
            if slot_end > end_datetime:
                break

            # Verifica se está em um intervalo (ProfessionalBreak)
            is_in_break = False
            for prof_break in professional_breaks:
                if prof_break.start_time <= current_time < prof_break.end_time:
                    is_in_break = True
                    break

            if not is_in_break:
                slots.append(current_time)

            current_datetime += timedelta(minutes=slot_duration_minutes)

        return slots
