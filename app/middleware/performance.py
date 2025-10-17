# ============================================
# app/middleware/performance.py
# ============================================
"""
Middleware para monitorar performance das requisições.
"""

import time
import logging
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class PerformanceMiddleware(BaseHTTPMiddleware):
    """
    Middleware que registra tempo de execução das requisições.
    """
    
    async def dispatch(self, request: Request, call_next):
        # Timestamp inicial
        start_time = time.time()
        
        # Processar requisição
        response = await call_next(request)
        
        # Calcular tempo decorrido
        elapsed_time = time.time() - start_time
        
        # Log de performance
        log_message = (
            f"{request.method} {request.url.path} | "
            f"Status: {response.status_code} | "
            f"Time: {elapsed_time:.3f}s"
        )
        
        # Log com nível baseado no tempo
        if elapsed_time > 2.0:
            logger.warning(f"⚠️  SLOW REQUEST | {log_message}")
        elif elapsed_time > 1.0:
            logger.info(f"⏱️  {log_message}")
        else:
            logger.debug(f"✓ {log_message}")
        
        # Adicionar header com tempo de resposta
        response.headers["X-Process-Time"] = f"{elapsed_time:.3f}"
        
        return response