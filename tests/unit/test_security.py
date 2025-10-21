# tests/test_security.py
import pytest
from app.core.security import hash_password, verify_password

def test_hash_password():
    """Testa se hash gera string válida"""
    password = "minhaSenha123"
    hashed = hash_password(password)
    
    assert isinstance(hashed, str)
    assert hashed.startswith('$2b$')
    assert len(hashed) == 60

def test_verify_password_correct():
    """Testa verificação com senha correta"""
    password = "minhaSenha123"
    hashed = hash_password(password)
    
    assert verify_password(password, hashed) is True

def test_verify_password_incorrect():
    """Testa verificação com senha incorreta"""
    password = "minhaSenha123"
    hashed = hash_password(password)
    
    assert verify_password("senhaErrada", hashed) is False

def test_different_hashes():
    """Testa se mesma senha gera hashes diferentes (salt)"""
    password = "minhaSenha123"
    hash1 = hash_password(password)
    hash2 = hash_password(password)
    
    assert hash1 != hash2  # Hashes devem ser diferentes
    assert verify_password(password, hash1)  # Mas ambos devem validar
    assert verify_password(password, hash2)