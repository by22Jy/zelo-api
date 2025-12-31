# ============================================
# app/services/dashboard_service.py
# ============================================
"""
Service para métricas e indicadores do Dashboard.

Responsabilidades:
- Calcular métricas financeiras
- Calcular métricas de agendamentos
- Calcular métricas de clientes
- Calcular métricas operacionais
"""

import logging
from sqlalchemy.orm import Session
from sqlalchemy import func, extract, case
from datetime import date
from decimal import Decimal
from typing import Dict, List

from app.models import (
    Appointment,
    Customer,
    Service,
    Professional,
    AppointmentStatus
)
from app.schemas.dashboard import (
    DashboardResponse,
    RevenueMetrics,
    AppointmentMetrics,
    CustomerMetrics,
    OperationalMetrics,
    AppointmentStatusCount,
    ProfessionalRevenue,
    ProfessionalAppointments,
    ServiceRevenue,
    ServicePopularity,
    TopCustomer,
    PeakHour
)

logger = logging.getLogger(__name__)

# Mapeamento de dias da semana
WEEKDAY_NAMES = {
    0: "Segunda-feira",
    1: "Terça-feira",
    2: "Quarta-feira",
    3: "Quinta-feira",
    4: "Sexta-feira",
    5: "Sábado",
    6: "Domingo"
}


