# ============================================
# app/core/security.py - NOVO ARQUIVO
# ============================================
"""
Funções de segurança: hash de senha e verificação.

Usa bcrypt diretamente (sem passlib) para evitar problemas
de compatibilidade com Python 3.13+
"""

import bcrypt


def hash_password(password: str) -> str:
    """
    Gera hash bcrypt de uma senha.
    
    Args:
        password: Senha em texto puro
    
    Returns:
        Hash da senha em formato string
    
    Example:
        >>> hashed = hash_password("minhaSenha123")
        >>> print(hashed)
        '$2b$12$KIXxLVxz7...'
    """
    # Converter senha para bytes
    password_bytes = password.encode('utf-8')
    
    # Gerar salt e hash
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    
    # Retornar como string
    return hashed.decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifica se uma senha corresponde ao hash.
    
    Args:
        plain_password: Senha em texto puro
        hashed_password: Hash armazenado no banco
    
    Returns:
        True se a senha está correta, False caso contrário
    
    Example:
        >>> hashed = hash_password("minhaSenha123")
        >>> verify_password("minhaSenha123", hashed)
        True
        >>> verify_password("senhaErrada", hashed)
        False
    """
    # Converter para bytes
    password_bytes = plain_password.encode('utf-8')
    hashed_bytes = hashed_password.encode('utf-8')
    
    # Verificar
    return bcrypt.checkpw(password_bytes, hashed_bytes)