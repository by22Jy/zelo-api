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
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy import Enum as SQLEnum  # ← Alias para evitar confusão
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
import enum

from app.models.base import Base  # ← Importa Base centralizada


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
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(100), index=True, nullable=False)  # Não é unique!
    name = Column(String(100), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(
        SQLEnum(ProfessionalRole), 
        default=ProfessionalRole.PROFESSIONAL, 
        nullable=False
    )
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc), 
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Foreign Keys
    salon_id = Column(Integer, ForeignKey('salons.id'), nullable=False)
    
    # Relacionamentos
    salon = relationship("Salon", back_populates="professionals")
    
    # Constraints
    __table_args__ = (
        UniqueConstraint('email', 'salon_id', name='unique_email_per_salon'),
    )
    
    def __repr__(self):
        return (
            f"<Professional(id={self.id}, email='{self.email}', "
            f"role={self.role.value}, salon_id={self.salon_id})>"
        )
