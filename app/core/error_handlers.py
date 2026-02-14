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

from slowapi.errors import RateLimitExceeded

from app.core.exceptions import SalonAPIException

logger = logging.getLogger(__name__)


def _inject_rate_limit_headers(request: Request, response: JSONResponse) -> JSONResponse:
    """
    Injeta headers X-RateLimit-* na resposta se disponíveis.

    Quando um endpoint com rate limit lança exceção, o decorator do slowapi
    não consegue injetar os headers. Esta função faz isso manualmente
    usando os dados armazenados no request.state pelo slowapi.
    """
    view_rate_limit = getattr(request.state, "view_rate_limit", None)
    if view_rate_limit is not None:
        try:
            request.app.state.limiter._inject_headers(response, view_rate_limit)
        except Exception:
            pass
    return response


async def rate_limit_exceeded_handler(
    request: Request,
    exc: RateLimitExceeded
) -> JSONResponse:
    """
    Handler para erro de rate limit excedido (429).
    """
    logger.warning(
        f"RateLimitExceeded: {exc.detail} | "
        f"Path: {request.url.path} | "
        f"Method: {request.method}"
    )

    response = JSONResponse(
        status_code=429,
        content={
            "error": "RateLimitExceeded",
            "detail": f"Limite de requisições excedido: {exc.detail}",
            "status_code": 429
        }
    )
    return _inject_rate_limit_headers(request, response)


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
    
    response = JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.__class__.__name__,
            "detail": exc.detail,
            "status_code": exc.status_code
        }
    )
    return _inject_rate_limit_headers(request, response)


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
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "detail": errors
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