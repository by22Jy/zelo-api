"""
Schemas Pydantic para ProfessionalBreak.

Este módulo define os schemas de validação e serialização para intervalos
customizados de profissionais, suportando:
- Intervalos recorrentes (RECURRING): repetem semanalmente
- Intervalos pontuais (PONCTUAL): ocorrem em data específica
"""

from datetime import date, datetime, time
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.professional_break import BreakType


class ProfessionalBreakBase(BaseModel):
    """
    Campos comuns de ProfessionalBreak.

    Attributes:
        start_time: Horário de início do bloqueio
        end_time: Horário de fim do bloqueio
        is_active: Se o bloqueio está ativo (default: True)
        reason: Motivo do bloqueio (opcional)
    """

    start_time: time = Field(..., description="Horário de início do bloqueio")
    end_time: time = Field(..., description="Horário de fim do bloqueio")
    is_active: bool = Field(default=True, description="Se o bloqueio está ativo")
    reason: Optional[str] = Field(
        None, max_length=255, description="Motivo do bloqueio"
    )

    @field_validator("end_time")
    @classmethod
    def validate_end_time(cls, v: time, info) -> time:
        """Valida se horário de fim é depois do início."""
        start_time = info.data.get("start_time")
        if start_time and v <= start_time:
            raise ValueError(
                "Horário de fim deve ser posterior ao horário de início"
            )
        return v


class RecurringBreakCreate(ProfessionalBreakBase):
    """
    Schema para criar intervalo recorrente (semanal).

    Attributes:
        break_type: Tipo fixo RECURRING
        day_of_week: Dia da semana (0=segunda, 1=terça, ..., 6=domingo)

    Examples:
        >>> # Almoço toda segunda-feira 12:00-13:00
        >>> break_data = RecurringBreakCreate(
        ...     day_of_week=0,
        ...     start_time=time(12, 0),
        ...     end_time=time(13, 0),
        ...     reason="Almoço"
        ... )
    """

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "day_of_week": 0,
                    "start_time": "12:00:00",
                    "end_time": "13:00:00",
                    "reason": "Almoço",
                    "is_active": True
                },
                {
                    "day_of_week": 3,
                    "start_time": "14:00:00",
                    "end_time": "15:00:00",
                    "reason": "Intervalo para atendimento externo"
                }
            ]
        }
    )

    break_type: Literal[BreakType.RECURRING] = BreakType.RECURRING
    day_of_week: int = Field(
        ...,
        ge=0,
        le=6,
        description="Dia da semana (0=segunda, 1=terça, ..., 6=domingo)",
    )


class PonctualBreakCreate(ProfessionalBreakBase):
    """
    Schema para criar intervalo pontual (data específica).

    Attributes:
        break_type: Tipo fixo PONCTUAL
        break_date: Data específica do bloqueio

    Examples:
        >>> # Reunião no dia 15/11/2025 das 10:00-12:00
        >>> break_data = PonctualBreakCreate(
        ...     break_date=date(2025, 11, 15),
        ...     start_time=time(10, 0),
        ...     end_time=time(12, 0),
        ...     reason="Reunião externa"
        ... )
    """

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "break_date": "2025-11-25",
                    "start_time": "10:00:00",
                    "end_time": "12:00:00",
                    "reason": "Reunião externa",
                    "is_active": True
                },
                {
                    "break_date": "2025-12-24",
                    "start_time": "08:00:00",
                    "end_time": "18:00:00",
                    "reason": "Véspera de Natal - Salão fechado"
                }
            ]
        }
    )

    break_type: Literal[BreakType.PONCTUAL] = BreakType.PONCTUAL
    break_date: date = Field(..., description="Data específica do bloqueio")

    @field_validator("break_date")
    @classmethod
    def validate_future_date(cls, v: date) -> date:
        """Valida que data é presente ou futuro."""
        from datetime import date as date_class

        if v < date_class.today():
            raise ValueError("Data do bloqueio não pode ser no passado")
        return v


# Union type para criação (aceita qualquer um dos dois)
ProfessionalBreakCreate = RecurringBreakCreate | PonctualBreakCreate


class ProfessionalBreakUpdate(BaseModel):
    """
    Schema para atualizar intervalo (campos opcionais).

    IMPORTANTE: Não permite alterar tipo (break_type), dia da semana (day_of_week)
    ou data (break_date). Para mudar essas características, delete e crie novo.

    Attributes:
        start_time: Novo horário de início (opcional)
        end_time: Novo horário de fim (opcional)
        is_active: Ativar/desativar intervalo (opcional)
        reason: Atualizar motivo (opcional)
    """

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "start_time": "11:30:00",
                    "end_time": "12:30:00",
                    "reason": "Horário de almoço ajustado"
                },
                {
                    "is_active": False,
                    "reason": "Cancelado temporariamente"
                },
                {
                    "start_time": "15:00:00",
                    "end_time": "16:00:00"
                }
            ]
        }
    )

    start_time: Optional[time] = None
    end_time: Optional[time] = None
    is_active: Optional[bool] = None
    reason: Optional[str] = Field(None, max_length=255)

    @field_validator("end_time")
    @classmethod
    def validate_end_time(cls, v: Optional[time], info) -> Optional[time]:
        """Valida se horário de fim é depois do início (se ambos fornecidos)."""
        if v is None:
            return v
        start_time = info.data.get("start_time")
        if start_time and v <= start_time:
            raise ValueError(
                "Horário de fim deve ser posterior ao horário de início"
            )
        return v


class ProfessionalBreakResponse(ProfessionalBreakBase):
    """
    Schema para retornar intervalo (saída da API).

    Attributes:
        id: Identificador único do intervalo
        professional_id: ID do profissional dono do intervalo
        break_type: Tipo do intervalo (RECURRING ou PONCTUAL)
        day_of_week: Dia da semana para RECURRING (0-6)
        break_date: Data específica para PONCTUAL
        created_at: Data/hora de criação
        updated_at: Data/hora da última atualização
    """

    id: int
    professional_id: int
    break_type: BreakType
    day_of_week: Optional[int] = None
    break_date: Optional[date] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": 1,
                    "professional_id": 1,
                    "break_type": "RECURRING",
                    "day_of_week": 0,
                    "break_date": None,
                    "start_time": "12:00:00",
                    "end_time": "13:00:00",
                    "is_active": True,
                    "reason": "Almoço",
                    "created_at": "2025-11-01T10:00:00Z",
                    "updated_at": "2025-11-01T10:00:00Z",
                },
                {
                    "id": 2,
                    "professional_id": 1,
                    "break_type": "PONCTUAL",
                    "day_of_week": None,
                    "break_date": "2025-11-15",
                    "start_time": "10:00:00",
                    "end_time": "12:00:00",
                    "is_active": True,
                    "reason": "Reunião externa",
                    "created_at": "2025-11-01T10:00:00Z",
                    "updated_at": "2025-11-01T10:00:00Z",
                },
            ]
        },
    )


class ProfessionalBreakListResponse(BaseModel):
    """
    Schema para listar intervalos de um profissional.

    Attributes:
        professional_id: ID do profissional
        breaks: Lista de intervalos
        total: Número total de intervalos
    """

    professional_id: int
    breaks: list[ProfessionalBreakResponse]
    total: int

    model_config = ConfigDict(from_attributes=True)
