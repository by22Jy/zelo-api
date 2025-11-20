"""
Modelo de Intervalo/Bloqueio Customizado do Profissional.

Este módulo implementa a funcionalidade de intervalos customizados para profissionais,
permitindo que eles definam bloqueios de horário que podem ser:
- RECURRING: Intervalos recorrentes (se repetem semanalmente no mesmo dia)
- PONCTUAL: Intervalos pontuais (ocorrem em uma data específica)

Exemplos de uso:
    - Almoço toda segunda-feira 12:00-13:00 (RECURRING)
    - Reunião no dia 15/11/2025 das 10:00-12:00 (PONCTUAL)
    - Consulta médica no dia 20/12/2025 das 14:00-16:00 (PONCTUAL)
"""

from __future__ import annotations

import enum
from datetime import date, datetime, time, timezone
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Time,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.professional import Professional


class BreakType(str, enum.Enum):
    """
    Tipo de intervalo/bloqueio.

    Attributes:
        RECURRING: Intervalo recorrente que se repete semanalmente no mesmo dia
                   (ex: almoço toda segunda-feira 12:00-13:00)
        PONCTUAL: Intervalo pontual que ocorre em uma data específica
                  (ex: reunião externa no dia 15/11/2025 10:00-12:00)
    """

    RECURRING = "RECURRING"
    PONCTUAL = "PONCTUAL"


