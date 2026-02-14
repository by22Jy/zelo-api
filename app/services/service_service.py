# ============================================
# app/services/service_service.py
# ============================================

from sqlalchemy.orm import Session
from typing import Optional, List, Dict
from decimal import Decimal

from app.models import Service, ProfessionalService
from app.schemas.service import ServiceCreate, ServiceUpdate
from app.core.exceptions import (
    ServiceNotFoundException,
    InvalidOperationException
)


class ServiceService:
    """Service para gerenciar serviços do salão"""

    @staticmethod
    def create_service(
        db: Session, 
        data: ServiceCreate, 
        salon_id: int
    ) -> Service:
        """
        Cria um novo serviço no salão.
        
        Regras de negócio:
        - Nome do serviço deve ser único dentro do salão
        
        Args:
            db: Sessão do banco
            data: Dados do serviço
            salon_id: ID do salão
            
        Returns:
            Serviço criado
        """
        # Verificar se já existe serviço com mesmo nome neste salão
        existing = db.query(Service).filter(
            Service.name == data.name,
            Service.salon_id == salon_id
        ).first()
        
        if existing:
            raise InvalidOperationException(message="Serviço com este nome já existe neste salão.")
        
        new_service = Service(
            name=data.name,
            description=data.description,
            price=Decimal(data.price),
            duration_minutes=data.duration_minutes,
            salon_id=salon_id
        )
        
        db.add(new_service)
        db.commit()
        db.refresh(new_service)
        
        return new_service

    @staticmethod
    def get_service_by_id(
        db: Session, 
        service_id: int,
        salon_id: int
    ) -> Optional[Service]:
        """Busca serviço por ID (validando salão)"""
        return db.query(Service).filter(
            Service.id == service_id,
            Service.salon_id == salon_id
        ).first()
    
    @staticmethod
    def get_service_by_id_or_fail(
        db: Session, 
        service_id: int,
        salon_id: int
    ) -> Service:
        """Busca serviço por ID ou lança exceção (validando salão)"""
        service = ServiceService.get_service_by_id(db, service_id, salon_id)
        if not service:
            raise ServiceNotFoundException()
        return service
    
    @staticmethod
    def get_services_by_salon(
        db: Session,
        salon_id: int,
        include_inactive: bool = False,
        page: int = 1,
        page_size: int = 20
    ) -> Dict:
        """Lista serviços do salão com paginação."""
        query = db.query(Service).filter(Service.salon_id == salon_id)

        if not include_inactive:
            query = query.filter(Service.is_active)

        total = query.count()

        offset = (page - 1) * page_size
        items = query.order_by(Service.name).limit(page_size).offset(offset).all()

        return {
            "total": total,
            "items": items
        }
    
    @staticmethod
    def update_service(
        db: Session,
        service_id: int,
        salon_id: int,
        data: ServiceUpdate
    ) -> Service:
        """Atualiza um serviço"""
        service = ServiceService.get_service_by_id_or_fail(db, service_id, salon_id)
        
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(service, key, value)
        
        db.commit()
        db.refresh(service)
        
        return service
    
    @staticmethod
    def deactivate_service(
        db: Session,
        service_id: int,
        salon_id: int
    ) -> Service:
        """Desativa um serviço"""
        service = ServiceService.get_service_by_id_or_fail(db, service_id, salon_id)
        
        service.is_active = False
        db.commit()
        db.refresh(service)
        
        return service

    @staticmethod
    def assign_services_to_professional(
        db: Session,
        professional_id: int,
        service_ids: List[int],
        salon_id: int
    ) -> List[Service]:
        """
        Atribui serviços a um profissional.

        VALIDAÇÕES CRÍTICAS:
        1. Profissional pertence ao salão
        2. Todos os serviços pertencem ao salão
        3. Não permite vincular recursos de salões diferentes
        """
        from app.services.professional_service import ProfessionalService as ProfService

        # VALIDAÇÃO 1: Profissional pertence ao salão
        professional = ProfService.get_professional_by_id_or_fail(db, professional_id)

        if professional.salon_id != salon_id:
            raise InvalidOperationException(
                "Profissional não pertence a este salão"
            )

        # VALIDAÇÃO 2: Todos os serviços pertencem ao salão E estão ativos
        services = db.query(Service).filter(
            Service.id.in_(service_ids),
            Service.salon_id == salon_id,
            Service.is_active
        ).all()

        if len(services) != len(service_ids):
            raise InvalidOperationException(
                "Um ou mais serviços são inválidos ou não pertencem a este salão"
            )

        # Remover atribuições antigas
        db.query(ProfessionalService).filter(
            ProfessionalService.professional_id == professional_id
        ).delete()

        # Criar novas atribuições
        for service in services:
            ps = ProfessionalService(
                professional_id=professional_id,
                service_id=service.id
            )
            db.add(ps)

        db.commit()

        return services

    @staticmethod
    def get_services_by_professional(
        db: Session,
        professional_id: int
    ) -> List[Service]:
        """Lista serviços que um profissional pode prestar"""
        return db.query(Service).join(
            ProfessionalService,
            Service.id == ProfessionalService.service_id
        ).filter(
            ProfessionalService.professional_id == professional_id,
            Service.is_active
        ).order_by(Service.name).all()
    
