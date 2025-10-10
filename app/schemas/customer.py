# app/schemas/customer.py

import re
from datetime import date, datetime
from typing import Optional, TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field, EmailStr, field_validator

# Importações condicionais: apenas para type checking, não em runtime
if TYPE_CHECKING:
    from app.schemas.salon import SalonSimple
    from app.schemas.professional import ProfessionalSimple


def normalize_phone_format(phone: str) -> str:
    """
    Remove formatação do telefone e valida formato brasileiro.
    
    Args:
        phone: Telefone com ou sem formatação
        
    Returns:
        Telefone formatado: (XX) XXXXX-XXXX ou (XX) XXXX-XXXX
        
    Raises:
        ValueError: Se o telefone não for válido
    """
    clean = re.sub(r'\D', '', phone)
    
    if len(clean) not in [10, 11]:
        raise ValueError("Telefone deve ter DDD + 8 ou 9 dígitos")
    
    ddd = int(clean[:2])
    if ddd < 11 or ddd > 99:
        raise ValueError("DDD inválido")
    
    if len(clean) == 11:
        return f"({clean[:2]}) {clean[2:7]}-{clean[7:]}"
    else:
        return f"({clean[:2]}) {clean[2:6]}-{clean[6:]}"


class CustomerBase(BaseModel):
    """Campos comuns de Customer"""
    name: str = Field(..., min_length=2, max_length=100, description="Nome completo")
    phone: str = Field(..., description="Telefone/WhatsApp do cliente")
    email: Optional[EmailStr] = Field(None, description="Email do cliente")
    birth_date: Optional[date] = Field(None, description="Data de nascimento")

    @field_validator('phone')
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return normalize_phone_format(v)


class CustomerCreate(CustomerBase):
    """Schema para criar Customer (entrada da API)"""
    pass


class CustomerUpdate(BaseModel):
    """
    Schema para atualizar Customer (entrada da API).
    Todos os campos são opcionais.
    """
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    birth_date: Optional[date] = None
    is_active: Optional[bool] = None
    
    @field_validator('phone')
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return normalize_phone_format(v)


class CustomerResponse(CustomerBase):
    """Schema para resposta com dados do Customer (saída da API)"""
    id: int
    is_active: bool
    salon_id: int
    created_by_professional_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "João Silva",
                "phone": "(41) 99999-8888",
                "email": "joao.silva@example.com",
                "birth_date": "1990-05-15",
                "is_active": True,
                "salon_id": 1,
                "created_by_professional_id": 2,
                "created_at": "2024-01-15T10:30:00",
                "updated_at": "2024-01-15T10:30:00"
            }
        }
    )


class CustomerSimple(BaseModel):
    """Schema simplificado para uso em listas e relacionamentos"""
    id: int
    name: str
    phone: str
    email: Optional[EmailStr] = None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class CustomerWithRelationships(CustomerResponse):
    """Schema de Customer com dados do Salão e Profissional incluídos"""
    salon: "SalonSimple"  # Forward reference como string
    created_by_professional: Optional["ProfessionalSimple"] = None

    model_config = ConfigDict(from_attributes=True)