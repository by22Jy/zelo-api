# ============================================
# app/models/service.py
# ============================================  
"""
Schemas Pydantic para Serviços.

Schemas de validação para entrada e saída de dados relacionados a serviços.
"""
from pydantic import BaseModel, Field, field_validator, ConfigDict
from decimal import Decimal
from datetime import datetime
from typing import Optional

class ServiceBase(BaseModel):
    """Campos comuns de Serviço"""
    name: str = Field(..., min_length=2, max_length=100, description="Nome do serviço")
    description: Optional[str] = Field(None, max_length=500, description="Descrição do serviço")
    price: Decimal = Field(..., gt=0, description="Preço do serviço (deve ser positivo)")
    duration_minutes: int = Field(30, gt=0, description="Duração do serviço em minutos (padrão 30)")

    @field_validator('price')
    def validate_price(cls, v: Decimal) -> Decimal:
        """Valida se o preço tem no máximo 2 casas decimais"""
        if v.as_tuple().exponent < -2:
            raise ValueError("O preço deve ter no máximo 2 casas decimais")
        return v


class ServiceCreate(ServiceBase):
    """Schema para criar Serviço (entrada da API)"""
    pass


class ServiceUpdate(BaseModel):
    """Schema para atualizar Serviço (entrada da API)"""
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    price: Optional[Decimal] = Field(None, gt=0)
    duration_minutes: Optional[int] = Field(None, gt=0)
    is_active: Optional[bool] = None

    @field_validator('price')
    def validate_price(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        """Valida se o preço tem no máximo 2 casas decimais"""
        if v is not None and v.as_tuple().exponent < -2:
            raise ValueError("O preço deve ter no máximo 2 casas decimais")
        return v


class ServiceResponse(ServiceBase):
    """Schema para retornar Serviço (saída da API)"""
    id: int
    salon_id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime    

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "Corte Masculino",
                "description": "Corte tradicional com máquina e tesoura",
                "price": "30.00",
                "duration_minutes": 30,
                "is_active": True,
                "salon_id": 1,
                "created_at": "2024-01-15T10:30:00",
                "updated_at": "2024-01-15T10:30:00"
            }
        }
    )    

class ServiceSimple(BaseModel):
    """
    Schema simplificado de Serviço.
    
    Usado quando se quer incluir serviço em outro schema
    sem todos os detalhes (ex: lista de serviços em Professional).
    """
    id: int
    name: str
    price: Decimal
    duration_minutes: int
    is_active: bool
    
    model_config = ConfigDict(from_attributes=True)


# Resolver forward reference (importar no final)
ServiceSimple.model_rebuild()