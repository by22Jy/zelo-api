# ============================================
# app/core/cache.py
# ============================================
"""
Sistema de cache com suporte a Redis e fallback em memória.

Usa REDIS_URL para decidir o backend:
- Vazio → InMemoryCache (dev/testes)
- Preenchido → RedisCache (produção)
"""

from abc import ABC, abstractmethod
from functools import wraps
from datetime import datetime, timedelta
from typing import Any, Callable, Optional
import hashlib
import json
import logging
import pickle

logger = logging.getLogger(__name__)


# ================================================
# INTERFACE
# ================================================

class CacheInterface(ABC):
    """Interface abstrata para cache."""

    @abstractmethod
    def get(self, key: str) -> Optional[Any]:
        ...

    @abstractmethod
    def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        ...

    @abstractmethod
    def delete(self, key: str) -> None:
        ...

    @abstractmethod
    def delete_by_prefix(self, prefix: str) -> None:
        ...

    @abstractmethod
    def clear(self) -> None:
        ...


# ================================================
# IMPLEMENTAÇÃO EM MEMÓRIA
# ================================================

class InMemoryCache(CacheInterface):
    """Cache em memória com TTL. Útil para dev e testes."""

    def __init__(self):
        self._cache: dict[str, Any] = {}
        self._expiry: dict[str, datetime] = {}

    def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        self._cache[key] = value
        self._expiry[key] = datetime.now() + timedelta(seconds=ttl_seconds)

    def get(self, key: str) -> Optional[Any]:
        if key not in self._cache:
            return None
        if datetime.now() > self._expiry[key]:
            del self._cache[key]
            del self._expiry[key]
            return None
        return self._cache[key]

    def delete(self, key: str) -> None:
        if key in self._cache:
            del self._cache[key]
            del self._expiry[key]

    def delete_by_prefix(self, prefix: str) -> None:
        keys_to_delete = [k for k in self._cache.keys() if k.startswith(prefix)]
        for key in keys_to_delete:
            del self._cache[key]
            if key in self._expiry:
                del self._expiry[key]

    def clear(self) -> None:
        self._cache.clear()
        self._expiry.clear()


# ================================================
# IMPLEMENTAÇÃO REDIS
# ================================================

class RedisCache(CacheInterface):
    """Cache usando Redis. Para produção com múltiplos workers."""

    def __init__(self, redis_url: str):
        import redis
        self._client = redis.from_url(redis_url, decode_responses=False)
        logger.info("RedisCache inicializado com %s", redis_url.split("@")[-1])

    def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        self._client.setex(key, ttl_seconds, pickle.dumps(value))

    def get(self, key: str) -> Optional[Any]:
        data = self._client.get(key)
        if data is None:
            return None
        return pickle.loads(data)

    def delete(self, key: str) -> None:
        self._client.delete(key)

    def delete_by_prefix(self, prefix: str) -> None:
        cursor = 0
        while True:
            cursor, keys = self._client.scan(cursor=cursor, match=f"{prefix}*", count=100)
            if keys:
                self._client.delete(*keys)
            if cursor == 0:
                break

    def clear(self) -> None:
        self._client.flushdb()


# ================================================
# FACTORY
# ================================================

def _create_cache() -> CacheInterface:
    """Cria a instância de cache baseado na configuração."""
    from app.core.config import settings

    if settings.REDIS_URL:
        try:
            redis_cache = RedisCache(settings.REDIS_URL)
            redis_cache._client.ping()
            logger.info("Cache usando Redis")
            return redis_cache
        except Exception as e:
            logger.warning("Falha ao conectar ao Redis, usando cache em memória: %s", e)
            return InMemoryCache()
    else:
        logger.info("REDIS_URL não configurado, usando cache em memória")
        return InMemoryCache()


# Instância global do cache
cache: CacheInterface = _create_cache()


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
            cache_key = _generate_cache_key(
                key_prefix, func.__name__, args, kwargs
            )

            cached_value = cache.get(cache_key)
            if cached_value is not None:
                return cached_value

            result = func(*args, **kwargs)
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
    """Gera chave única para cache."""
    args_str = json.dumps(args, default=str, sort_keys=True)
    kwargs_str = json.dumps(kwargs, default=str, sort_keys=True)

    hash_input = f"{prefix}:{func_name}:{args_str}:{kwargs_str}"
    hash_value = hashlib.md5(hash_input.encode()).hexdigest()

    return f"{prefix}:{func_name}:{hash_value}"
