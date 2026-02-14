"""
Configuração do rate limiter.

Usa slowapi (wrapper do limits para FastAPI/Starlette).
Identificação por IP via get_remote_address.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.responses import Response

from app.core.config import settings


class SafeLimiter(Limiter):
    """Limiter que injeta headers apenas quando o response é um Response."""

    def _inject_headers(self, response, current_limit):
        if not isinstance(response, Response):
            return response
        return super()._inject_headers(response, current_limit)


limiter = SafeLimiter(
    key_func=get_remote_address,
    enabled=settings.RATE_LIMIT_ENABLED,
    storage_uri=settings.RATE_LIMIT_STORAGE_URI,
    headers_enabled=True,
)
