# ============================================
# app/main.py
# ============================================
"""
Ponto de entrada da aplicação FastAPI.
"""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError, OperationalError
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.core.config import settings
from app.api.v1.router import api_router

from app.core.error_handlers import (
    rate_limit_exceeded_handler,
    salon_api_exception_handler,
    validation_exception_handler,
    integrity_error_handler,
    operational_error_handler,
    generic_exception_handler
)
from app.core.rate_limit import limiter
from app.middleware.performance import PerformanceMiddleware
from app.core.exceptions import SalonAPIException
from app.core.logging_config import setup_logging

# Configurar logging
setup_logging(settings.LOG_LEVEL)

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Código executado ANTES da aplicação iniciar (startup)
    logger.info("🚀 Aplicação iniciando...")
    logger.info("✓ Lógica de conexão com banco de dados aqui")
    logger.info("✓ Rotas serão registradas automaticamente pelo FastAPI")
    
    yield  # <-- A aplicação fica ativa a partir deste ponto
    
    # Código executado DEPOIS da aplicação finalizar (shutdown)
    logger.info("👋 Aplicação encerrando...")
    logger.info("✓ Lógica de desconexão do banco de dados aqui")

# Criar tabelas (em produção, use Alembic)
# Base.metadata.create_all(bind=engine)

# Criar aplicação FastAPI
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    lifespan=lifespan,
    debug=settings.DEBUG,
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc"
)

# ================================================
# RATE LIMITING
# ================================================
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# ================================================
# REGISTRAR EXCEPTION HANDLERS
# ================================================

# Exceções customizadas da API
app.add_exception_handler(SalonAPIException, salon_api_exception_handler)

# Erros de validação Pydantic
app.add_exception_handler(RequestValidationError, validation_exception_handler)

# Erros de banco de dados
app.add_exception_handler(IntegrityError, integrity_error_handler)
app.add_exception_handler(OperationalError, operational_error_handler)

# Handler genérico (último recurso)
app.add_exception_handler(Exception, generic_exception_handler)

# ================================================
# REGISTRAR MIDDLEWARES
# ================================================

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],  # Em produção, especifique os domínios permitidos
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configurar middleware de rate limiting
app.add_middleware(SlowAPIMiddleware)

# Configurar middleware de monitoramento de performance
app.add_middleware(PerformanceMiddleware)

# Incluir router da API v1
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/")
@limiter.exempt
def root():
    """Endpoint raiz - informações da API"""
    return {
        "message": "Sistema de Gerenciamento de Salão - API",
        "version": settings.VERSION,
        "docs": "/docs",
        "redoc": "/redoc"
    }


@app.get("/health")
@limiter.exempt
def health_check():
    """Health check - útil para monitoramento"""
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT
    }
