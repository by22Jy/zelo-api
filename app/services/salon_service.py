# ============================================
# app/services/salon_service.py
# ============================================
"""
Service para operações de Salão.

Contém toda a lógica de negócio relacionada a salões.
"""

from sqlalchemy.orm import Session
from typing import Optional

from app.models import Salon
from app.schemas.salon import SalonCreate, SalonUpdate
from app.utils.slug_generator import generate_slug
from app.core.exceptions import (
    SalonNotFoundException
)


class SalonService:
    """Service para gerenciar salões"""

    @staticmethod
    def _generate_unique_slug(db: Session, name: str) -> str:
        """
        Gera slug único para o salão.
        
        Se o slug já existe, adiciona sufixo numérico.
        
        Args:
            db: Sessão do banco
            name: Nome do salão
            
        Returns:
            Slug único
            
        Examples:
            "Salão Beleza Total" → "salao-beleza-total"
            Se já existe: "salao-beleza-total-2"
        """
        base_slug = generate_slug(name)
        slug = base_slug
        counter = 1
        
        # Verificar se slug já existe
        while db.query(Salon).filter(Salon.slug == slug).first():
            counter += 1
            slug = f"{base_slug}-{counter}"
        
        return slug    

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
        # Gerar slug único
        slug = SalonService._generate_unique_slug(db, data.name)

        salon = Salon(
            name=data.name,
            address=data.address,
            phone=data.phone,
            slug=slug,  # ← GERADO AUTOMATICAMENTE!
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
        
        REGRAS DE NEGÓCIO:
        - ✅ Campos editáveis: address, phone, is_active
        - ❌ Campos imutáveis: name, slug (permanentes após criação)
        
        O nome do salão é permanente para:
        1. Manter consistência do link público (slug)
        2. Preservar identidade do salão
        3. Evitar confusão para clientes
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão
            data: Dados para atualizar (apenas campos permitidos)
            
        Returns:
            Salão atualizado
            
        Raises:
            SalonNotFoundException: Se salão não existe
            InvalidOperationException: Se tentar alterar nome
            
        Example:
            >>> # ✅ Permitido
            >>> data = SalonUpdate(address="Nova Rua, 123", phone="(41) 98888-8888")
            >>> salon = SalonService.update_salon(db, salon_id=1, data=data)
            
            >>> # ❌ Não permitido (lança exceção)
            >>> data = SalonUpdate(name="Novo Nome")
            >>> salon = SalonService.update_salon(db, salon_id=1, data=data)
            InvalidOperationException: O nome do salão não pode ser alterado...
        """
        salon = SalonService.get_salon_by_id_or_fail(db, salon_id)
        
        update_data = data.model_dump(exclude_unset=True)
        
        # ============================================
        # VALIDAÇÃO: TENTATIVA DE MUDAR NOME
        # ============================================
        if 'name' in update_data:
            # Se enviou o nome E está tentando mudar
            if update_data['name'] != salon.name:
                from app.core.exceptions import InvalidOperationException
                raise InvalidOperationException(
                    "O nome do salão não pode ser alterado após a criação. "
                    "O nome é permanente para manter a consistência do link público do salão. "
                    "Se realmente precisa alterar, entre em contato com o suporte."
                )
            # Se enviou o mesmo nome, apenas ignora
            update_data.pop('name')
        
        # ============================================
        # PROTEÇÃO: REMOVER CAMPOS IMUTÁVEIS
        # ============================================
        # Lista de campos que nunca podem ser alterados
        immutable_fields = ['slug', 'id', 'created_at', 'updated_at']
        for field in immutable_fields:
            update_data.pop(field, None)
        
        # ============================================
        # ATUALIZAR CAMPOS PERMITIDOS
        # ============================================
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
    
