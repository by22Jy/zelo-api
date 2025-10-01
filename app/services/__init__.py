# ============================================
# app/services/__init__.py
# ============================================
"""
Centraliza imports dos services.

Uso:
    from app.services import SalonService, ProfessionalService, AuthService
"""

from app.services.salon_service import SalonService
from app.services.professional_service import ProfessionalService
from app.services.auth_service import AuthService

__all__ = ["SalonService", "ProfessionalService", "AuthService"]