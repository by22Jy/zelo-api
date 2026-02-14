# ============================================
# app/api/v1/endpoints/auth.py
# ============================================
"""
Endpoints de autenticação.

Tokens são enviados via cookies httpOnly.
Authorization header continua suportado para API clients (Postman, testes).
"""

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.schemas.auth import (
    RegisterRequest,
    RegisterResponse,
    LoginRequest,
    LoginResponse,
    MultipleSalonsResponse,
    SelectSalonRequest
)
from app.services.auth_service import AuthService
from app.services.refresh_token_service import RefreshTokenService
from app.utils.jwt_helpers import create_access_token
from app.utils.cookie_helpers import set_auth_cookies, clear_auth_cookies
from app.dependencies.auth import get_current_professional
from app.models import Professional

router = APIRouter(prefix="/auth", tags=["Autenticação"])


def _build_user_dict(professional: Professional) -> dict:
    """Constrói dict de dados do usuário para response."""
    return {
        "id": professional.id,
        "email": professional.email,
        "name": professional.name,
        "role": professional.role.value,
        "salon_id": professional.salon_id,
        "salon_name": professional.salon.name
    }


def _create_auth_response(
    professional: Professional,
    db: Session,
    status_code: int = 200
) -> JSONResponse:
    """Cria response com cookies de autenticação."""
    token_data = {
        "sub": str(professional.id),
        "email": professional.email,
        "salon_id": professional.salon_id,
        "role": professional.role.value
    }

    access_token = create_access_token(token_data)
    refresh_token = RefreshTokenService.create_refresh_token(
        db, professional.id, professional.salon_id
    )

    user = _build_user_dict(professional)

    response = JSONResponse(
        content={"user": user},
        status_code=status_code
    )

    set_auth_cookies(response, access_token, refresh_token)

    return response


@router.post("/register", status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.RATE_LIMIT_LOGIN)
def register(request: Request, data: RegisterRequest, db: Session = Depends(get_db)):
    """
    Registra novo salão + profissional OWNER.

    Cria transação atômica: Salon + Professional (OWNER).
    Tokens enviados via cookies httpOnly.
    """
    result = AuthService.register(db, data)

    professional = result["professional"]

    return _create_auth_response(professional, db, status_code=201)


@router.post("/login")
@limiter.limit(settings.RATE_LIMIT_LOGIN)
def login(request: Request, data: LoginRequest, db: Session = Depends(get_db)):
    """
    Faz login com email e senha.

    Retorna:
    - Cookies + user info se tem apenas 1 vínculo ativo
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

    return _create_auth_response(professional, db)


@router.post("/login/select-salon")
@limiter.limit(settings.RATE_LIMIT_LOGIN)
def login_select_salon(
    request: Request,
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

    return _create_auth_response(professional, db)


@router.post("/logout")
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def logout(request: Request, db: Session = Depends(get_db)):
    """
    Faz logout: revoga refresh token no DB e limpa cookies.
    """
    refresh_token = request.cookies.get("refresh_token")

    if refresh_token:
        RefreshTokenService.revoke_refresh_token(db, refresh_token)

    response = JSONResponse(content={"message": "Logout realizado com sucesso"})
    clear_auth_cookies(response)

    return response


@router.post("/refresh")
@limiter.limit(settings.RATE_LIMIT_LOGIN)
def refresh(request: Request, db: Session = Depends(get_db)):
    """
    Renova o access token usando o refresh token do cookie.

    Rotaciona o refresh token (revoga o antigo, gera um novo).
    """
    from app.core.exceptions import InvalidTokenException
    from app.services.professional_service import ProfessionalService

    raw_refresh = request.cookies.get("refresh_token")
    if not raw_refresh:
        raise InvalidTokenException()

    # Validar refresh token
    refresh_token_record = RefreshTokenService.validate_refresh_token(db, raw_refresh)

    # Buscar profissional
    professional = ProfessionalService.get_professional_by_id(
        db, refresh_token_record.professional_id
    )

    if not professional:
        raise InvalidTokenException()

    # Validar que o profissional ainda está ativo
    AuthService.validate_professional_access(
        professional, refresh_token_record.salon_id
    )

    # Revogar o refresh token antigo (rotação)
    RefreshTokenService.revoke_refresh_token(db, raw_refresh)

    # Gerar novos tokens
    return _create_auth_response(professional, db)


@router.get("/me")
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_me(
    request: Request,
    current_professional: Professional = Depends(get_current_professional)
):
    """
    Retorna dados do profissional autenticado.

    Usado pelo frontend para validar sessão sem acesso ao token.
    """
    return {"user": _build_user_dict(current_professional)}
