"""
Configurações da aplicação.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Configurações da aplicação.
    
    Lê variáveis de ambiente automaticamente.
    """
    
    # ============================================
    # DATABASE
    # ============================================
    DATABASE_URL: str
    
    # ============================================
    # SECURITY
    # ============================================
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_DOMAIN: str = ""
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    
    # ============================================
    # CORS
    # ============================================
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        """Converte CORS_ORIGINS (separado por vírgula) em lista."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    # ============================================
    # ENVIRONMENT
    # ============================================
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    
    # ============================================
    # API
    # ============================================
    API_V1_PREFIX: str = "/api/v1"
    PROJECT_NAME: str = "Sistema de Salão API"
    VERSION: str = "1.0.0"    
    
    # ============================================
    # LOGGING
    # ============================================
    LOG_LEVEL: str = "INFO"  # ← IMPORTANTE: Anotação de tipo!
    
    # ============================================
    # REDIS / CACHE
    # ============================================
    REDIS_URL: str = ""
    CACHE_TTL_SECONDS: int = 300
    
    # ============================================
    # PERFORMANCE
    # ============================================
    SLOW_REQUEST_THRESHOLD: float = 1.0

    # ============================================
    # RATE LIMITING
    # ============================================
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_LOGIN: str = "5/minute"
    RATE_LIMIT_PUBLIC: str = "30/minute"
    RATE_LIMIT_AUTHENTICATED: str = "100/minute"
    RATE_LIMIT_STORAGE_URI: str = ""

    def model_post_init(self, __context: object) -> None:
        if not self.RATE_LIMIT_STORAGE_URI:
            if self.REDIS_URL:
                # Usa Redis DB 1 (diferente do cache em DB 0)
                base = self.REDIS_URL.rsplit("/", 1)[0]
                object.__setattr__(self, "RATE_LIMIT_STORAGE_URI", f"{base}/1")
            else:
                object.__setattr__(self, "RATE_LIMIT_STORAGE_URI", "memory://")

    # ============================================
    # FEATURE FLAGS
    # ============================================
    USE_CUSTOM_BREAKS: bool = True

    # ============================================
    # CONFIGURAÇÃO DO PYDANTIC
    # ============================================
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"  # Ignora variáveis extras no .env
    )


# Instância global das configurações
settings = Settings()