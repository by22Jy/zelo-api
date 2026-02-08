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
from app.models.professional_break import ProfessionalBreak, BreakType
from app.models.service import Service
from app.models.professional_service import ProfessionalService
from app.models.customer import Customer
from app.models.work_schedule import WorkSchedule
from app.models.appointment import Appointment, AppointmentStatus
from app.models.refresh_token import RefreshToken

__all__ = [
    "Base",
    "Salon",
    "Professional",
    "ProfessionalRole",
    "ProfessionalBreak",
    "BreakType",
    "Service",
    "ProfessionalService",
    "Customer",
    "WorkSchedule",
    "Appointment",
    "AppointmentStatus",
    "RefreshToken"
]