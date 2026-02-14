# ============================================
# app/api/v1/endpoints/health.py
# ============================================
"""
Endpoints de health check e monitoramento.
"""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from datetime import datetime
import logging

from app.core.database import get_db
from app.core.cache import cache
from app.core.rate_limit import limiter

router = APIRouter(prefix="/health", tags=["Health"])

logger = logging.getLogger(__name__)


@router.get(
    "",
    summary="Health check básico",
    description="Verifica se a API está online"
)
@limiter.exempt
def health_check(request: Request):
    """
    Health check básico.

    Retorna 200 se API está respondendo.
    """
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": "Zelo API"
    }


@router.get(
    "/detailed",
    summary="Health check detalhado",
    description="Verifica saúde de todos componentes"
)
@limiter.exempt
def detailed_health_check(request: Request, db: Session = Depends(get_db)):
    """
    Health check detalhado.
    
    Verifica:
    - API está online
    - Banco de dados conectado
    - Cache funcionando
    """
    
    checks = {
        "api": "healthy",
        "database": "unknown",
        "cache": "unknown",
        "timestamp": datetime.now().isoformat()
    }
    
    overall_status = "healthy"
    
    # ================================================
    # VERIFICAR BANCO DE DADOS
    # ================================================
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "healthy"
        logger.debug("Database health check: OK")
    except Exception as e:
        checks["database"] = "unhealthy"
        checks["database_error"] = str(e)
        overall_status = "unhealthy"
        logger.error(f"Database health check: FAILED - {e}")
    
    # ================================================
    # VERIFICAR CACHE
    # ================================================
    try:
        # Testar escrita e leitura
        test_key = "health_check_test"
        test_value = "ok"
        
        cache.set(test_key, test_value, ttl_seconds=10)
        retrieved = cache.get(test_key)
        
        if retrieved == test_value:
            checks["cache"] = "healthy"
            logger.debug("Cache health check: OK")
        else:
            checks["cache"] = "degraded"
            overall_status = "degraded"
            logger.warning("Cache health check: DEGRADED")
        
        cache.delete(test_key)
        
    except Exception as e:
        checks["cache"] = "unhealthy"
        checks["cache_error"] = str(e)
        overall_status = "degraded"  # Cache não é crítico
        logger.error(f"Cache health check: FAILED - {e}")
    
    # ================================================
    # RETORNAR RESULTADO
    # ================================================
    
    checks["overall_status"] = overall_status
    
    # Status code baseado na saúde
    status_code = status.HTTP_200_OK
    if overall_status == "degraded":
        status_code = status.HTTP_200_OK  # Ainda funcional
    elif overall_status == "unhealthy":
        status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    
    return checks, status_code