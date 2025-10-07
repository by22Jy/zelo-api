# app/services/work_schedule_service.py
"""
Service para operações de WorkSchedule.

Contém toda a lógica de negócio relacionada a horários de trabalho.
"""

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Optional, List, Dict
from datetime import time, datetime, timedelta

from app.models.work_schedule import WorkSchedule
from app.schemas.work_schedule import (
    WorkScheduleCreate, 
    WorkScheduleUpdate,
    WorkScheduleBulkCreate
)
from app.core.exceptions import (
    WorkScheduleNotFoundException,
    DuplicateScheduleException,
    InvalidOperationException
)


class WorkScheduleService:
    """Service para gerenciar horários de trabalho"""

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
    def has_break(schedule: WorkSchedule) -> bool:
        """
        Verifica se o horário tem intervalo configurado.
        
        Args:
            schedule: Horário de trabalho
            
        Returns:
            True se tem intervalo configurado
            
        Example:
            >>> has_break(schedule)
            True
        """
        return schedule.break_start is not None and schedule.break_end is not None

    @staticmethod
    def is_time_available(
        schedule: WorkSchedule, 
        check_time: time
    ) -> bool:
        """
        Verifica se um horário específico está disponível (fora do break).
        
        Args:
            schedule: Horário de trabalho
            check_time: Horário a verificar
            
        Returns:
            True se está disponível (dentro do expediente e fora do break)
            
        Example:
            >>> is_time_available(schedule, time(10, 0))
            True
            >>> is_time_available(schedule, time(12, 30))  # durante break
            False
        """
        # Verifica se está fora do expediente
        if check_time < schedule.start_time or check_time >= schedule.end_time:
            return False
        
        # Se não tem break, está disponível
        if not WorkScheduleService.has_break(schedule):
            return True
        
        # Verifica se está durante o break
        if schedule.break_start <= check_time < schedule.break_end:
            return False
        
        return True

    @staticmethod
    def get_total_work_minutes(schedule: WorkSchedule) -> int:
        """
        Calcula total de minutos de trabalho (descontando break).
        
        Args:
            schedule: Horário de trabalho
            
        Returns:
            Total de minutos trabalhados no dia
            
        Example:
            >>> get_total_work_minutes(schedule)  # 08:00-18:00, break 12:00-13:00
            540  # 9 horas = 540 minutos
        """
        # Calcula total de minutos do expediente
        start_datetime = datetime.combine(datetime.today(), schedule.start_time)
        end_datetime = datetime.combine(datetime.today(), schedule.end_time)
        total_minutes = int((end_datetime - start_datetime).total_seconds() / 60)
        
        # Desconta break se existir
        if WorkScheduleService.has_break(schedule):
            break_start_datetime = datetime.combine(datetime.today(), schedule.break_start)
            break_end_datetime = datetime.combine(datetime.today(), schedule.break_end)
            break_minutes = int((break_end_datetime - break_start_datetime).total_seconds() / 60)
            total_minutes -= break_minutes
        
        return total_minutes

    @staticmethod
    def get_available_time_slots(
        schedule: WorkSchedule,
        slot_duration_minutes: int = 30
    ) -> List[time]:
        """
        Retorna lista de horários disponíveis no dia (slots).
        
        Args:
            schedule: Horário de trabalho
            slot_duration_minutes: Duração de cada slot em minutos
            
        Returns:
            Lista de horários disponíveis
            
        Example:
            >>> get_available_time_slots(schedule, 30)
            [time(8, 0), time(8, 30), time(9, 0), ...]
        """
        if not schedule.is_available:
            return []
        
        slots = []
        current_datetime = datetime.combine(datetime.today(), schedule.start_time)
        end_datetime = datetime.combine(datetime.today(), schedule.end_time)
        
        while current_datetime < end_datetime:
            current_time = current_datetime.time()
            
            # Verifica se o slot completo cabe antes do fim do expediente
            slot_end = current_datetime + timedelta(minutes=slot_duration_minutes)
            if slot_end > end_datetime:
                break
            
            # Verifica se está disponível (fora do break)
            if WorkScheduleService.is_time_available(schedule, current_time):
                # Verifica se o slot inteiro não está no break
                if not WorkScheduleService.has_break(schedule) or \
                   not (schedule.break_start <= current_time < schedule.break_end):
                    slots.append(current_time)
            
            current_datetime += timedelta(minutes=slot_duration_minutes)
        
        return slots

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
            'Segunda-feira: 08:00 - 18:00 (Intervalo: 12:00 - 13:00)'
        """
        day_name = WorkScheduleService.get_weekday_name(schedule.day_of_week)
        
        if not schedule.is_available:
            return f"{day_name}: Indisponível"
        
        summary = f"{day_name}: {schedule.start_time.strftime('%H:%M')} - {schedule.end_time.strftime('%H:%M')}"
        
        if WorkScheduleService.has_break(schedule):
            summary += f" (Intervalo: {schedule.break_start.strftime('%H:%M')} - {schedule.break_end.strftime('%H:%M')})"
        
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
            break_start=data.break_start,
            break_end=data.break_end,
            is_available=data.is_available
        )
        
        db.add(schedule)
        db.commit()
        db.refresh(schedule)
        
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
                    break_start=schedule_data.break_start,
                    break_end=schedule_data.break_end,
                    is_available=schedule_data.is_available
                )
                schedules.append(schedule)
                db.add(schedule)
            
            db.commit()
            
            for schedule in schedules:
                db.refresh(schedule)
            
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
        
        db.delete(schedule)
        db.commit()
        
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
        
        return deleted