# app/core/config.py
"""
Configurações da aplicação usando Pydantic Settings.

Carrega variáveis de ambiente do arquivo .env automaticamente.
"""

from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    """
    Configurações da aplicação.
    
    As variáveis são carregadas automaticamente do arquivo .env
    ou das variáveis de ambiente do sistema.
    """
    
    # Database
    DATABASE_URL: str
    
    # Security
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Environment
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    
    # API
    API_V1_PREFIX: str = "/api/v1"
    PROJECT_NAME: str = "Sistema de Salão API"
    VERSION: str = "1.0.0"

    # Logging
    LOG_LEVEL = "DEBUG" if DEBUG else "INFO"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Instância global das configurações
settings = Settings()