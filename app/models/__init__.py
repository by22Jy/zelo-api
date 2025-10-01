# ============================================
# app/models/__init__.py
# ============================================
"""
Centraliza imports dos modelos para facilitar uso.

Uso:
    from app.models import Salon, Professional, ProfessionalRole
"""

from app.models.base import Base
from app.models.salon import Salon
from app.models.professional import Professional, ProfessionalRole

__all__ = ["Base", "Salon", "Professional", "ProfessionalRole"]