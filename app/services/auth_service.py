# ============================================
# app/services/auth_service.py
# ============================================
"""
Service para autenticação.

Contém lógica de registro, login e gerenciamento de tokens.
"""

from sqlalchemy.orm import Session
from typing import List, Dict, Any

from app.models import Professional, Salon, ProfessionalRole
from app.schemas.auth import RegisterRequest
from app.schemas.salon import SalonCreate
from app.core.security import hash_password, verify_password
from app.core.exceptions import (
    InvalidCredentialsException,
    NoActiveLinksException,
    ActiveOwnerExistsException,
    ProfessionalInactiveException,
    SalonInactiveException
)
from app.services.professional_service import ProfessionalService
from app.services.salon_service import SalonService

class AuthService:
    """Service para autenticação e autorização"""

    @staticmethod
    def register(db: Session, data: RegisterRequest) -> Dict[str, Any]:
        """
        Registra novo salão + profissional OWNER.

        Transação atômica: cria Salon e Professional juntos.

        Regras de negócio:
        - Email deve ser único como OWNER ativo
        - Cria salão com status ativo
        - Cria profissional com role OWNER

        Args:
            db: Sessão do banco
            data: Dados de registro

        Returns:
            Dict com professional e salon criados

        Raises:
            ActiveOwnerExistsException: Se já é owner de outro salão ativo
        """
        # Verificar se já é OWNER ativo em outro salão
        existing_owner = db.query(Professional).filter(
            Professional.email == data.email,
            Professional.role == ProfessionalRole.OWNER,
            Professional.is_active
        ).first()

        if existing_owner:
            raise ActiveOwnerExistsException(existing_owner.salon.name)

        try:
            # 1. Criar salão usando SalonService (gera slug automaticamente)
            salon_data = SalonCreate(
                name=data.salon_name,
                address=data.salon_address,
                phone=data.salon_phone
            )
            salon = SalonService.create_salon(db, salon_data)

            # 2. Criar profissional OWNER
            password_hash = hash_password(data.password)

            professional = Professional(
                email=data.email,
                name=data.name,
                password_hash=password_hash,
                role=ProfessionalRole.OWNER,
                salon_id=salon.id,
                is_active=True
            )
            db.add(professional)

            # 3. Commit transação
            db.commit()
            db.refresh(professional)
            db.refresh(salon)

            return {
                "professional": professional,
                "salon": salon
            }

        except Exception as e:
            db.rollback()
            raise e

    @staticmethod
    def authenticate(
        db: Session, 
        email: str, 
        password: str
    ) -> List[Professional]:
        """
        Autentica um profissional.
        
        Retorna lista de vínculos ativos (profissional E salão ativos).
        
        Args:
            db: Sessão do banco
            email: Email do profissional
            password: Senha em texto
            
        Returns:
            Lista de Professional (vínculos ativos)
            
        Raises:
            InvalidCredentialsException: Se email/senha incorretos
            NoActiveLinksException: Se não tem vínculos ativos
        """
        # 1. Buscar todos os profissionais com este email
        professionals = ProfessionalService.get_all_professional_links(db, email)
        
        if not professionals:
            raise InvalidCredentialsException()
        
        # 2. Verificar senha (usa primeiro registro, pois senha é igual)
        if not verify_password(password, professionals[0].password_hash):
            raise InvalidCredentialsException()
        
        # 3. Filtrar apenas vínculos ativos (profissional E salão)
        active_links = [
            p for p in professionals
            if p.is_active and p.salon.is_active
        ]
        
        if not active_links:
            raise NoActiveLinksException()
        
        return active_links
    
    @staticmethod
    def validate_professional_access(
        professional: Professional,
        salon_id: int
    ) -> None:
        """
        Valida se profissional pode acessar o sistema.
        
        Valida:
        - Profissional está ativo
        - Salão está ativo
        - Profissional pertence ao salão correto
        
        Args:
            professional: Profissional a validar
            salon_id: ID do salão do token
            
        Raises:
            ProfessionalInactiveException: Se profissional inativo
            SalonInactiveException: Se salão inativo
            InvalidOperationException: Se salão não corresponde
        """
        from app.core.exceptions import WrongSalonAccessException
        
        if not professional.is_active:
            raise ProfessionalInactiveException()
        
        if not professional.salon.is_active:
            raise SalonInactiveException(professional.salon.name)
        
        if professional.salon_id != salon_id:
            raise WrongSalonAccessException()