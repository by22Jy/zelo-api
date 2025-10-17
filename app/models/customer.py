# app/models/customer.py

from __future__ import annotations
from datetime import date, datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import Date, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.salon import Salon
    from app.models.professional import Professional
    from app.models.appointment import Appointment    


class Customer(Base):
    """
    Modelo de Cliente.
    
    Representa um cliente do salão. Pode ser cadastrado pelo próprio cliente
    através de link público ou por um profissional do salão.
    
    Attributes:
        id: Identificador único
        name: Nome completo do cliente
        phone: Telefone/WhatsApp (único por salão)
        email: Email opcional
        birth_date: Data de nascimento opcional
        is_active: Se o cliente está ativo
        salon_id: ID do salão ao qual pertence
        created_by_professional_id: ID do profissional que cadastrou (NULL se auto-cadastro)
        created_at: Data de criação
        updated_at: Data da última atualização
        salon: Objeto Salon relacionado
        created_by_professional: Profissional que cadastrou (se aplicável)
    """
    __tablename__ = 'customers'
    
    # Colunas principais
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    birth_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc), 
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Foreign Keys
    salon_id: Mapped[int] = mapped_column(ForeignKey('salons.id'), nullable=False)
    created_by_professional_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey('professionals.id'), 
        nullable=True
    )

    # Relacionamentos
    salon: Mapped["Salon"] = relationship("Salon", back_populates="customers")
    created_by_professional: Mapped[Optional["Professional"]] = relationship(
        "Professional", 
        back_populates="created_customers"
    )
    appointments: Mapped[list["Appointment"]] = relationship(
        "Appointment",
        back_populates="customer"
    )

    # Constraints
    __table_args__ = (
        UniqueConstraint('phone', 'salon_id', name='unique_phone_per_salon'),
    )

    def __repr__(self) -> str:
        return (
            f"<Customer(id={self.id}, name='{self.name}', "
            f"phone='{self.phone}', salon_id={self.salon_id})>"
        )