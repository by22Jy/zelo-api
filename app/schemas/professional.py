# app/schemas/professional.py
"""
Schemas Pydantic para Professional.

Schemas de validação para entrada e saída de dados relacionados a profissionais.
"""

from pydantic import BaseModel, ConfigDict, Field, EmailStr
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from app.models.professional import ProfessionalRole

# Importações condicionais: apenas para type checking, não em runtime
if TYPE_CHECKING:
    from app.schemas.salon import SalonSimple

class ProfessionalBase(BaseModel):
    """Campos comuns de Profissional"""
    email: EmailStr = Field(..., description="Email do profissional")
    name: str = Field(..., min_length=2, max_length=100, description="Nome completo")


class ProfessionalCreate(ProfessionalBase):
    """
    Schema para criar Profissional (entrada da API).
    
    Usado quando um OWNER/ADMIN adiciona um novo profissional ao salão.
    Não inclui salon_id pois é inferido do token JWT.
    """
    password: str = Field(
        ..., 
        min_length=8, 
        max_length=100,
        description="Senha do profissional (será hasheada)"
    )
    role: ProfessionalRole = Field(
        default=ProfessionalRole.PROFESSIONAL,
        description="Papel do profissional no salão"
    )


class ProfessionalUpdate(BaseModel):
    """
    Schema para atualizar Profissional (entrada da API).
    
    Todos os campos são opcionais.
    """
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    email: Optional[EmailStr] = None
    role: Optional[ProfessionalRole] = None
    is_active: Optional[bool] = None
    
    # Nota: password não está aqui - use endpoint separado para trocar senha


class ProfessionalChangePassword(BaseModel):
    """Schema para trocar senha"""
    current_password: str = Field(..., description="Senha atual")
    new_password: str = Field(
        ..., 
        min_length=8, 
        max_length=100,
        description="Nova senha"
    )


# ====== SCHEMAS DE SAÍDA (COM from_attributes) ======

class ProfessionalResponse(ProfessionalBase):
    """
    Schema para retornar Profissional (saída da API).
    
    Usado na maioria dos endpoints que retornam dados de profissional.
    NÃO inclui password_hash por segurança.
    """
    id: int
    role: ProfessionalRole
    is_active: bool
    salon_id: int
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "email": "joao@salao.com",
                "name": "João Silva",
                "role": "OWNER",
                "is_active": True,
                "salon_id": 1,
                "created_at": "2024-01-15T10:30:00",
                "updated_at": "2024-01-15T10:30:00"
            }
        }
    )


class ProfessionalWithSalon(ProfessionalResponse):
    """
    Schema de Profissional com dados do Salão incluídos.
    
    Útil para endpoints que precisam mostrar o salão do profissional.
    """
    salon: "SalonSimple"  # Forward reference
    
    model_config = ConfigDict(from_attributes=True)


class ProfessionalSimple(BaseModel):
    """
    Schema simplificado de Profissional.

    Usado quando se quer incluir profissional em outro schema
    sem todos os detalhes (ex: lista de profissionais em Salon).
    """
    id: int
    email: EmailStr
    name: str
    role: ProfessionalRole
    is_active: bool

    model_config = ConfigDict(from_attributes=True)