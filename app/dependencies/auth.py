# ============================================
# app/dependencies/auth.py
# ============================================
"""
Dependencies do FastAPI.

Funções reutilizáveis para validação e autenticação.
"""

from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from jose import JWTError, jwt

from app.core.database import get_db
from app.core.config import settings
from app.models import Professional, ProfessionalRole
from app.services import AuthService, ProfessionalService
from app.core.exceptions import (
    InvalidTokenException,
    IncompleteTokenException,
    ProfessionalNotFoundException,
    InsufficientPermissionsException
)

security = HTTPBearer()


def get_current_professional(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> Professional:
    """
    Dependency que retorna o profissional autenticado.
    
    Valida:
    - Token JWT válido
    - Profissional existe
    - Profissional está ativo
    - Salão está ativo
    - Profissional pertence ao salão do token
    
    Usage:
        @router.get("/route")
        def my_route(current_user: Professional = Depends(get_current_professional)):
            ...
    """
    
    token = credentials.credentials
    
    # Decodificar token
    try:
        payload = jwt.decode(
            token, 
            settings.SECRET_KEY, 
            algorithms=[settings.ALGORITHM]
        )
    except JWTError:
        raise InvalidTokenException()
    
    # Extrair dados
    professional_id: str = payload.get("sub")
    salon_id: int = payload.get("salon_id")
    
    if not professional_id or not salon_id:
        raise IncompleteTokenException()
    
    # Buscar profissional
    professional = ProfessionalService.get_professional_by_id(
        db, 
        int(professional_id)
    )
    
    if not professional:
        raise ProfessionalNotFoundException()
    
    # Validar acesso (profissional ativo + salão ativo + salão correto)
    AuthService.validate_professional_access(professional, salon_id)
    
    return professional


def get_current_active_owner(
    current_professional: Professional = Depends(get_current_professional)
) -> Professional:
    """
    Dependency para rotas que apenas OWNER pode acessar.
    
    Usage:
        @router.delete("/salon")
        def delete_salon(owner: Professional = Depends(get_current_active_owner)):
            ...
    """
    
    if current_professional.role != ProfessionalRole.OWNER:
        raise InsufficientPermissionsException("OWNER")
    
    return current_professional


def get_current_active_admin_or_owner(
    current_professional: Professional = Depends(get_current_professional)
) -> Professional:
    """
    Dependency para rotas que ADMIN ou OWNER podem acessar.
    
    Usage:
        @router.post("/professionals")
        def add_professional(
            admin: Professional = Depends(get_current_active_admin_or_owner)
        ):
            ...
    """
    
    allowed_roles = [ProfessionalRole.OWNER, ProfessionalRole.ADMIN]
    
    if current_professional.role not in allowed_roles:
        raise InsufficientPermissionsException("OWNER ou ADMIN")
    
    return current_professional