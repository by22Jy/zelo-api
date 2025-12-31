# ============================================
# app/schemas/dashboard.py
# ============================================
"""
Schemas Pydantic para o Dashboard.

Contém todos os schemas de resposta para métricas e indicadores
do dashboard administrativo.
"""

from pydantic import BaseModel, Field, ConfigDict
from decimal import Decimal
from typing import Optional
from datetime import date


# ============================================
# SCHEMAS DE MÉTRICAS POR PROFISSIONAL
# ============================================

class ProfessionalRevenue(BaseModel):
    """Receita por profissional."""
    professional_id: int
    professional_name: str
    total_revenue: Decimal
    total_appointments: int

    model_config = ConfigDict(from_attributes=True)


class ProfessionalAppointments(BaseModel):
    """Agendamentos por profissional."""
    professional_id: int
    professional_name: str
    total: int
    completed: int
    cancelled: int
    no_show: int

    model_config = ConfigDict(from_attributes=True)


# ============================================
# SCHEMAS DE MÉTRICAS POR SERVIÇO
# ============================================

class ServiceRevenue(BaseModel):
    """Receita por serviço."""
    service_id: int
    service_name: str
    total_revenue: Decimal
    total_appointments: int

    model_config = ConfigDict(from_attributes=True)


class ServicePopularity(BaseModel):
    """Popularidade de serviços."""
    service_id: int
    service_name: str
    total_bookings: int

    model_config = ConfigDict(from_attributes=True)


# ============================================
# SCHEMAS DE MÉTRICAS DE CLIENTES
# ============================================

class TopCustomer(BaseModel):
    """Cliente com mais agendamentos."""
    customer_id: int
    customer_name: str
    total_appointments: int
    total_spent: Decimal

    model_config = ConfigDict(from_attributes=True)


class CustomerMetrics(BaseModel):
    """Métricas de clientes."""
    total_active: int = Field(..., description="Total de clientes ativos")
    new_in_period: int = Field(..., description="Novos clientes no período")
    return_rate: float = Field(..., description="Taxa de retorno (%)")
    top_customers: list[TopCustomer] = Field(
        default_factory=list,
        description="Top 5 clientes"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "total_active": 234,
                "new_in_period": 18,
                "return_rate": 72.5,
                "top_customers": [
                    {
                        "customer_id": 1,
                        "customer_name": "Maria Silva",
                        "total_appointments": 15,
                        "total_spent": "750.00"
                    }
                ]
            }
        }
    )


# ============================================
# SCHEMAS DE MÉTRICAS FINANCEIRAS
# ============================================

class RevenueMetrics(BaseModel):
    """Métricas financeiras."""
    total: Decimal = Field(..., description="Receita total no período")
    average_ticket: Decimal = Field(..., description="Ticket médio")
    by_professional: list[ProfessionalRevenue] = Field(
        default_factory=list,
        description="Receita por profissional"
    )
    by_service: list[ServiceRevenue] = Field(
        default_factory=list,
        description="Receita por serviço"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "total": "15000.00",
                "average_ticket": "85.00",
                "by_professional": [
                    {
                        "professional_id": 1,
                        "professional_name": "Maria Santos",
                        "total_revenue": "5000.00",
                        "total_appointments": 60
                    }
                ],
                "by_service": [
                    {
                        "service_id": 1,
                        "service_name": "Corte Masculino",
                        "total_revenue": "3000.00",
                        "total_appointments": 60
                    }
                ]
            }
        }
    )


# ============================================
# SCHEMAS DE MÉTRICAS DE AGENDAMENTOS
# ============================================

class AppointmentStatusCount(BaseModel):
    """Contagem por status."""
    confirmed: int = 0
    completed: int = 0
    cancelled: int = 0
    no_show: int = 0


class AppointmentMetrics(BaseModel):
    """Métricas de agendamentos."""
    total: int = Field(..., description="Total de agendamentos")
    by_status: AppointmentStatusCount = Field(
        ...,
        description="Agendamentos por status"
    )
    no_show_rate: float = Field(..., description="Taxa de no-show (%)")
    cancellation_rate: float = Field(..., description="Taxa de cancelamento (%)")
    by_professional: list[ProfessionalAppointments] = Field(
        default_factory=list,
        description="Agendamentos por profissional"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "total": 176,
                "by_status": {
                    "confirmed": 20,
                    "completed": 140,
                    "cancelled": 12,
                    "no_show": 4
                },
                "no_show_rate": 2.3,
                "cancellation_rate": 6.8,
                "by_professional": [
                    {
                        "professional_id": 1,
                        "professional_name": "Maria Santos",
                        "total": 50,
                        "completed": 45,
                        "cancelled": 3,
                        "no_show": 2
                    }
                ]
            }
        }
    )


# ============================================
# SCHEMAS DE MÉTRICAS OPERACIONAIS
# ============================================

class PeakHour(BaseModel):
    """Horário de pico."""
    hour: int = Field(..., description="Hora (0-23)")
    total_appointments: int

    model_config = ConfigDict(from_attributes=True)


class OperationalMetrics(BaseModel):
    """Métricas operacionais."""
    top_services: list[ServicePopularity] = Field(
        default_factory=list,
        description="Serviços mais populares"
    )
    peak_hours: list[PeakHour] = Field(
        default_factory=list,
        description="Horários de pico"
    )
    busiest_day: Optional[str] = Field(
        None,
        description="Dia da semana mais movimentado"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "top_services": [
                    {
                        "service_id": 1,
                        "service_name": "Corte Masculino",
                        "total_bookings": 60
                    }
                ],
                "peak_hours": [
                    {"hour": 10, "total_appointments": 25},
                    {"hour": 14, "total_appointments": 22}
                ],
                "busiest_day": "Sábado"
            }
        }
    )


# ============================================
# SCHEMA PRINCIPAL DO DASHBOARD
# ============================================

class DashboardResponse(BaseModel):
    """
    Response completo do dashboard.

    Contém todas as métricas consolidadas para o período solicitado.
    """
    period: dict = Field(
        ...,
        description="Período da consulta (start_date, end_date)"
    )
    revenue: RevenueMetrics = Field(
        ...,
        description="Métricas financeiras"
    )
    appointments: AppointmentMetrics = Field(
        ...,
        description="Métricas de agendamentos"
    )
    customers: CustomerMetrics = Field(
        ...,
        description="Métricas de clientes"
    )
    operational: OperationalMetrics = Field(
        ...,
        description="Métricas operacionais"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "period": {
                    "start_date": "2025-01-01",
                    "end_date": "2025-01-31"
                },
                "revenue": {
                    "total": "15000.00",
                    "average_ticket": "85.00",
                    "by_professional": [],
                    "by_service": []
                },
                "appointments": {
                    "total": 176,
                    "by_status": {
                        "confirmed": 20,
                        "completed": 140,
                        "cancelled": 12,
                        "no_show": 4
                    },
                    "no_show_rate": 2.3,
                    "cancellation_rate": 6.8,
                    "by_professional": []
                },
                "customers": {
                    "total_active": 234,
                    "new_in_period": 18,
                    "return_rate": 72.5,
                    "top_customers": []
                },
                "operational": {
                    "top_services": [],
                    "peak_hours": [],
                    "busiest_day": "Sábado"
                }
            }
        }
    )
