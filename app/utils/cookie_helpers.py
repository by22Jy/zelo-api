"""
Helpers para configurar cookies httpOnly de autenticação.
"""

from fastapi.responses import JSONResponse

from app.core.config import settings


def set_auth_cookies(
    response: JSONResponse,
    access_token: str,
    refresh_token: str
) -> None:
    """
    Configura cookies de access_token e refresh_token no response.

    - access_token: path="/", acessível em todas as rotas
    - refresh_token: path="/api/v1/auth", restrito aos endpoints de auth
    """
    cookie_kwargs = {
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": settings.COOKIE_SAMESITE,
    }

    if settings.COOKIE_DOMAIN:
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN

    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
        **cookie_kwargs,
    )

    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path="/api/v1/auth",
        **cookie_kwargs,
    )


def clear_auth_cookies(response: JSONResponse) -> None:
    """
    Remove cookies de autenticação.
    """
    cookie_kwargs = {
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": settings.COOKIE_SAMESITE,
    }

    if settings.COOKIE_DOMAIN:
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN

    response.delete_cookie(key="access_token", path="/", **cookie_kwargs)
    response.delete_cookie(key="refresh_token", path="/api/v1/auth", **cookie_kwargs)
