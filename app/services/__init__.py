# ============================================
# app/services/__init__.py
# ============================================
"""
Centraliza imports dos services.

Uso:
    from app.services import SalonService, ProfessionalService, AuthService, ProfessionalBreakService
"""

from app.services.salon_service import SalonService
from app.services.professional_service import ProfessionalService
from app.services.auth_service import AuthService
from app.services.professional_break_service import ProfessionalBreakService

__all__ = ["SalonService", "ProfessionalService", "AuthService", "ProfessionalBreakService"]