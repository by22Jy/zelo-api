"""
Funções auxiliares para JWT.
"""

from jose import jwt
from datetime import datetime, timedelta, timezone

from app.core.config import settings


def create_access_token(data: dict) -> str:
    """
    Cria token JWT.
    
    Args:
        data: Dados a incluir no token (sub, email, salon_id, role)
        
    Returns:
        Token JWT
    """
    to_encode = data.copy()
    
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    to_encode.update({"exp": expire})
    
    encoded_jwt = jwt.encode(
        to_encode, 
        settings.SECRET_KEY, 
        algorithm=settings.ALGORITHM
    )
    
    return encoded_jwt