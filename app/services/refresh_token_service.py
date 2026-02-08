"""
Service para gerenciamento de refresh tokens.
"""

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.refresh_token import RefreshToken
from app.utils.jwt_helpers import create_refresh_token as generate_token, hash_token


class RefreshTokenService:
    """Service para criar, validar e revogar refresh tokens."""

    @staticmethod
    def create_refresh_token(db: Session, professional_id: int, salon_id: int) -> str:
        """
        Gera um novo refresh token, salva o hash no banco e retorna o token raw.

        Args:
            db: Sessão do banco
            professional_id: ID do profissional
            salon_id: ID do salão

        Returns:
            Token raw (para enviar ao cliente via cookie)
        """
        raw_token = generate_token()
        token_hash = hash_token(raw_token)

        refresh_token = RefreshToken(
            token_hash=token_hash,
            professional_id=professional_id,
            salon_id=salon_id,
            expires_at=datetime.now(timezone.utc) + timedelta(
                days=settings.REFRESH_TOKEN_EXPIRE_DAYS
            ),
            is_revoked=False,
        )

        db.add(refresh_token)
        db.commit()

        return raw_token

    @staticmethod
    def validate_refresh_token(db: Session, raw_token: str) -> RefreshToken:
        """
        Valida um refresh token: busca por hash, verifica expiração e revogação.

        Args:
            db: Sessão do banco
            raw_token: Token raw recebido do cookie

        Returns:
            RefreshToken válido

        Raises:
            InvalidTokenException: Se token inválido, expirado ou revogado
        """
        from app.core.exceptions import InvalidTokenException

        token_hash = hash_token(raw_token)

        refresh_token = db.query(RefreshToken).filter(
            RefreshToken.token_hash == token_hash
        ).first()

        if not refresh_token:
            raise InvalidTokenException()

        if refresh_token.is_revoked:
            raise InvalidTokenException()

        if refresh_token.expires_at < datetime.now(timezone.utc):
            raise InvalidTokenException()

        return refresh_token

    @staticmethod
    def revoke_refresh_token(db: Session, raw_token: str) -> None:
        """
        Revoga um refresh token específico.

        Args:
            db: Sessão do banco
            raw_token: Token raw a revogar
        """
        token_hash = hash_token(raw_token)

        refresh_token = db.query(RefreshToken).filter(
            RefreshToken.token_hash == token_hash
        ).first()

        if refresh_token:
            refresh_token.is_revoked = True
            db.commit()

    @staticmethod
    def revoke_all_for_professional(db: Session, professional_id: int) -> None:
        """
        Revoga todos os refresh tokens de um profissional.

        Args:
            db: Sessão do banco
            professional_id: ID do profissional
        """
        db.query(RefreshToken).filter(
            RefreshToken.professional_id == professional_id,
            RefreshToken.is_revoked == False,  # noqa: E712
        ).update({"is_revoked": True})
        db.commit()
