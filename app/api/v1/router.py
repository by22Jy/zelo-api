"""
Router principal da API v1.

Agrega todos os endpoints dos módulos.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    health,
    auth,
    customers,
    professionals,
    salons,
    services,
    work_schedules,
    public_booking,
    appointments,
    professional_breaks,
    dashboard,
)

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(professionals.router)
api_router.include_router(salons.router)
api_router.include_router(services.router)
api_router.include_router(customers.router)
api_router.include_router(work_schedules.router)
api_router.include_router(public_booking.router)
api_router.include_router(appointments.router)
api_router.include_router(professional_breaks.router)
api_router.include_router(dashboard.router)