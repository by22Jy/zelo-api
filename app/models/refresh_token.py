"""
Modelo RefreshToken - Armazena refresh tokens revogáveis.

Relacionamentos:
- Um refresh token pertence a um profissional (N:1)
"""

from sqlalchemy import Integer, String, Boolean, DateTime, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime, timezone

from app.models.base import Base


class RefreshToken(Base):
    """
    Modelo de Refresh Token.

    Armazena o hash SHA-256 do token (nunca o token raw).
    Permite revogação individual ou em massa por profissional.

    Attributes:
        id: Identificador único
        token_hash: SHA-256 do token (indexado para busca rápida)
        professional_id: ID do profissional dono do token
        salon_id: ID do salão associado à sessão
        expires_at: Data de expiração
        is_revoked: Se o token foi revogado
        created_at: Data de criação
    """
    __tablename__ = 'refresh_tokens'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    professional_id: Mapped[int] = mapped_column(
        Integer, ForeignKey('professionals.id'), nullable=False
    )
    salon_id: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        Index('ix_refresh_tokens_token_hash', 'token_hash'),
        Index('ix_refresh_tokens_professional_id', 'professional_id'),
    )
