# ============================================
# app/models/salon.py
# ============================================
"""
Modelo Salon - Representa um salão de beleza.

Relacionamentos:
- Um salão tem vários profissionais (1:N)
"""

from __future__ import annotations  # Para permitir tipos auto-referenciados

from typing import TYPE_CHECKING
from sqlalchemy import Integer, String, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime, timezone

from app.models.base import Base
from app.models.service import Service

if TYPE_CHECKING:
    from app.models.professional import Professional
    from app.models.customer import Customer
    from app.models.appointment import Appointment

class Salon(Base):
    """
    Modelo de Salão.
    
    Attributes:
        id: Identificador único
        name: Nome do salão
        address: Endereço (opcional)
        phone: Telefone de contato
        email: Email de contato
        is_active: Se o salão está ativo
        created_at: Data de criação
        updated_at: Data da última atualização
        professionals: Lista de profissionais vinculados
    """
    __tablename__ = 'salons'
    
    # Colunas
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    slug: Mapped[str] = mapped_column(
        String(100), 
        unique=True, 
        nullable=False, 
        index=True,
        comment="Identificador único para URL pública (ex: salao-beleza-total)"
    )
    allow_professional_selection: Mapped[bool] = mapped_column(
        Boolean, 
        default=True,
        nullable=False,
        comment="Se clientes podem escolher um profissional específico ao agendar"
    )
    min_booking_minutes: Mapped[int] = mapped_column(
        Integer,
        default=60,
        nullable=False,
        comment="Minutos mínimos de antecedência para agendar (60 = 1 hora)"
    )
    max_booking_days: Mapped[int] = mapped_column(
        Integer,
        default=60,
        nullable=False,
        comment="Máximo de dias no futuro para agendar"
    )
    allow_custom_breaks: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Se profissionais podem criar intervalos customizados. "
                "Se FALSE, apenas admin/owner pode gerenciar via WorkSchedule."
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc), 
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Relacionamentos
    professionals: Mapped[list[Professional]] = relationship(
        "Professional", 
        back_populates="salon",
        cascade="all, delete-orphan"  # Se deletar salão, deleta profissionais
    )

    services: Mapped[list[Service]] = relationship(
        "Service",
        back_populates="salon",
        cascade="all, delete-orphan"
    )

    customers: Mapped[list[Customer]] = relationship(
        "Customer",
        back_populates="salon"
    )

    appointments: Mapped[list["Appointment"]] = relationship(
        "Appointment",
        back_populates="salon"
    )
    
    def __repr__(self):
        return f"<Salon(id={self.id}, name='{self.name}', is_active={self.is_active})>"