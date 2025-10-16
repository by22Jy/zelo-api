# ============================================
# app/models/service.py
# ============================================
"""
Modelo Service - Representa um serviço oferecido pelo salão.

Relacionamentos:
- Um serviço pertence a um salão (N:1)
- Um serviço pode ser prestado por vários profissionais (N:N via professional_services)
"""

from __future__ import annotations  # Permite usar tipos antes de serem definidos

from typing import TYPE_CHECKING
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Numeric, ForeignKey, DateTime
from datetime import timezone, datetime
from decimal import Decimal

from app.models.base import Base

# Importações apenas para type checking (não em runtime)
if TYPE_CHECKING:
    from app.models.professional_service import ProfessionalService
    from app.models.salon import Salon
    from app.models.appointment import Appointment


class Service(Base):
    """
    Modelo de Serviço.
    
    Representa um serviço que o salão oferece, como corte de cabelo,
    manicure, etc. Cada serviço tem um preço, duração e pode ser
    prestado por múltiplos profissionais.
    
    Attributes:
        id: Identificador único
        name: Nome do serviço (ex: "Corte Feminino")
        description: Descrição detalhada do serviço (opcional)
        price: Preço em decimal (ex: 50.00)
        duration_minutes: Duração estimada em minutos (padrão: 30)
        is_active: Se o serviço está disponível para agendamento
        created_at: Timestamp de criação
        updated_at: Timestamp da última atualização
        salon_id: ID do salão que oferece este serviço
        salon: Referência ao objeto Salon
        professional_services: Lista de vínculos com profissionais
    """
    __tablename__ = 'services'
    
    # Colunas principais
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(nullable=False)
    description: Mapped[str | None] = mapped_column(nullable=True)
    
    # Preço com precisão decimal (10 dígitos no total, 2 após vírgula)
    # Exemplo: 9999999.99 é o valor máximo
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    
    # Duração padrão de 30 minutos
    duration_minutes: Mapped[int] = mapped_column(default=30, nullable=False)
    
    # Controle de estado (ativo/inativo)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    
    # Timestamps automáticos
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc), 
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Foreign Key: todo serviço pertence a um salão
    salon_id: Mapped[int] = mapped_column(ForeignKey('salons.id'), nullable=False)

    # Relacionamento N:1 com Salon
    # Um serviço pertence a um salão, um salão tem vários serviços
    salon: Mapped[Salon] = relationship(
        "Salon", 
        back_populates="services"
    )

    # Relacionamento N:N com Professional via tabela associativa
    # Um serviço pode ser prestado por vários profissionais
    # Quando deletar o serviço, deleta os vínculos automaticamente
    professional_services: Mapped[list[ProfessionalService]] = relationship(
        "ProfessionalService",
        back_populates="service",
        cascade="all, delete-orphan"
    )

    appointments: Mapped[list["Appointment"]] = relationship(
        "Appointment",
        back_populates="service"
    )

    def __repr__(self) -> str:
        return (
            f"<Service(id={self.id}, name='{self.name}', "
            f"price={self.price}, duration={self.duration_minutes}min, "
            f"active={self.is_active})>"
        )