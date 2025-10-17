# ============================================
# app/core/logging_config.py
# ============================================
"""
Configuração de logging estruturado.

Define formato consistente e níveis de log para toda aplicação.
"""

import logging
import sys


# ================================================
# FORMATTER CUSTOMIZADO
# ================================================

class CustomFormatter(logging.Formatter):
    """
    Formatter customizado com cores e formato estruturado.
    """
    
    # Cores ANSI
    COLORS = {
        'DEBUG': '\033[36m',     # Cyan
        'INFO': '\033[32m',      # Green
        'WARNING': '\033[33m',   # Yellow
        'ERROR': '\033[31m',     # Red
        'CRITICAL': '\033[35m',  # Magenta
        'RESET': '\033[0m'       # Reset
    }
    
    def format(self, record):
        # Adicionar cor ao nível
        levelname = record.levelname
        if levelname in self.COLORS:
            record.levelname = f"{self.COLORS[levelname]}{levelname}{self.COLORS['RESET']}"
        
        # Formato: [TIMESTAMP] [LEVEL] [MODULE] Message
        log_format = (
            "[%(asctime)s] "
            "[%(levelname)s] "
            "[%(name)s:%(lineno)d] "
            "%(message)s"
        )
        
        formatter = logging.Formatter(log_format, datefmt="%Y-%m-%d %H:%M:%S")
        return formatter.format(record)


# ================================================
# CONFIGURAÇÃO DO LOGGING
# ================================================

def setup_logging(log_level: str = "INFO"):
    """
    Configura logging da aplicação.
    
    Args:
        log_level: Nível de log (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    # Converter string para nível
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Configurar logger raiz
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    
    # Remover handlers existentes
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Handler para console
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(CustomFormatter())
    root_logger.addHandler(console_handler)
    
    # Handler para arquivo (opcional)
    # file_handler = logging.FileHandler('logs/app.log')
    # file_handler.setLevel(logging.WARNING)
    # file_handler.setFormatter(CustomFormatter())
    # root_logger.addHandler(file_handler)
    
    # Silenciar loggers muito verbosos
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    
    logging.info("✓ Logging configurado com sucesso")


# ================================================
# LOGGER HELPER
# ================================================

def get_logger(name: str) -> logging.Logger:
    """
    Obtém logger configurado para um módulo.
    
    Args:
        name: Nome do módulo (geralmente __name__)
        
    Returns:
        Logger configurado
        
    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("Mensagem de log")
    """
    return logging.getLogger(name)