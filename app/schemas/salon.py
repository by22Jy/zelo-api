# app/schemas/salon.py
from pydantic import BaseModel, Field,ConfigDict
from typing import Optional
from datetime import datetime
from app.schemas.professional import ProfessionalSimple

class SalonBase(BaseModel):
    """Campos comuns de Salão"""
    name: str = Field(..., min_length=2, max_length=100)
    address: Optional[str] = Field(None, max_length=255)
    phone: str = Field(..., pattern=r'^\(\d{2}\) \d{4,5}-\d{4}$')


class SalonCreate(SalonBase):
    """Schema para criar Salão (entrada da API)"""
    pass


class SalonUpdate(BaseModel):
    """Schema para atualizar Salão (entrada da API)"""
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    address: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, pattern=r'^\(\d{2}\) \d{4,5}-\d{4}$')
    is_active: Optional[bool] = None


class SalonResponse(SalonBase):
    """Schema para retornar Salão (saída da API)"""
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "Salão Beleza Total",
                "address": "Rua das Flores, 123",
                "phone": "(41) 99999-9999",
                "is_active": True,
                "created_at": "2024-01-15T10:30:00",
                "updated_at": "2024-01-15T10:30:00"
            }
        }
    )


# Schema simplificado para usar em relacionamentos
class SalonSimple(BaseModel):
    """
    Versão simplificada de Salão.
    
    Usado quando queremos incluir dados do salão em outros schemas
    sem carregar informações completas (created_at, updated_at, etc).
    
    Exemplo: ProfessionalWithSalon mostra o salão onde o profissional trabalha.
    """
    id: int
    name: str
    address: Optional[str]
    phone: str
    is_active: bool
    
    model_config = ConfigDict(from_attributes=True)


# Schema de Salão com lista de profissionais
class SalonWithProfessionals(SalonResponse):
    """
    Schema de Salão com lista de profissionais.
    
    Usado quando queremos ver todos os profissionais de um salão.
    Usa ProfessionalSimple para evitar carregar dados demais.
    """
    professionals: list["ProfessionalSimple"] = []  # Forward reference
    
    model_config = ConfigDict(from_attributes=True)


# Resolver forward reference (importar no final)
SalonWithProfessionals.model_rebuild()