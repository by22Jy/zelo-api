# app/schemas/__init__.py
"""
Centraliza imports dos schemas.

Uso:
    from app.schemas import SalonCreate, ProfessionalCreate, LoginRequest
"""

from app.schemas.salon import (
    SalonBase,
    SalonCreate,
    SalonUpdate,
    SalonResponse,
    SalonSimple,
    SalonWithProfessionals
)

from app.schemas.professional import (
    ProfessionalBase,
    ProfessionalCreate,
    ProfessionalUpdate,
    ProfessionalResponse,
    ProfessionalSimple,
    ProfessionalWithSalon,
    ProfessionalChangePassword
)

from app.schemas.customer import (
    CustomerBase,
    CustomerCreate,
    CustomerUpdate,
    CustomerResponse,
    CustomerSimple,
    CustomerWithRelationships
)

from app.schemas.professional_break import (
    ProfessionalBreakBase,
    RecurringBreakCreate,
    PonctualBreakCreate,
    ProfessionalBreakCreate,
    ProfessionalBreakUpdate,
    ProfessionalBreakResponse,
    ProfessionalBreakListResponse,
)

from app.schemas.auth import (
    RegisterRequest,
    RegisterResponse,
    LoginRequest,
    LoginResponse,
    MultipleSalonsResponse,
    SelectSalonRequest,
    TokenResponse,
    TokenData,
    RefreshTokenRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest
)

__all__ = [
    # Salon
    "SalonBase", "SalonCreate", "SalonUpdate", "SalonResponse",
    "SalonSimple", "SalonWithProfessionals",
    # Professional
    "ProfessionalBase", "ProfessionalCreate", "ProfessionalUpdate",
    "ProfessionalResponse", "ProfessionalSimple", "ProfessionalWithSalon",
    "ProfessionalChangePassword",
    # ProfessionalBreak
    "ProfessionalBreakBase", "RecurringBreakCreate", "PonctualBreakCreate",
    "ProfessionalBreakCreate", "ProfessionalBreakUpdate",
    "ProfessionalBreakResponse", "ProfessionalBreakListResponse",
    # Customer
    "CustomerBase", "CustomerCreate", "CustomerUpdate",
    "CustomerResponse", "CustomerSimple", "CustomerWithRelationships",
    # Auth
    "RegisterRequest", "RegisterResponse", "LoginRequest", "LoginResponse",
    "MultipleSalonsResponse", "SelectSalonRequest", "TokenResponse",
    "TokenData", "RefreshTokenRequest", "ForgotPasswordRequest", "ResetPasswordRequest"
]

# Resolver forward references após todas as importações
ProfessionalWithSalon.model_rebuild()
SalonWithProfessionals.model_rebuild()
CustomerWithRelationships.model_rebuild()