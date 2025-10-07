# app/models/work_schedule.py

from __future__ import annotations
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, CheckConstraint, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime, time, timezone

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.professional import Professional


class WorkSchedule(Base):
    """
    Horário de trabalho do profissional.
    
    Define quando o profissional está disponível para atendimento.
    Um profissional tem um horário por dia da semana (0=segunda, 6=domingo).
    
    Attributes:
        id: Identificador único
        professional_id: ID do profissional
        day_of_week: Dia da semana (0=segunda, 6=domingo)
        start_time: Horário de início do expediente
        end_time: Horário de fim do expediente
        break_start: Horário de início do intervalo (opcional)
        break_end: Horário de fim do intervalo (opcional)
        is_available: Se o profissional trabalha neste dia
        created_at: Data de criação
        updated_at: Data da última atualização
        professional: Relacionamento com Professional
    """
    __tablename__ = 'work_schedules'
    
    # Colunas
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    professional_id: Mapped[int] = mapped_column(
        ForeignKey('professionals.id', ondelete='CASCADE'),
        nullable=False
    )
    day_of_week: Mapped[int] = mapped_column(nullable=False)  # 0,..., 6
    start_time: Mapped[time] = mapped_column(nullable=False)
    end_time: Mapped[time] = mapped_column(nullable=False)
    break_start: Mapped[time | None] = mapped_column(nullable=True)
    break_end: Mapped[time | None] = mapped_column(nullable=True)
    is_available: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Relacionamentos
    professional: Mapped[Professional] = relationship(
        "Professional", 
        back_populates="work_schedules"
    )
    
    # Constraints
    __table_args__ = (
        # Um profissional só pode ter um horário por dia da semana
        UniqueConstraint(
            'professional_id', 
            'day_of_week', 
            name='unique_schedule_per_day'
        ),
        # Dia da semana válido (0-6)
        CheckConstraint(
            'day_of_week >= 0 AND day_of_week <= 6',
            name='valid_day_of_week'
        ),
        # Horário de fim após início
        CheckConstraint(
            'end_time > start_time',
            name='valid_work_hours'
        ),
        # Se tem break, deve ser válido
        CheckConstraint(
            '(break_start IS NULL AND break_end IS NULL) OR '
            '(break_start IS NOT NULL AND break_end IS NOT NULL AND break_end > break_start)',
            name='valid_break_hours'
        ),
    )
    
    def __repr__(self):
        return (
            f"<WorkSchedule(id={self.id}, professional_id={self.professional_id}, "
            f"day={self.day_of_week}, {self.start_time}-{self.end_time})>"
        )