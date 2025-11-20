# ============================================
# app/models/professional.py
# ============================================
"""
Modelo Professional - Representa um profissional de salão.

IMPORTANTE: Um profissional pode trabalhar em vários salões.
- Email não é unique globalmente
- Email + salon_id juntos são unique (um email por salão)

Relacionamentos:
- Um profissional pertence a um salão (N:1)
- Um profissional pode prestar vários serviços (N:N via professional_services)
"""

from __future__ import annotations  # Para permitir tipos auto-referenciados

from typing import TYPE_CHECKING
from sqlalchemy import Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy import Enum as SQLEnum  # ← Alias para evitar confusão
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime, timezone
import enum

from app.models.base import Base

# Importação condicional: apenas para type checking, não em runtime
if TYPE_CHECKING:
    from app.models.salon import Salon
    from app.models.customer import Customer
    from app.models.professional_service import ProfessionalService
    from app.models.work_schedule import WorkSchedule
    from app.models.appointment import Appointment
    from app.models.professional_break import ProfessionalBreak


class ProfessionalRole(str, enum.Enum):
    """
    Papéis (roles) que um profissional pode ter no salão.
    
    - OWNER: Dono do salão (todas as permissões)
    - ADMIN: Administrador (maioria das permissões)
    - PROFESSIONAL: Profissional comum (permissões limitadas)
    """
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    PROFESSIONAL = "PROFESSIONAL"


class Professional(Base):
    """
    Modelo de Profissional.
    
    Um profissional pode ter múltiplos vínculos (trabalhar em vários salões).
    Cada vínculo é um registro separado com o mesmo email.
    
    Attributes:
        id: Identificador único do vínculo
        email: Email do profissional (pode repetir em salões diferentes)
        name: Nome completo
        password_hash: Senha criptografada (bcrypt)
        role: Papel no salão (OWNER, ADMIN, PROFESSIONAL)
        is_active: Se o profissional está ativo neste salão
        created_at: Data de criação do vínculo
        updated_at: Data da última atualização
        salon_id: ID do salão ao qual pertence
        salon: Objeto Salon relacionado
    """
    __tablename__ = 'professionals'
    
    # Colunas
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(100), index=True, nullable=False)  # Não é unique!
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[ProfessionalRole] = mapped_column(
        SQLEnum(ProfessionalRole), 
        default=ProfessionalRole.PROFESSIONAL, 
        nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc), 
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Foreign Keys
    salon_id: Mapped[int] = mapped_column(Integer, ForeignKey('salons.id'), nullable=False)
    
    # Relacionamentos
    salon: Mapped[Salon] = relationship("Salon", back_populates="professionals")

    professional_services: Mapped[list[ProfessionalService]] = relationship(
        "ProfessionalService",
        back_populates="professional",
        cascade="all, delete-orphan"
    )    

    created_customers: Mapped[list[Customer]] = relationship(
        "Customer",
        back_populates="created_by_professional"
    )

    work_schedules: Mapped[list[WorkSchedule]] = relationship(
        "WorkSchedule",
        back_populates="professional",
        cascade="all, delete-orphan"
    )

    appointments: Mapped[list["Appointment"]] = relationship(
        "Appointment",
        foreign_keys="[Appointment.professional_id]",
        back_populates="professional"
    )

    custom_breaks: Mapped[list["ProfessionalBreak"]] = relationship(
        "ProfessionalBreak",
        back_populates="professional",
        cascade="all, delete-orphan"
    )

    # Constraints
    __table_args__ = (
        UniqueConstraint('email', 'salon_id', name='unique_email_per_salon'),
    )
    
    def __repr__(self):
        return (
            f"<Professional(id={self.id}, email='{self.email}', "
            f"role={self.role.value}, salon_id={self.salon_id})>"
        )