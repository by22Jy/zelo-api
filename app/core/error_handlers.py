# ============================================
# app/core/error_handlers.py
# ============================================
"""
Handlers customizados para tratamento de erros.

Centraliza o tratamento de exceções para retornar
respostas consistentes e amigáveis ao usuário.
"""

from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError, OperationalError
import logging

from app.core.exceptions import SalonAPIException

logger = logging.getLogger(__name__)


async def salon_api_exception_handler(
    request: Request,
    exc: SalonAPIException
) -> JSONResponse:
    """
    Handler para exceções customizadas da API.
    
    Args:
        request: Request do FastAPI
        exc: Exceção lançada
        
    Returns:
        JSONResponse com erro formatado
    """
    logger.warning(
        f"SalonAPIException: {exc.detail} | "
        f"Path: {request.url.path} | "
        f"Method: {request.method}"
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.__class__.__name__,
            "message": exc.detail,
            "status_code": exc.status_code
        }
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
) -> JSONResponse:
    """
    Handler para erros de validação Pydantic.
    
    Formata erros de validação de forma mais amigável.
    """
    errors = []
    for error in exc.errors():
        field = " -> ".join(str(loc) for loc in error["loc"])
        message = error["msg"]
        errors.append({
            "field": field,
            "message": message,
            "type": error["type"]
        })
    
    logger.warning(
        f"ValidationError: {len(errors)} errors | "
        f"Path: {request.url.path}"
    )
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "ValidationError",
            "message": "Dados inválidos na requisição",
            "details": errors
        }
    )


async def integrity_error_handler(
    request: Request,
    exc: IntegrityError
) -> JSONResponse:
    """
    Handler para erros de integridade do banco (unique constraints, etc).
    """
    logger.error(
        f"IntegrityError: {str(exc.orig)} | "
        f"Path: {request.url.path}",
        exc_info=True
    )
    
    # Detectar tipo de violação
    error_message = str(exc.orig).lower()
    
    if "unique constraint" in error_message or "duplicate" in error_message:
        if "phone" in error_message:
            detail = "Este telefone já está cadastrado neste salão"
        elif "email" in error_message:
            detail = "Este email já está em uso"
        elif "slug" in error_message:
            detail = "Este identificador já está em uso"
        else:
            detail = "Registro duplicado. Esta informação já existe no sistema"
    elif "foreign key" in error_message:
        detail = "Referência inválida. Verifique se os IDs fornecidos existem"
    else:
        detail = "Erro de integridade de dados"
    
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "error": "IntegrityError",
            "message": detail
        }
    )


async def operational_error_handler(
    request: Request,
    exc: OperationalError
) -> JSONResponse:
    """
    Handler para erros operacionais do banco (conexão, timeout, etc).
    """
    logger.error(
        f"OperationalError: {str(exc.orig)} | "
        f"Path: {request.url.path}",
        exc_info=True
    )
    
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "error": "DatabaseError",
            "message": "Erro temporário no banco de dados. Tente novamente em alguns instantes."
        }
    )


async def generic_exception_handler(
    request: Request,
    exc: Exception
) -> JSONResponse:
    """
    Handler genérico para exceções não tratadas.
    
    Evita expor detalhes internos ao cliente.
    """
    logger.error(
        f"Unhandled exception: {type(exc).__name__} - {str(exc)} | "
        f"Path: {request.url.path}",
        exc_info=True
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "InternalServerError",
            "message": "Erro interno do servidor. Nossa equipe foi notificada."
        }
    )