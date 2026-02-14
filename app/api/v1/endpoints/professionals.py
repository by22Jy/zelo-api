# ============================================
# app/api/v1/endpoints/professionals.py
# ============================================
"""
Endpoints de profissionais.
"""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session
from typing import List

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.models import Professional
from app.schemas.professional import (
    ProfessionalCreate,
    ProfessionalUpdate,
    ProfessionalResponse,
    ProfessionalSimple
)
from app.services import ProfessionalService
from app.dependencies.auth import (
    get_current_professional,
    get_current_active_admin_or_owner
)

router = APIRouter(prefix="/professionals", tags=["Profissionais"])

@router.get("/me", response_model=ProfessionalResponse)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_my_profile(
    request: Request,
    current_professional: Professional = Depends(get_current_professional)
):
    """
    Retorna dados do profissional autenticado.
    """
    return current_professional


@router.put("/me", response_model=ProfessionalResponse)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def update_my_profile(
    request: Request,
    data: ProfessionalUpdate,
    current_professional: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Atualiza dados do próprio profissional.
    
    Profissional pode atualizar: name, email
    Não pode atualizar: role, is_active (apenas ADMIN/OWNER)
    """
    
    professional = ProfessionalService.update_professional(
        db,
        current_professional.id,
        data,
        current_professional
    )
    
    return professional


@router.get("/", response_model=List[ProfessionalSimple])
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def list_professionals(
    request: Request,
    include_inactive: bool = False,
    current_professional: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Lista profissionais do salão.
    
    Query params:
    - include_inactive: Se True, inclui profissionais inativos
    """
    
    professionals = ProfessionalService.get_professionals_by_salon(
        db,
        current_professional.salon_id,
        include_inactive=include_inactive
    )
    
    return professionals


@router.post("/", response_model=ProfessionalResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def create_professional(
    request: Request,
    data: ProfessionalCreate,
    current_user: Professional = Depends(get_current_active_admin_or_owner),
    db: Session = Depends(get_db)
):
    """
    Adiciona novo profissional ao salão.
    
    Apenas OWNER ou ADMIN podem adicionar profissionais.
    """
    
    professional = ProfessionalService.create_professional(
        db,
        data,
        current_user.salon_id
    )
    
    return professional


@router.put("/{professional_id}", response_model=ProfessionalResponse)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def update_professional(
    request: Request,
    professional_id: int,
    data: ProfessionalUpdate,
    current_user: Professional = Depends(get_current_active_admin_or_owner),
    db: Session = Depends(get_db)
):
    """
    Atualiza um profissional.
    
    Apenas OWNER ou ADMIN podem atualizar outros profissionais.
    """
    
    professional = ProfessionalService.update_professional(
        db,
        professional_id,
        data,
        current_user
    )
    
    return professional


@router.post("/{professional_id}/deactivate", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def deactivate_professional(
    request: Request,
    professional_id: int,
    current_user: Professional = Depends(get_current_active_admin_or_owner),
    db: Session = Depends(get_db)
):
    """
    Desativa um profissional.
    
    Apenas OWNER ou ADMIN podem desativar profissionais.
    """
    
    ProfessionalService.deactivate_professional(
        db,
        professional_id,
        current_user.salon_id
    )