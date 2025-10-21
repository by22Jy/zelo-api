# ============================================
# app/dependencies/auth.py
# ============================================
"""
Dependencies de autenticação e autorização.

Funções reutilizáveis para validação de JWT e permissões.
"""

from fastapi import Depends, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from jose import JWTError, jwt
from typing import Optional

from app.core.database import get_db
from app.core.config import settings
from app.models import Professional, ProfessionalRole
from app.services.auth_service import AuthService
from app.services.professional_service import ProfessionalService
from app.core.exceptions import (
    InvalidTokenException,
    IncompleteTokenException,
    ProfessionalNotFoundException,
    InsufficientPermissionsException
)

security = HTTPBearer(auto_error=False)


def get_current_professional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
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

    Args:
        credentials: Credenciais Bearer do header Authorization
        db: Sessão do banco de dados

    Returns:
        Professional autenticado e validado

    Raises:
        InvalidTokenException: Token inválido ou expirado
        IncompleteTokenException: Token sem dados necessários
        ProfessionalNotFoundException: Profissional não existe
        ProfessionalInactiveException: Profissional inativo
        SalonInactiveException: Salão inativo

    Usage:
        @router.get("/me")
        def get_me(current_user: Professional = Depends(get_current_professional)):
            return current_user
    """
    # Se não há credenciais, retornar erro 401
    if not credentials:
        raise InvalidTokenException()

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


def get_current_active_professional(
    current_user: Professional = Depends(get_current_professional)
) -> Professional:
    """
    Dependency para garantir que o profissional está ativo.
    
    Adiciona camada extra de validação sobre get_current_professional.
    Útil para endpoints que requerem status ativo explícito.
    
    Args:
        current_user: Profissional autenticado
    
    Returns:
        Professional ativo
    
    Raises:
        ProfessionalInactiveException: Se profissional inativo
    
    Usage:
        @router.post("/critical-action")
        def action(user: Professional = Depends(get_current_active_professional)):
            ...
    """
    from app.core.exceptions import ProfessionalInactiveException
    
    if not current_user.is_active:
        raise ProfessionalInactiveException()
    
    return current_user


def get_current_active_owner(
    current_professional: Professional = Depends(get_current_professional)
) -> Professional:
    """
    Dependency para rotas que apenas OWNER pode acessar.
    
    Valida se o profissional autenticado tem role OWNER.
    
    Args:
        current_professional: Profissional autenticado
    
    Returns:
        Professional com role OWNER
    
    Raises:
        InsufficientPermissionsException: Se não for OWNER
    
    Usage:
        @router.delete("/salon")
        def delete_salon(owner: Professional = Depends(get_current_active_owner)):
            ...
    """
    if current_professional.role != ProfessionalRole.OWNER:
        raise InsufficientPermissionsException(
            "Apenas o dono do salão pode realizar esta ação"
        )
    
    return current_professional


def get_current_active_admin_or_owner(
    current_professional: Professional = Depends(get_current_professional)
) -> Professional:
    """
    Dependency para rotas que ADMIN ou OWNER podem acessar.
    
    Valida se o profissional tem role ADMIN ou OWNER.
    
    Args:
        current_professional: Profissional autenticado
    
    Returns:
        Professional com role ADMIN ou OWNER
    
    Raises:
        InsufficientPermissionsException: Se não for ADMIN ou OWNER
    
    Usage:
        @router.post("/professionals")
        def add_professional(
            admin: Professional = Depends(get_current_active_admin_or_owner)
        ):
            ...
    """
    allowed_roles = [ProfessionalRole.OWNER, ProfessionalRole.ADMIN]
    
    if current_professional.role not in allowed_roles:
        raise InsufficientPermissionsException(
            "Apenas administradores (OWNER ou ADMIN) podem realizar esta ação"
        )
    
    return current_professional


def require_role(*allowed_roles: ProfessionalRole):
    """
    Factory de dependency para exigir roles específicas.
    
    Cria uma dependency customizada que valida múltiplas roles.
    Útil para casos mais específicos que não são OWNER/ADMIN.
    
    Args:
        allowed_roles: Roles permitidas (um ou mais ProfessionalRole)
    
    Returns:
        Função de dependency
    
    Raises:
        InsufficientPermissionsException: Se não tiver role necessária
    
    Usage:
        # Permitir apenas OWNER
        @router.delete("/critical")
        def critical_action(
            user: Professional = Depends(require_role(ProfessionalRole.OWNER))
        ):
            ...
        
        # Permitir OWNER ou ADMIN
        @router.post("/manage")
        def manage(
            user: Professional = Depends(
                require_role(ProfessionalRole.OWNER, ProfessionalRole.ADMIN)
            )
        ):
            ...
    """
    def role_checker(
        current_user: Professional = Depends(get_current_professional)
    ) -> Professional:
        if current_user.role not in allowed_roles:
            roles_str = " ou ".join([role.value for role in allowed_roles])
            raise InsufficientPermissionsException(
                f"Esta ação requer permissão: {roles_str}"
            )
        return current_user
    
    return role_checker


def get_optional_current_professional(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
) -> Optional[Professional]:
    """
    Dependency para obter profissional atual se autenticado (opcional).
    
    Não lança exceção se não houver token. Retorna None se não autenticado.
    Útil para endpoints públicos com comportamento diferente para logados.
    
    Args:
        authorization: Header Authorization (opcional)
        db: Sessão do banco de dados
    
    Returns:
        Professional se autenticado e válido, None caso contrário
    
    Usage:
        @router.get("/public-info")
        def public_info(
            user: Optional[Professional] = Depends(get_optional_current_professional)
        ):
            if user:
                return {"message": f"Olá, {user.name}!"}
            return {"message": "Olá, visitante!"}
    """
    if not authorization or not authorization.startswith("Bearer "):
        return None
    
    try:
        token = authorization.replace("Bearer ", "")
        
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        
        professional_id = payload.get("sub")
        salon_id = payload.get("salon_id")
        
        if not professional_id or not salon_id:
            return None
        
        professional = ProfessionalService.get_professional_by_id(
            db,
            int(professional_id)
        )
        
        if not professional or not professional.is_active:
            return None
        
        # Validação adicional opcional
        try:
            AuthService.validate_professional_access(professional, salon_id)
        except Exception:
            return None
        
        return professional
    
    except Exception:
        # Qualquer erro, retorna None (não autenticado)
        return None


def verify_salon_access(salon_id: int):
    """
    Factory de dependency para verificar acesso a um salão específico.
    
    Valida se o profissional autenticado pertence ao salão especificado.
    
    Args:
        salon_id: ID do salão a validar
    
    Returns:
        Função de dependency
    
    Raises:
        InsufficientPermissionsException: Se não pertence ao salão
    
    Usage:
        @router.get("/salon/{salon_id}/info")
        def salon_info(
            salon_id: int,
            current_user: Professional = Depends(verify_salon_access(salon_id))
        ):
            # current_user já está validado para este salão
            ...
    """
    def salon_checker(
        current_user: Professional = Depends(get_current_professional)
    ) -> Professional:
        if current_user.salon_id != salon_id:
            raise InsufficientPermissionsException(
                "Você não tem acesso a este salão"
            )
        return current_user
    
    return salon_checker