# ============================================
# app/schemas/professional_service.py
# ============================================

from pydantic import BaseModel, ConfigDict, Field
from typing import List
from app.schemas.service import ServiceSimple
from app.schemas.professional import ProfessionalSimple

class AssignServicesRequest(BaseModel):
    """Schema para atribuir serviços a um profissional"""
    service_ids: List[int] = Field(...,min_length=1, description="Lista de IDs de serviços a serem atribuídos")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "service_ids": [1, 2, 3]
            }
        }
    )

class ProfessionalWithServices(BaseModel):
    """Profissional com lista de serviços que presta"""
    id: int
    name: str
    email: str
    services: List[ServiceSimple] = []
    
    model_config = ConfigDict(from_attributes=True)

class ServiceWithProfessionals(BaseModel):
    """Serviço com lista de profissionais habilitados"""
    id: int
    name: str
    description: str
    price: float
    duration_minutes: int
    professionals: List[ProfessionalSimple] = []
    
    model_config = ConfigDict(from_attributes=True)

# Resolver forward references
ProfessionalWithServices.model_rebuild()
ServiceWithProfessionals.model_rebuild()
ProfessionalSimple.model_rebuild()
ServiceSimple.model_rebuild()