# ============================================
# app/api/v1/endpoints/auth.py
# ============================================
"""
Endpoints de autenticação.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.auth import (
    RegisterRequest, 
    RegisterResponse,
    LoginRequest,
    LoginResponse,
    MultipleSalonsResponse,
    SelectSalonRequest
)
from app.services.auth_service import AuthService
from app.utils.jwt_helpers import create_access_token

router = APIRouter(prefix="/auth", tags=["Autenticação"])

@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    """
    Registra novo salão + profissional OWNER.
    
    Cria transação atômica: Salon + Professional (OWNER).
    Retorna token para login automático.
    """
    result = AuthService.register(db, data)
    
    professional = result["professional"]
    salon = result["salon"]
    
    token_data = {
        "sub": str(professional.id),
        "email": professional.email,
        "salon_id": salon.id,
        "role": professional.role.value
    }
    
    access_token = create_access_token(token_data)
    
    return RegisterResponse(
        professional_id=professional.id,
        salon_id=salon.id,
        access_token=access_token,
        token_type="bearer"
    )

@router.post("/login")
def login(data: LoginRequest, db: Session = Depends(get_db)):
    """
    Faz login com email e senha.
    
    Retorna:
    - Token se tem apenas 1 vínculo ativo
    - Lista de salões se tem múltiplos vínculos
    """
    
    active_links = AuthService.authenticate(db, data.email, data.password)
    
    # Se tem múltiplos vínculos, retorna lista para escolher
    if len(active_links) > 1:
        return MultipleSalonsResponse(
            message="Você trabalha em múltiplos salões. Escolha qual deseja acessar:",
            salons=[
                {
                    "professional_id": p.id,
                    "salon_id": p.salon.id,
                    "salon_name": p.salon.name,
                    "role": p.role.value,
                    "address": p.salon.address
                }
                for p in active_links
            ]
        )
    
    # Único vínculo - faz login direto
    professional = active_links[0]

    token_data = {
        "sub": str(professional.id),
        "email": professional.email,
        "salon_id": professional.salon_id,
        "role": professional.role.value
    }
    
    token = create_access_token(token_data)
    
    return LoginResponse(
        access_token=token,
        user={
            "id": professional.id,
            "email": professional.email,
            "name": professional.name,
            "role": professional.role.value,
            "salon_id": professional.salon_id,
            "salon_name": professional.salon.name
        }
    )


@router.post("/login/select-salon", response_model=LoginResponse)
def login_select_salon(
    data: SelectSalonRequest,
    db: Session = Depends(get_db)
):
    """
    Faz login em salão específico (quando usuário tem múltiplos vínculos).
    """
    
    # Autenticar (valida senha)
    active_links = AuthService.authenticate(db, data.email, data.password)
    
    # Buscar vínculo específico
    professional = next(
        (p for p in active_links if p.id == data.professional_id),
        None
    )
    
    if not professional:
        from app.core.exceptions import LinkNotFoundException
        raise LinkNotFoundException()
    
    token_data={
            "sub": str(professional.id),
            "email": professional.email,
            "salon_id": professional.salon_id,
            "role": professional.role.value
        }

    # Gerar token
    token = create_access_token(token_data)
    
    return LoginResponse(
        access_token=token,
        user={
            "id": professional.id,
            "email": professional.email,
            "name": professional.name,
            "role": professional.role.value,
            "salon_id": professional.salon_id,
            "salon_name": professional.salon.name
        }
    )