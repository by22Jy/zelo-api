# ============================================
# app/services/salon_service.py
# ============================================
"""
Service para operações de Salão.

Contém toda a lógica de negócio relacionada a salões.
"""

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Optional, List

from app.models import Salon
from app.schemas.salon import SalonCreate, SalonUpdate
from app.core.exceptions import (
    SalonNotFoundException,
    InvalidOperationException
)


class SalonService:
    """Service para gerenciar salões"""

    @staticmethod
    def create_salon(db: Session, data: SalonCreate) -> Salon:
        """
        Cria um novo salão.
        
        Args:
            db: Sessão do banco
            data: Dados do salão
            
        Returns:
            Salão criado
        """
        salon = Salon(
            name=data.name,
            address=data.address,
            phone=data.phone,
            is_active=True
        )
        
        db.add(salon)
        db.commit()
        db.refresh(salon)
        
        return salon

    @staticmethod
    def get_salon_by_id(db: Session, salon_id: int) -> Optional[Salon]:
        """
        Busca salão por ID.
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão
            
        Returns:
            Salão ou None
        """
        return db.query(Salon).filter(Salon.id == salon_id).first()
    
    @staticmethod
    def get_salon_by_id_or_fail(db: Session, salon_id: int) -> Salon:
        """
        Busca salão por ID ou lança exceção se não encontrado.
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão
            
        Returns:
            Salão encontrado
            
        Raises:
            SalonNotFoundException: Se o salão não existir
        """
        salon = SalonService.get_salon_by_id(db, salon_id)
        if not salon:
            raise SalonNotFoundException(f"Salão com ID {salon_id} não encontrado.")
        return salon
    
    @staticmethod
    def update_salon(db: Session, salon_id: int, data: SalonUpdate) -> Salon:
        """
        Atualiza dados de um salão existente.
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão a ser atualizado
            data: Dados para atualizar
            
        Returns:
            Salão atualizado
            
        Raises:
            SalonNotFoundException: Se o salão não existir
        """
        salon = SalonService.get_salon_by_id_or_fail(db, salon_id)
        
        # Atualizar apenas campos fornecidos
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(salon, key, value)
        
        db.commit()
        db.refresh(salon)
        
        return salon
    
    @staticmethod
    def deactivate_salon(db: Session, salon_id: int) -> Salon:
        """
        Desativa um salão.

        IMPORTANTE: Quando um salão é desativado, todos os profissionais
        vinculados a ESTE salão perdem acesso ao mesmo.

        Se um profissional trabalha em múltiplos salões, ele perde acesso
        apenas a este salão específico, mantendo acesso aos outros salões
        onde estiver vinculado e ativo.

        Args:
            db: Sessão do banco
            salon_id: ID do salão

        Returns:
            Salão desativado

        Example:
            # João trabalha em Salão A e Salão B
            deactivate_salon(db, salon_id=A)
            # Resultado: João perde acesso ao Salão A, mas mantém acesso ao Salão B
        """
        salon = SalonService.get_salon_by_id_or_fail(db, salon_id)

        salon.is_active = False
        db.commit()
        db.refresh(salon)

        return salon

    @staticmethod
    def reactivate_salon(db: Session, salon_id: int) -> Salon:
        """
        Reativa um salão.

        Args:
            db: Sessão do banco
            salon_id: ID do salão

        Returns:
            Salão reativado
        """
        salon = SalonService.get_salon_by_id_or_fail(db, salon_id)

        salon.is_active = True
        db.commit()
        db.refresh(salon)

        return salon

    @staticmethod
    def delete_salon(db: Session, salon_id: int) -> bool:
        """
        Deleta um salão permanentemente.
        
        ATENÇÃO: Esta operação é irreversível!
        Considere usar deactivate_salon() ao invés.
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão
            
        Returns:
            True se deletado
        """
        salon = SalonService.get_salon_by_id_or_fail(db, salon_id)
        
        db.delete(salon)
        db.commit()
        
        return True
    
