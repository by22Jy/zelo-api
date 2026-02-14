# app/api/v1/endpoints/services.py

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session
from typing import List

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import InvalidOperationException
from app.core.rate_limit import limiter
from app.dependencies.auth import get_current_active_admin_or_owner, get_current_professional
from app.models import Professional
from app.schemas.professional_service import AssignServicesRequest
from app.schemas.pagination import PaginatedResponse, build_paginated_response
from app.schemas.service import ServiceCreate, ServiceResponse, ServiceUpdate
from app.services.service_service import ServiceService


router = APIRouter(
    prefix="/services",
    tags=["Serviços"]
)

@router.post("/", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def create_service(
    request: Request,
    data: ServiceCreate,
    current_user: Professional = Depends(get_current_active_admin_or_owner),
    db: Session = Depends(get_db)
):
    """
    Cria novo serviço no salão.
    
    Apenas OWNER ou ADMIN podem criar serviços.
    """
    service = ServiceService.create_service(
        db,
        data,
        current_user.salon_id
    )
    return service

@router.get("/", response_model=PaginatedResponse[ServiceResponse])
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def list_services(
    request: Request,
    include_inactive: bool = False,
    page: int = Query(1, ge=1, description="Página"),
    page_size: int = Query(20, ge=1, le=100, description="Itens por página"),
    current_professional: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Lista serviços do salão com paginação.

    Query params:
    - include_inactive: Se True, inclui serviços inativos
    - page: Número da página (padrão 1)
    - page_size: Itens por página (padrão 20, máximo 100)
    """
    result = ServiceService.get_services_by_salon(
        db,
        current_professional.salon_id,
        include_inactive=include_inactive,
        page=page,
        page_size=page_size
    )
    return build_paginated_response(
        items=result["items"],
        total=result["total"],
        page=page,
        page_size=page_size
    )

@router.get("/{service_id}", response_model=ServiceResponse)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_service(
    request: Request,
    service_id: int,
    current_professional: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """Retorna dados de um serviço específico"""
    service = ServiceService.get_service_by_id_or_fail(
        db,
        service_id,
        current_professional.salon_id
    )
    return service


@router.put("/{service_id}", response_model=ServiceResponse)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def update_service(
    request: Request,
    service_id: int,
    data: ServiceUpdate,
    current_user: Professional = Depends(get_current_active_admin_or_owner),
    db: Session = Depends(get_db)
):
    """
    Atualiza um serviço.

    Apenas OWNER ou ADMIN podem atualizar serviços.
    """
    service = ServiceService.update_service(
        db,
        service_id,
        current_user.salon_id,
        data
    )
    return service


@router.patch("/{service_id}", response_model=ServiceResponse)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def patch_service(
    request: Request,
    service_id: int,
    data: ServiceUpdate,
    current_user: Professional = Depends(get_current_active_admin_or_owner),
    db: Session = Depends(get_db)
):
    """
    Atualiza parcialmente um serviço (PATCH method).

    Apenas OWNER ou ADMIN podem atualizar serviços.
    """
    service = ServiceService.update_service(
        db,
        service_id,
        current_user.salon_id,
        data
    )
    return service


@router.post("/{service_id}/deactivate", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def deactivate_service(
    request: Request,
    service_id: int,
    current_user: Professional = Depends(get_current_active_admin_or_owner),
    db: Session = Depends(get_db)
):
    """
    Desativa um serviço.
    
    Apenas OWNER ou ADMIN podem desativar serviços.
    """
    ServiceService.deactivate_service(db, service_id, current_user.salon_id)


@router.post("/assign-to-professional/{professional_id}", response_model=List[ServiceResponse])
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def assign_services_to_professional(
    request: Request,
    professional_id: int,
    data: AssignServicesRequest,
    current_user: Professional = Depends(get_current_active_admin_or_owner),
    db: Session = Depends(get_db)
):
    """
    Atribui serviços a um profissional.
    
    Substitui lista atual de serviços do profissional.
    Apenas OWNER ou ADMIN podem fazer isso.
    """
    services = ServiceService.assign_services_to_professional(
        db,
        professional_id,
        data.service_ids,
        current_user.salon_id
    )
    return services


@router.get("/by-professional/{professional_id}", response_model=List[ServiceResponse])
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_services_by_professional(
    request: Request,
    professional_id: int,
    current_professional: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Lista serviços que um profissional pode prestar.
    
    Valida que o profissional consultado pertence ao mesmo salão.
    """
    # 1. Buscar o profissional alvo
    from app.services.professional_service import ProfessionalService
    
    target_professional = ProfessionalService.get_professional_by_id_or_fail(
        db, 
        professional_id
    )
    
    # 2. VALIDAÇÃO DE SEGURANÇA: Verificar se é do mesmo salão
    if target_professional.salon_id != current_professional.salon_id:
        raise InvalidOperationException(
            "Não é possível consultar profissionais de outros salões"
        )
    
    # 3. Buscar serviços
    services = ServiceService.get_services_by_professional(db, professional_id)
    
    return services