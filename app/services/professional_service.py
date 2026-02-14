# ============================================
# app/services/professional_service.py
# ============================================
"""
Service para operações de Profissional.

Contém toda a lógica de negócio relacionada a profissionais.
"""

from psycopg2 import IntegrityError
from sqlalchemy.orm import Session
from typing import Optional, List, Dict

from app.models import Professional, ProfessionalRole
from app.schemas.professional import ProfessionalCreate, ProfessionalUpdate
from app.core.security import hash_password
from app.core.exceptions import (
    ProfessionalNotFoundException,
    DuplicateLinkException,
    InvalidOperationException,
    InsufficientPermissionsException
)

class ProfessionalService:
    """Service para gerenciar profissionais"""
    @staticmethod
    def create_professional(
        db: Session, 
        data: ProfessionalCreate, 
        salon_id: int
    ) -> Professional:
        """
        Cria um novo profissional no salão.
        
        Regras de negócio:
        - Email + salon_id devem ser únicos
        - Senha é hasheada automaticamente
        
        Args:
            db: Sessão do banco
            data: Dados do profissional
            salon_id: ID do salão
            
        Returns:
            Profissional criado
            
        Raises:
            DuplicateLinkException: Se email já existe neste salão
        """
        # Verificar se já existe vínculo
        existing = db.query(Professional).filter(
            Professional.email == data.email,
            Professional.salon_id == salon_id
        ).first()
        
        if existing:
            raise DuplicateLinkException()
        
        try:
            # Hash da senha
            password_hash = hash_password(data.password)
            
            # Criar profissional
            professional = Professional(
                email=data.email,
                name=data.name,
                password_hash=password_hash,
                role=data.role,
                salon_id=salon_id,
                is_active=True
            )
            
            db.add(professional)
            db.commit()
            db.refresh(professional)
            
            return professional
        except IntegrityError:
            db.rollback()
            raise DuplicateLinkException()

    @staticmethod
    def get_professional_by_id(
        db: Session, 
        professional_id: int
    ) -> Optional[Professional]:
        """Busca profissional por ID"""
        return db.query(Professional).filter(
            Professional.id == professional_id
        ).first()

    @staticmethod
    def get_professional_by_id_or_fail(
        db: Session, 
        professional_id: int
    ) -> Professional:
        """Busca profissional por ID ou lança exceção"""
        professional = ProfessionalService.get_professional_by_id(db, professional_id)
        if not professional:
            raise ProfessionalNotFoundException()
        return professional

    @staticmethod
    def get_professionals_by_salon(
        db: Session,
        salon_id: int,
        include_inactive: bool = False,
        page: int = 1,
        page_size: int = 20
    ) -> Dict:
        """
        Lista profissionais de um salão com paginação.

        Args:
            db: Sessão do banco
            salon_id: ID do salão
            include_inactive: Se True, inclui profissionais inativos
            page: Página atual (1-indexed)
            page_size: Itens por página

        Returns:
            Dict com total e lista de profissionais
        """
        query = db.query(Professional).filter(
            Professional.salon_id == salon_id
        )

        if not include_inactive:
            query = query.filter(Professional.is_active)

        total = query.count()

        offset = (page - 1) * page_size
        items = query.limit(page_size).offset(offset).all()

        return {
            "total": total,
            "items": items
        }

    @staticmethod
    def get_professional_by_email_and_salon(
        db: Session, 
        email: str, 
        salon_id: int
    ) -> Optional[Professional]:
        """Busca profissional por email em salão específico"""
        return db.query(Professional).filter(
            Professional.email == email,
            Professional.salon_id == salon_id
        ).first()

    @staticmethod
    def get_all_professional_links(
        db: Session, 
        email: str
    ) -> List[Professional]:
        """
        Retorna todos os vínculos de um profissional (todos os salões).
        
        Args:
            db: Sessão do banco
            email: Email do profissional
            
        Returns:
            Lista de vínculos (Professional)
        """
        return db.query(Professional).filter(
            Professional.email == email
        ).all()

    @staticmethod
    def update_professional(
        db: Session,
        professional_id: int,
        data: ProfessionalUpdate,
        current_user: Professional
    ) -> Professional:
        """
        Atualiza um profissional.
        
        Regras de negócio:
        - Apenas OWNER/ADMIN pode atualizar outros profissionais
        - Profissional pode atualizar a si mesmo (campos limitados)
        
        Args:
            db: Sessão do banco
            professional_id: ID do profissional a atualizar
            data: Dados para atualizar
            current_user: Profissional fazendo a requisição
            
        Returns:
            Profissional atualizado
        """
        professional = ProfessionalService.get_professional_by_id_or_fail(
            db, professional_id
        )
        
        # Verificar permissões
        is_owner_or_admin = current_user.role in [
            ProfessionalRole.OWNER, 
            ProfessionalRole.ADMIN
        ]
        is_self = current_user.id == professional_id
        
        if not (is_owner_or_admin or is_self):
            raise InsufficientPermissionsException()
        
        # Se não for OWNER/ADMIN, não pode mudar role ou is_active
        if not is_owner_or_admin:
            if data.role is not None or data.is_active is not None:
                raise InsufficientPermissionsException(
                    "Apenas administradores podem alterar cargo ou status"
                )
        
        # Atualizar campos
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(professional, key, value)
        
        db.commit()
        db.refresh(professional)
        
        return professional

    @staticmethod
    def deactivate_professional(
        db: Session,
        professional_id: int,
        salon_id: int
    ) -> Professional:
        """
        Desativa um profissional.
        
        Args:
            db: Sessão do banco
            professional_id: ID do profissional
            salon_id: ID do salão (validação)
            
        Returns:
            Profissional desativado
        """
        professional = ProfessionalService.get_professional_by_id_or_fail(
            db, professional_id
        )
        
        # Verificar se pertence ao salão correto
        if professional.salon_id != salon_id:
            raise InvalidOperationException(
                "Profissional não pertence a este salão"
            )
        
        professional.is_active = False
        db.commit()
        db.refresh(professional)
        
        return professional

