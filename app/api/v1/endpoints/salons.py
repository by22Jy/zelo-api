# ============================================
# app/api/v1/endpoints/salons.py
# ============================================
"""
Endpoints de salões.
"""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.models import Professional
from app.schemas.salon import SalonResponse, SalonUpdate, SalonWithProfessionals
from app.services import SalonService
from app.dependencies.auth import (
    get_current_professional,
    get_current_active_owner
)

router = APIRouter(prefix="/salons", tags=["Salões"])


@router.get("/my-salon", response_model=SalonResponse)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_my_salon(
    request: Request,
    current_professional: Professional = Depends(get_current_professional)
):
    """
    Retorna dados do salão atual.
    """
    return current_professional.salon


@router.get("/my-salon/with-professionals", response_model=SalonWithProfessionals)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_my_salon_with_team(
    request: Request,
    current_professional: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Retorna dados do salão com lista de profissionais.
    """
    salon = SalonService.get_salon_by_id_or_fail(
        db,
        current_professional.salon_id
    )
    
    return salon


@router.put("/my-salon", response_model=SalonResponse)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def update_my_salon(
    request: Request,
    data: SalonUpdate,
    current_user: Professional = Depends(get_current_active_owner),
    db: Session = Depends(get_db)
):
    """
    Atualiza dados do salão.
    
    **Permissão:**
    - Apenas OWNER pode atualizar o salão
    
    **Campos editáveis:**
    - ✅ `address` - Endereço físico do salão
    - ✅ `phone` - Telefone de contato
    - ✅ `is_active` - Ativar/desativar salão
    
    **Campos imutáveis (não podem ser alterados):**
    - ❌ `name` - Nome do salão (permanente)
    - ❌ `slug` - Link público (gerado automaticamente do nome)
    
    **Por que o nome é imutável?**
    1. Mantém consistência do link público compartilhado com clientes
    2. Preserva identidade e reputação do salão
    3. Evita confusão para clientes que já conhecem o salão
    
    **Nota:** Se realmente precisa alterar o nome (ex: rebranding),
    entre em contato com o suporte.
    
    **Exemplo de uso:**
```json
    {
        "address": "Avenida Principal, 789",
        "phone": "(41) 98888-8888"
    }
```
    """
    
    salon = SalonService.update_salon(
        db,
        current_user.salon_id,
        data
    )
    
    return salon


@router.post("/my-salon/deactivate", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def deactivate_my_salon(
    request: Request,
    current_user: Professional = Depends(get_current_active_owner),
    db: Session = Depends(get_db)
):
    """
    Desativa o salão.
    
    Apenas OWNER pode desativar.
    ATENÇÃO: Todos os profissionais perdem acesso a este salão.
    """
    
    SalonService.deactivate_salon(db, current_user.salon_id)


@router.post("/my-salon/reactivate", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def reactivate_my_salon(
    request: Request,
    current_user: Professional = Depends(get_current_active_owner),
    db: Session = Depends(get_db)
):
    """
    Reativa o salão.
    
    Apenas OWNER pode reativar.
    """
    
    SalonService.reactivate_salon(db, current_user.salon_id)