class DashboardService:
    """
    Service para calcular métricas do dashboard.

    Todas as métricas são calculadas para um período específico
    (start_date a end_date) e filtradas pelo salon_id.
    """

    @staticmethod
    def get_dashboard_metrics(
        db: Session,
        salon_id: int,
        start_date: date,
        end_date: date
    ) -> DashboardResponse:
        """
        Calcula todas as métricas do dashboard.

        Args:
            db: Sessão do banco
            salon_id: ID do salão
            start_date: Data inicial do período
            end_date: Data final do período

        Returns:
            DashboardResponse com todas as métricas
        """

        logger.info(
            f"Calculating dashboard metrics: "
            f"salon_id={salon_id}, period={start_date} to {end_date}"
        )

        # Calcular cada grupo de métricas
        revenue = DashboardService._get_revenue_metrics(
            db, salon_id, start_date, end_date
        )

        appointments = DashboardService._get_appointment_metrics(
            db, salon_id, start_date, end_date
        )

        customers = DashboardService._get_customer_metrics(
            db, salon_id, start_date, end_date
        )

        operational = DashboardService._get_operational_metrics(
            db, salon_id, start_date, end_date
        )

        return DashboardResponse(
            period={
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat()
            },
            revenue=revenue,
            appointments=appointments,
            customers=customers,
            operational=operational
        )

    # ================================================
    # MÉTRICAS FINANCEIRAS
    # ================================================

    @staticmethod
    def _get_revenue_metrics(
        db: Session,
        salon_id: int,
        start_date: date,
        end_date: date
    ) -> RevenueMetrics:
        """Calcula métricas financeiras."""

        # Receita total (apenas COMPLETED)
        total_revenue = db.query(func.sum(Appointment.price)).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date),
            Appointment.status == AppointmentStatus.COMPLETED
        ).scalar() or Decimal("0.00")

        # Total de agendamentos concluídos
        total_completed = db.query(func.count(Appointment.id)).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date),
            Appointment.status == AppointmentStatus.COMPLETED
        ).scalar() or 0

        # Ticket médio
        average_ticket = (
            total_revenue / total_completed
            if total_completed > 0
            else Decimal("0.00")
        )

        # Receita por profissional
        revenue_by_professional = db.query(
            Appointment.professional_id,
            Professional.name,
            func.sum(Appointment.price).label("total_revenue"),
            func.count(Appointment.id).label("total_appointments")
        ).join(
            Professional, Appointment.professional_id == Professional.id
        ).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date),
            Appointment.status == AppointmentStatus.COMPLETED
        ).group_by(
            Appointment.professional_id,
            Professional.name
        ).order_by(
            func.sum(Appointment.price).desc()
        ).all()

        by_professional = [
            ProfessionalRevenue(
                professional_id=row[0],
                professional_name=row[1],
                total_revenue=row[2] or Decimal("0.00"),
                total_appointments=row[3]
            )
            for row in revenue_by_professional
        ]

        # Receita por serviço
        revenue_by_service = db.query(
            Appointment.service_id,
            Service.name,
            func.sum(Appointment.price).label("total_revenue"),
            func.count(Appointment.id).label("total_appointments")
        ).join(
            Service, Appointment.service_id == Service.id
        ).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date),
            Appointment.status == AppointmentStatus.COMPLETED
        ).group_by(
            Appointment.service_id,
            Service.name
        ).order_by(
            func.sum(Appointment.price).desc()
        ).all()

        by_service = [
            ServiceRevenue(
                service_id=row[0],
                service_name=row[1],
                total_revenue=row[2] or Decimal("0.00"),
                total_appointments=row[3]
            )
            for row in revenue_by_service
        ]

        return RevenueMetrics(
            total=total_revenue,
            average_ticket=average_ticket,
            by_professional=by_professional,
            by_service=by_service
        )

    # ================================================
    # MÉTRICAS DE AGENDAMENTOS
    # ================================================

    @staticmethod
    def _get_appointment_metrics(
        db: Session,
        salon_id: int,
        start_date: date,
        end_date: date
    ) -> AppointmentMetrics:
        """Calcula métricas de agendamentos."""

        # Total de agendamentos
        total = db.query(func.count(Appointment.id)).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date)
        ).scalar() or 0

        # Agendamentos por status
        status_counts = db.query(
            Appointment.status,
            func.count(Appointment.id)
        ).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date)
        ).group_by(Appointment.status).all()

        # Converter para dict
        status_dict = {status.value: count for status, count in status_counts}

        by_status = AppointmentStatusCount(
            confirmed=status_dict.get("CONFIRMED", 0),
            completed=status_dict.get("COMPLETED", 0),
            cancelled=status_dict.get("CANCELLED", 0),
            no_show=status_dict.get("NO_SHOW", 0)
        )

        # Taxas (evitar divisão por zero)
        no_show_rate = (
            (by_status.no_show / total * 100) if total > 0 else 0.0
        )
        cancellation_rate = (
            (by_status.cancelled / total * 100) if total > 0 else 0.0
        )

        # Agendamentos por profissional
        appointments_by_professional = db.query(
            Appointment.professional_id,
            Professional.name,
            func.count(Appointment.id).label("total"),
            func.sum(
                case((Appointment.status == AppointmentStatus.COMPLETED, 1), else_=0)
            ).label("completed"),
            func.sum(
                case((Appointment.status == AppointmentStatus.CANCELLED, 1), else_=0)
            ).label("cancelled"),
            func.sum(
                case((Appointment.status == AppointmentStatus.NO_SHOW, 1), else_=0)
            ).label("no_show")
        ).join(
            Professional, Appointment.professional_id == Professional.id
        ).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date)
        ).group_by(
            Appointment.professional_id,
            Professional.name
        ).order_by(
            func.count(Appointment.id).desc()
        ).all()

        by_professional = [
            ProfessionalAppointments(
                professional_id=row[0],
                professional_name=row[1],
                total=row[2],
                completed=row[3] or 0,
                cancelled=row[4] or 0,
                no_show=row[5] or 0
            )
            for row in appointments_by_professional
        ]

        return AppointmentMetrics(
            total=total,
            by_status=by_status,
            no_show_rate=round(no_show_rate, 1),
            cancellation_rate=round(cancellation_rate, 1),
            by_professional=by_professional
        )

    # ================================================
    # MÉTRICAS DE CLIENTES
    # ================================================

    @staticmethod
    def _get_customer_metrics(
        db: Session,
        salon_id: int,
        start_date: date,
        end_date: date
    ) -> CustomerMetrics:
        """Calcula métricas de clientes."""

        # Total de clientes ativos
        total_active = db.query(func.count(Customer.id)).filter(
            Customer.salon_id == salon_id,
            Customer.is_active == True
        ).scalar() or 0

        # Novos clientes no período
        new_in_period = db.query(func.count(Customer.id)).filter(
            Customer.salon_id == salon_id,
            func.date(Customer.created_at).between(start_date, end_date)
        ).scalar() or 0

        # Taxa de retorno (clientes com mais de 1 agendamento COMPLETED)
        # Primeiro, contar clientes únicos com agendamentos no período
        customers_with_appointments = db.query(
            Appointment.customer_id
        ).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date),
            Appointment.status == AppointmentStatus.COMPLETED
        ).distinct().count()

        # Clientes com mais de 1 agendamento COMPLETED (retornaram)
        returning_customers = db.query(
            Appointment.customer_id
        ).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date),
            Appointment.status == AppointmentStatus.COMPLETED
        ).group_by(
            Appointment.customer_id
        ).having(
            func.count(Appointment.id) > 1
        ).count()

        return_rate = (
            (returning_customers / customers_with_appointments * 100)
            if customers_with_appointments > 0
            else 0.0
        )

        # Top 5 clientes (por número de agendamentos e valor gasto)
        top_customers_query = db.query(
            Customer.id,
            Customer.name,
            func.count(Appointment.id).label("total_appointments"),
            func.sum(Appointment.price).label("total_spent")
        ).join(
            Appointment, Customer.id == Appointment.customer_id
        ).filter(
            Customer.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date),
            Appointment.status == AppointmentStatus.COMPLETED
        ).group_by(
            Customer.id,
            Customer.name
        ).order_by(
            func.count(Appointment.id).desc()
        ).limit(5).all()

        top_customers = [
            TopCustomer(
                customer_id=row[0],
                customer_name=row[1],
                total_appointments=row[2],
                total_spent=row[3] or Decimal("0.00")
            )
            for row in top_customers_query
        ]

        return CustomerMetrics(
            total_active=total_active,
            new_in_period=new_in_period,
            return_rate=round(return_rate, 1),
            top_customers=top_customers
        )

    # ================================================
    # MÉTRICAS OPERACIONAIS
    # ================================================

    @staticmethod
    def _get_operational_metrics(
        db: Session,
        salon_id: int,
        start_date: date,
        end_date: date
    ) -> OperationalMetrics:
        """Calcula métricas operacionais."""

        # Top 5 serviços mais populares
        top_services_query = db.query(
            Service.id,
            Service.name,
            func.count(Appointment.id).label("total_bookings")
        ).join(
            Appointment, Service.id == Appointment.service_id
        ).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date)
        ).group_by(
            Service.id,
            Service.name
        ).order_by(
            func.count(Appointment.id).desc()
        ).limit(5).all()

        top_services = [
            ServicePopularity(
                service_id=row[0],
                service_name=row[1],
                total_bookings=row[2]
            )
            for row in top_services_query
        ]

        # Horários de pico (top 5 horários mais agendados)
        peak_hours_query = db.query(
            extract('hour', Appointment.appointment_time).label("hour"),
            func.count(Appointment.id).label("total_appointments")
        ).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date)
        ).group_by(
            extract('hour', Appointment.appointment_time)
        ).order_by(
            func.count(Appointment.id).desc()
        ).limit(5).all()

        peak_hours = [
            PeakHour(
                hour=int(row[0]),
                total_appointments=row[1]
            )
            for row in peak_hours_query
        ]

        # Dia da semana mais movimentado
        busiest_day_query = db.query(
            extract('dow', Appointment.appointment_date).label("day_of_week"),
            func.count(Appointment.id).label("total")
        ).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date)
        ).group_by(
            extract('dow', Appointment.appointment_date)
        ).order_by(
            func.count(Appointment.id).desc()
        ).first()

        busiest_day = None
        if busiest_day_query:
            # PostgreSQL: 0 = Sunday, 1 = Monday, ..., 6 = Saturday
            # Convertemos para nosso mapeamento (0 = Monday)
            pg_dow = int(busiest_day_query[0])
            # Converter de PostgreSQL (0=Sunday) para Python (0=Monday)
            python_dow = (pg_dow - 1) % 7 if pg_dow > 0 else 6
            busiest_day = WEEKDAY_NAMES.get(python_dow, "Desconhecido")

        return OperationalMetrics(
            top_services=top_services,
            peak_hours=peak_hours,
            busiest_day=busiest_day
        )