class ProfessionalBreak(Base):
    """
    Modelo de Intervalo/Bloqueio Customizado do Profissional.

    Representa períodos de tempo em que o profissional não está disponível para
    agendamentos. Pode ser um intervalo recorrente (se repete semanalmente) ou
    pontual (ocorre em uma data específica).

    Attributes:
        id: Identificador único do intervalo
        professional_id: ID do profissional dono do intervalo
        break_type: Tipo do intervalo (RECURRING ou PONCTUAL)
        start_time: Horário de início do bloqueio
        end_time: Horário de fim do bloqueio
        day_of_week: Dia da semana (0-6) para intervalos RECURRING
        break_date: Data específica para intervalos PONCTUAL
        is_active: Se o intervalo está ativo
        reason: Motivo do bloqueio (opcional)
        created_at: Data/hora de criação
        updated_at: Data/hora da última atualização
        professional: Relacionamento com Professional

    Examples:
        >>> # Intervalo recorrente (almoço toda segunda)
        >>> break1 = ProfessionalBreak(
        ...     professional_id=1,
        ...     break_type=BreakType.RECURRING,
        ...     day_of_week=0,
        ...     start_time=time(12, 0),
        ...     end_time=time(13, 0),
        ...     reason="Almoço"
        ... )
        >>>
        >>> # Intervalo pontual (reunião em data específica)
        >>> break2 = ProfessionalBreak(
        ...     professional_id=1,
        ...     break_type=BreakType.PONCTUAL,
        ...     break_date=date(2025, 11, 15),
        ...     start_time=time(10, 0),
        ...     end_time=time(12, 0),
        ...     reason="Reunião externa"
        ... )
    """

    __tablename__ = "professional_breaks"

    # ==================== PRIMARY KEY ====================
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True, autoincrement=True
    )

    # ==================== FOREIGN KEYS ====================
    professional_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("professionals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # ==================== TYPE AND SCHEDULE FIELDS ====================
    break_type: Mapped[BreakType] = mapped_column(
        SQLEnum(BreakType),
        nullable=False,
        index=True,
        comment="Tipo de intervalo: RECURRING (semanal) ou PONCTUAL (data específica)",
    )

    start_time: Mapped[time] = mapped_column(
        Time, nullable=False, comment="Horário de início do bloqueio"
    )

    end_time: Mapped[time] = mapped_column(
        Time, nullable=False, comment="Horário de fim do bloqueio"
    )

    # ==================== RECURRENCE FIELDS ====================
    day_of_week: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Dia da semana (0=segunda, 6=domingo) - apenas para RECURRING",
    )

    break_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        index=True,
        comment="Data específica do bloqueio - apenas para PONCTUAL",
    )

    # ==================== BASIC FIELDS ====================
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, index=True
    )

    reason: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="Motivo do bloqueio (opcional)"
    )

    # ==================== TIMESTAMPS ====================
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # ==================== RELATIONSHIPS ====================
    professional: Mapped["Professional"] = relationship(
        "Professional", back_populates="custom_breaks"
    )

    # ==================== CONSTRAINTS AND INDEXES ====================
    __table_args__ = (
        # Constraint 1: Horário de fim deve ser após início
        CheckConstraint(
            "end_time > start_time",
            name="ck_professional_breaks_valid_hours"
        ),
        # Constraint 2: RECURRING precisa de day_of_week válido (0-6)
        CheckConstraint(
            "(break_type != 'RECURRING') OR "
            "(day_of_week IS NOT NULL AND day_of_week >= 0 AND day_of_week <= 6)",
            name="ck_professional_breaks_recurring_day_required"
        ),
        # Constraint 3: PONCTUAL precisa de break_date
        CheckConstraint(
            "(break_type != 'PONCTUAL') OR (break_date IS NOT NULL)",
            name="ck_professional_breaks_ponctual_date_required"
        ),
        # Constraint 4: RECURRING não pode ter break_date
        CheckConstraint(
            "(break_type != 'RECURRING') OR (break_date IS NULL)",
            name="ck_professional_breaks_recurring_no_date"
        ),
        # Constraint 5: PONCTUAL não pode ter day_of_week
        CheckConstraint(
            "(break_type != 'PONCTUAL') OR (day_of_week IS NULL)",
            name="ck_professional_breaks_ponctual_no_day"
        ),
        # Índice composto: busca rápida por profissional + tipo + ativo
        Index(
            "ix_professional_breaks_lookup",
            "professional_id",
            "break_type",
            "is_active"
        ),
        # Índice parcial: intervalos recorrentes por dia (apenas ativos)
        Index(
            "ix_professional_breaks_recurring_day",
            "professional_id",
            "day_of_week",
            postgresql_where=text("break_type = 'RECURRING' AND is_active = true")
        ),
        # Índice parcial: intervalos pontuais por data (apenas ativos)
        Index(
            "ix_professional_breaks_ponctual_date",
            "professional_id",
            "break_date",
            postgresql_where=text("break_type = 'PONCTUAL' AND is_active = true")
        ),
    )

    # ==================== METHODS ====================
    def is_recurring(self) -> bool:
        """
        Verifica se este intervalo é recorrente (semanal).

        Returns:
            bool: True se o intervalo se repete semanalmente
        """
        return self.break_type == BreakType.RECURRING

    def is_ponctual(self) -> bool:
        """
        Verifica se este intervalo é pontual (data específica).

        Returns:
            bool: True se o intervalo ocorre em uma data específica
        """
        return self.break_type == BreakType.PONCTUAL

    def applies_to_date(self, target_date: date) -> bool:
        """
        Verifica se este intervalo se aplica a uma data específica.

        Args:
            target_date: Data a ser verificada

        Returns:
            bool: True se o intervalo se aplica à data fornecida

        Examples:
            >>> # Intervalo recorrente (todas as segundas)
            >>> break_recurring = ProfessionalBreak(
            ...     break_type=BreakType.RECURRING,
            ...     day_of_week=0,
            ...     is_active=True
            ... )
            >>> break_recurring.applies_to_date(date(2025, 11, 3))  # Segunda
            True
            >>> break_recurring.applies_to_date(date(2025, 11, 4))  # Terça
            False
            >>>
            >>> # Intervalo pontual (15/11/2025)
            >>> break_ponctual = ProfessionalBreak(
            ...     break_type=BreakType.PONCTUAL,
            ...     break_date=date(2025, 11, 15),
            ...     is_active=True
            ... )
            >>> break_ponctual.applies_to_date(date(2025, 11, 15))
            True
            >>> break_ponctual.applies_to_date(date(2025, 11, 16))
            False
        """
        # Intervalos inativos não se aplicam a nenhuma data
        if not self.is_active:
            return False

        if self.is_recurring():
            # Para intervalos recorrentes, verifica o dia da semana
            return target_date.weekday() == self.day_of_week
        else:
            # Para intervalos pontuais, verifica a data exata
            return self.break_date == target_date

    def __repr__(self) -> str:
        """Representação em string do intervalo."""
        if self.is_recurring():
            days = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sab", "Dom"]
            day_name = days[self.day_of_week] if self.day_of_week is not None else "?"
            return (
                f"<ProfessionalBreak(id={self.id}, RECURRING, "
                f"{day_name}, {self.start_time}-{self.end_time})>"
            )
        else:
            return (
                f"<ProfessionalBreak(id={self.id}, PONCTUAL, "
                f"{self.break_date}, {self.start_time}-{self.end_time})>"
            )
