# ============================================
# app/core/cache.py
# ============================================
"""
Sistema de cache simples para otimização de performance.

Usa cache em memória (pode ser migrado para Redis no futuro).
"""

from functools import wraps
from datetime import datetime, timedelta
from typing import Any, Callable, Optional
import hashlib
import json


# ================================================
# CACHE EM MEMÓRIA SIMPLES
# ================================================

class SimpleCache:
    """
    Cache simples em memória com TTL.
    
    Para produção, considere usar Dragonfly ou Redis.
    """
    
    def __init__(self):
        self._cache = {}
        self._expiry = {}
    
    def set(self, key: str, value: Any, ttl_seconds: int = 3600):
        """
        Armazena valor no cache.
        
        Args:
            key: Chave do cache
            value: Valor a armazenar
            ttl_seconds: Tempo de vida em segundos
        """
        self._cache[key] = value
        self._expiry[key] = datetime.now() + timedelta(seconds=ttl_seconds)
    
    def get(self, key: str) -> Optional[Any]:
        """
        Recupera valor do cache.
        
        Args:
            key: Chave do cache
            
        Returns:
            Valor armazenado ou None
        """
        # Verificar se existe
        if key not in self._cache:
            return None
        
        # Verificar se expirou
        if datetime.now() > self._expiry[key]:
            del self._cache[key]
            del self._expiry[key]
            return None
        
        return self._cache[key]
    
    def delete(self, key: str):
        """Remove valor do cache."""
        if key in self._cache:
            del self._cache[key]
            del self._expiry[key]

    def delete_by_prefix(self, prefix: str):
        """Remove todos os valores do cache que começam com o prefixo."""
        keys_to_delete = [k for k in self._cache.keys() if k.startswith(prefix)]
        for key in keys_to_delete:
            del self._cache[key]
            if key in self._expiry:
                del self._expiry[key]

    def clear(self):
        """Limpa todo o cache."""
        self._cache.clear()
        self._expiry.clear()


# Instância global do cache
cache = SimpleCache()


# ================================================
# DECORATOR PARA CACHE
# ================================================

def cached(ttl_seconds: int = 3600, key_prefix: str = ""):
    """
    Decorator para cachear resultado de função.
    
    Args:
        ttl_seconds: Tempo de vida do cache
        key_prefix: Prefixo para a chave do cache
        
    Example:
        >>> @cached(ttl_seconds=300, key_prefix="salon")
        >>> def get_salon_by_slug(slug: str):
        >>>     # código pesado...
        >>>     return salon
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Gerar chave do cache
            cache_key = _generate_cache_key(
                key_prefix, func.__name__, args, kwargs
            )
            
            # Tentar buscar do cache
            cached_value = cache.get(cache_key)
            if cached_value is not None:
                return cached_value
            
            # Executar função
            result = func(*args, **kwargs)
            
            # Armazenar no cache
            cache.set(cache_key, result, ttl_seconds)
            
            return result
        
        return wrapper
    return decorator


def _generate_cache_key(
    prefix: str,
    func_name: str,
    args: tuple,
    kwargs: dict
) -> str:
    """
    Gera chave única para cache.
    
    Args:
        prefix: Prefixo
        func_name: Nome da função
        args: Argumentos posicionais
        kwargs: Argumentos nomeados
        
    Returns:
        Chave hash única
    """
    # Serializar argumentos
    args_str = json.dumps(args, default=str, sort_keys=True)
    kwargs_str = json.dumps(kwargs, default=str, sort_keys=True)
    
    # Gerar hash
    hash_input = f"{prefix}:{func_name}:{args_str}:{kwargs_str}"
    hash_value = hashlib.md5(hash_input.encode()).hexdigest()
    
    return f"{prefix}:{func_name}:{hash_value}"