# app/schemas/work_schedule.py
"""
Schemas Pydantic para WorkSchedule.

Schemas de validação para entrada e saída de dados relacionados a horários de trabalho.
"""

from pydantic import BaseModel, ConfigDict, Field, field_validator
from datetime import datetime, time
from typing import Optional


class WorkScheduleBase(BaseModel):
    """Campos comuns de WorkSchedule"""
    day_of_week: int = Field(
        ..., 
        ge=0, 
        le=6, 
        description="Dia da semana (0=segunda, 1=terça, ..., 6=domingo)"
    )
    start_time: time = Field(..., description="Horário de início do expediente")
    end_time: time = Field(..., description="Horário de fim do expediente")
    break_start: Optional[time] = Field(None, description="Horário de início do intervalo")
    break_end: Optional[time] = Field(None, description="Horário de fim do intervalo")
    is_available: bool = Field(default=True, description="Se o profissional trabalha neste dia")

    @field_validator('end_time')
    @classmethod
    def validate_end_time(cls, v: time, info) -> time:
        """Valida se horário de fim é depois do início"""
        start_time = info.data.get('start_time')
        if start_time and v <= start_time:
            raise ValueError('Horário de fim deve ser posterior ao horário de início')
        return v

    @field_validator('break_end')
    @classmethod
    def validate_break_times(cls, v: Optional[time], info) -> Optional[time]:
        """Valida se os horários de intervalo são consistentes"""
        break_start = info.data.get('break_start')
        start_time = info.data.get('start_time')
        end_time = info.data.get('end_time')
        
        # Se um dos breaks existe, o outro também deve existir
        if (break_start is None) != (v is None):
            raise ValueError('Intervalo deve ter início e fim definidos, ou nenhum dos dois')
        
        # Se ambos existem, validar
        if break_start and v:
            if v <= break_start:
                raise ValueError('Horário de fim do intervalo deve ser posterior ao início')
            
            # Intervalo deve estar dentro do expediente
            if start_time and end_time:
                if break_start < start_time or break_start > end_time:
                    raise ValueError('Intervalo deve estar dentro do horário de expediente')
                if v < start_time or v > end_time:
                    raise ValueError('Intervalo deve estar dentro do horário de expediente')
        
        return v


class WorkScheduleCreate(WorkScheduleBase):
    """
    Schema para criar WorkSchedule (entrada da API).
    
    Usado quando um profissional ou admin define os horários de trabalho.
    Não inclui professional_id pois é inferido do token JWT ou da rota.
    """
    pass


class WorkScheduleUpdate(BaseModel):
    """
    Schema para atualizar WorkSchedule (entrada da API).
    
    Todos os campos são opcionais.
    """
    day_of_week: Optional[int] = Field(None, ge=0, le=6)
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    break_start: Optional[time] = None
    break_end: Optional[time] = None
    is_available: Optional[bool] = None

    @field_validator('end_time')
    @classmethod
    def validate_end_time(cls, v: Optional[time], info) -> Optional[time]:
        """Valida se horário de fim é depois do início"""
        if v is None:
            return v
        start_time = info.data.get('start_time')
        if start_time and v <= start_time:
            raise ValueError('Horário de fim deve ser posterior ao horário de início')
        return v


class WorkScheduleResponse(WorkScheduleBase):
    """
    Schema para retornar WorkSchedule (saída da API).
    
    Usado na maioria dos endpoints que retornam dados de horário.
    """
    id: int
    professional_id: int
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "professional_id": 1,
                "day_of_week": 0,
                "start_time": "08:00:00",
                "end_time": "18:00:00",
                "break_start": "12:00:00",
                "break_end": "13:00:00",
                "is_available": True,
                "created_at": "2024-01-15T10:30:00",
                "updated_at": "2024-01-15T10:30:00"
            }
        }
    )


class WorkScheduleSimple(BaseModel):
    """
    Schema simplificado de WorkSchedule.
    
    Usado quando se quer incluir horário em outro schema
    sem todos os detalhes (ex: lista de horários do profissional).
    """
    id: int
    day_of_week: int
    start_time: time
    end_time: time
    break_start: Optional[time]
    break_end: Optional[time]
    is_available: bool
    
    model_config = ConfigDict(from_attributes=True)


class WorkScheduleBulkCreate(BaseModel):
    """
    Schema para criar múltiplos horários de uma vez.
    
    Útil para definir a semana completa de trabalho em uma única requisição.
    """
    schedules: list[WorkScheduleCreate] = Field(
        ..., 
        min_length=1, 
        max_length=7,
        description="Lista de horários (máximo 7 dias da semana)"
    )
    
    @field_validator('schedules')
    @classmethod
    def validate_unique_days(cls, v: list[WorkScheduleCreate]) -> list[WorkScheduleCreate]:
        """Valida se não há dias duplicados"""
        days = [schedule.day_of_week for schedule in v]
        if len(days) != len(set(days)):
            raise ValueError('Não pode haver dias da semana duplicados')
        return v


class WorkScheduleWeekResponse(BaseModel):
    """
    Schema para retornar a semana completa de horários.
    
    Agrupa todos os horários do profissional organizados por dia.
    """
    professional_id: int
    schedules: list[WorkScheduleResponse]
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "professional_id": 1,
                "schedules": [
                    {
                        "id": 1,
                        "professional_id": 1,
                        "day_of_week": 0,
                        "start_time": "08:00:00",
                        "end_time": "18:00:00",
                        "break_start": "12:00:00",
                        "break_end": "13:00:00",
                        "is_available": True,
                        "created_at": "2024-01-15T10:30:00",
                        "updated_at": "2024-01-15T10:30:00"
                    },
                    {
                        "id": 2,
                        "professional_id": 1,
                        "day_of_week": 6,
                        "start_time": "08:00:00",
                        "end_time": "12:00:00",
                        "break_start": None,
                        "break_end": None,
                        "is_available": False,
                        "created_at": "2024-01-15T10:30:00",
                        "updated_at": "2024-01-15T10:30:00"
                    }
                ]
            }
        }
    )