# app/services/customer_service.py

"""
Service para operações de Cliente.

Contém toda a lógica de negócio relacionada a clientes.
"""

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Dict, Optional

from app.models import Customer
from app.schemas.customer import CustomerCreate, CustomerUpdate, normalize_phone_format
from app.core.exceptions import (
    CustomerNotFoundException,
    DuplicateLinkException
)


class CustomerService:
    """Service para gerenciar clientes"""
    
    @staticmethod
    def create_customer(
        db: Session, 
        data: CustomerCreate, 
        salon_id: int,
        created_by_professional_id: Optional[int] = None
    ) -> Customer:
        """
        Cria um novo cliente no salão.
        
        Regras de negócio:
        - phone + salon_id devem ser únicos
        
        Args:
            db: Sessão do banco
            data: Dados do cliente
            salon_id: ID do salão
            created_by_professional_id: ID do profissional que está criando (None para auto-cadastro)
            
        Returns:
            Cliente criado
            
        Raises:
            DuplicateLinkException: Se telefone já existe neste salão
        """
        # Verificar se já existe cliente com este telefone neste salão
        existing = db.query(Customer).filter(
            Customer.phone == data.phone,
            Customer.salon_id == salon_id
        ).first()
        
        if existing:
            raise DuplicateLinkException()
        
        try:
            new_customer = Customer(
                name=data.name,
                email=data.email,
                phone=data.phone,
                birth_date=data.birth_date,
                is_active=True,
                created_by_professional_id=created_by_professional_id,
                salon_id=salon_id
            )
            
            db.add(new_customer)
            db.commit()
            db.refresh(new_customer)
            
            return new_customer
            
        except IntegrityError:
            db.rollback()
            raise DuplicateLinkException()

    @staticmethod
    def get_customer_by_id(
        db: Session, 
        customer_id: int, 
        salon_id: int
    ) -> Optional[Customer]:
        """
        Busca cliente por ID em um salão específico.
        
        Args:
            db: Sessão do banco
            customer_id: ID do cliente
            salon_id: ID do salão
            
        Returns:
            Cliente encontrado ou None
        """
        return db.query(Customer).filter(
            Customer.id == customer_id,
            Customer.salon_id == salon_id
        ).first()
    
    @staticmethod
    def get_customer_by_id_or_fail(
        db: Session, 
        customer_id: int, 
        salon_id: int
    ) -> Customer:
        """
        Busca cliente por ID ou lança exceção se não encontrar.
        
        Args:
            db: Sessão do banco
            customer_id: ID do cliente
            salon_id: ID do salão
            
        Returns:
            Cliente encontrado
            
        Raises:
            CustomerNotFoundException: Se cliente não for encontrado
        """
        customer = CustomerService.get_customer_by_id(db, customer_id, salon_id)
        if not customer:
            raise CustomerNotFoundException()
        return customer

    @staticmethod
    def get_customers_by_salon(
        db: Session,
        salon_id: int,
        include_inactive: bool = False,
        page: int = 1,
        page_size: int = 20
    ) -> Dict:
        """
        Lista clientes de um salão com paginação.

        Args:
            db: Sessão do banco
            salon_id: ID do salão
            include_inactive: Se True, inclui clientes inativos
            page: Página atual (1-indexed)
            page_size: Itens por página

        Returns:
            Dict com total e lista de clientes
        """
        query = db.query(Customer).filter(
            Customer.salon_id == salon_id
        )

        if not include_inactive:
            query = query.filter(Customer.is_active)

        total = query.count()

        offset = (page - 1) * page_size
        items = query.order_by(Customer.name).limit(page_size).offset(offset).all()

        return {
            "total": total,
            "items": items
        }
    
    @staticmethod
    def get_customer_by_phone_and_salon(
        db: Session,
        phone: str,
        salon_id: int
    ) -> Optional[Customer]:
        """
        Busca cliente por telefone em um salão específico.

        Args:
            db: Sessão do banco
            phone: Telefone do cliente (qualquer formato)
            salon_id: ID do salão

        Returns:
            Cliente encontrado ou None
        """
        # Normaliza o telefone para o formato padrão antes de buscar
        try:
            normalized_phone = normalize_phone_format(phone)
        except ValueError:
            # Telefone inválido, não vai encontrar
            return None

        return db.query(Customer).filter(
            Customer.phone == normalized_phone,
            Customer.salon_id == salon_id
        ).first()
    
    @staticmethod
    def update_customer(
        db: Session,
        customer_id: int,
        salon_id: int,
        data: CustomerUpdate
    ) -> Customer:
        """
        Atualiza os dados de um cliente.
        
        Args:
            db: Sessão do banco
            customer_id: ID do cliente
            salon_id: ID do salão
            data: Dados para atualização
            
        Returns:
            Cliente atualizado
            
        Raises:
            CustomerNotFoundException: Se cliente não for encontrado
            DuplicateLinkException: Se tentar mudar telefone para um já existente
        """
        customer = CustomerService.get_customer_by_id_or_fail(db, customer_id, salon_id)
        
        # Se está mudando o telefone, verificar se já não existe outro cliente com esse telefone
        if data.phone is not None and data.phone != customer.phone:
            existing = db.query(Customer).filter(
                Customer.phone == data.phone,
                Customer.salon_id == salon_id,
                Customer.id != customer_id
            ).first()
            
            if existing:
                raise DuplicateLinkException()
        
        # Atualizar apenas campos fornecidos
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(customer, key, value)
        
        db.commit()
        db.refresh(customer)
        
        return customer
    
    @staticmethod
    def deactivate_customer(
        db: Session,
        customer_id: int,
        salon_id: int
    ) -> Customer:
        """
        Desativa um cliente.
        
        Args:
            db: Sessão do banco
            customer_id: ID do cliente
            salon_id: ID do salão
            
        Returns:
            Cliente desativado
            
        Raises:
            CustomerNotFoundException: Se cliente não for encontrado
        """
        customer = CustomerService.get_customer_by_id_or_fail(db, customer_id, salon_id)
        customer.is_active = False
        db.commit()
        db.refresh(customer)
        return customer
    
    @staticmethod
    def reactivate_customer(
        db: Session,
        customer_id: int,
        salon_id: int
    ) -> Customer:
        """
        Reativa um cliente.
        
        Args:
            db: Sessão do banco
            customer_id: ID do cliente
            salon_id: ID do salão
            
        Returns:
            Cliente reativado
            
        Raises:
            CustomerNotFoundException: Se cliente não for encontrado
        """
        customer = CustomerService.get_customer_by_id_or_fail(db, customer_id, salon_id)
        customer.is_active = True
        db.commit()
        db.refresh(customer)
        return customer