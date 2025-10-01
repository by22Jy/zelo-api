# ============================================
# app/models/salon.py
# ============================================
"""
Modelo Salon - Representa um salão de beleza.

Relacionamentos:
- Um salão tem vários profissionais (1:N)
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.models.base import Base  # ← Importa Base centralizada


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
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    address = Column(String(255), nullable=True)
    phone = Column(String(20), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc), 
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Relacionamentos
    professionals = relationship(
        "Professional", 
        back_populates="salon",
        cascade="all, delete-orphan"  # Se deletar salão, deleta profissionais
    )
    
    def __repr__(self):
        return f"<Salon(id={self.id}, name='{self.name}', is_active={self.is_active})>"