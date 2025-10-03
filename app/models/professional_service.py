# ============================================
# app/models/professional_service.py
# ============================================

from __future__ import annotations  # Para permitir tipos auto-referenciados

from typing import TYPE_CHECKING
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import ForeignKey, DateTime, UniqueConstraint
from datetime import datetime, timezone

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.professional import Professional
    from app.models.service import Service

class ProfessionalService(Base):
    """
    Tabela associativa: Quais serviços cada profissional pode prestar.
    
    Permite controlar quais profissionais estão habilitados para cada serviço.
    Futuramente pode adicionar campos como: comissão personalizada, etc.
    
    Attributes:
        id: Identificador único
        professional_id: ID do profissional
        service_id: ID do serviço
        created_at: Quando o profissional foi habilitado para o serviço
        professional: Objeto Professional relacionado
        service: Objeto Service relacionado
    """
    __tablename__ = 'professional_services'
    
    # Colunas
    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    # Foreign Keys
    professional_id: Mapped[int] = mapped_column(ForeignKey('professionals.id'), nullable=False)
    service_id: Mapped[int] = mapped_column(ForeignKey('services.id'), nullable=False)

    # Coluna de auditoria
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Relacionamentos
    professional: Mapped[Professional] = relationship("Professional", back_populates="professional_services")
    service: Mapped[Service] = relationship("Service", back_populates="professional_services")

    __table_args__ = (
        UniqueConstraint('professional_id', 'service_id', name='uix_professional_service'),
    )    