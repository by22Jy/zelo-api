"""
Router principal da API v1.

Agrega todos os endpoints dos módulos.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, professionals, salons

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(professionals.router)
api_router.include_router(salons.router)
