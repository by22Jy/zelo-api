# ============================================
# app/models/appointment.py
# ============================================
"""
Modelo Appointment - Representa um agendamento de serviço.

Relacionamentos:
- Pertence a um Salon (N:1)
- Pertence a um Customer (N:1)
- Pertence a um Service (N:1)
- Pode ter um Professional específico (N:1, nullable)
"""

from typing import TYPE_CHECKING
from sqlalchemy import Integer, ForeignKey, Text, Date, Time, Index, DateTime
from sqlalchemy import Numeric, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime, timezone, date, time
from decimal import Decimal
import enum

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.salon import Salon
    from app.models.professional import Professional
    from app.models.service import Service
    from app.models.customer import Customer



class AppointmentStatus(str, enum.Enum):
    """
    Estados possíveis de um agendamento.
    
    - CONFIRMED: Agendamento confirmado e aguardando realização
    - CANCELLED: Cancelado pelo cliente ou salão
    - COMPLETED: Serviço foi realizado
    - NO_SHOW: Cliente não compareceu
    """
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"
    NO_SHOW = "NO_SHOW"


class Appointment(Base):
    """
    Modelo de Agendamento.
    
    Representa um compromisso agendado entre cliente e salão para
    realização de um serviço específico.
    
    Attributes:
        id: Identificador único
        salon_id: ID do salão onde o serviço será realizado
        customer_id: ID do cliente
        service_id: ID do serviço a ser realizado
        professional_id: ID do profissional (NULL se alocação automática)
        appointment_date: Data do agendamento
        appointment_time: Horário de início
        end_time: Horário estimado de término (calculado)
        duration_minutes: Duração em minutos (copiado do Service)
        price: Preço do serviço (copiado do Service no momento do agendamento)
        status: Estado atual do agendamento
        notes: Observações adicionais do cliente
        cancellation_reason: Motivo do cancelamento (se aplicável)
        cancelled_at: Timestamp do cancelamento
        cancelled_by_professional_id: Profissional que cancelou (se foi o salão)
        checked_in_at: Timestamp do check-in
        checked_in_by_professional_id: Profissional que realizou o check-in
        no_show_registered_at: Timestamp do registro de não comparecimento
        no_show_registered_by_professional_id: Profissional que registrou o não comparecimento
        created_at: Data de criação do registro
        updated_at: Data da última atualização
    """
    __tablename__ = 'appointments'
    
    # ============================================
    # CHAVE PRIMÁRIA
    # ============================================
    
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )
    
    # ============================================
    # FOREIGN KEYS
    # ============================================
    
    salon_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('salons.id'),
        nullable=False,
        index=True
    )
    
    customer_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('customers.id'),
        nullable=False,
        index=True
    )
    
    service_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('services.id'),
        nullable=False
    )
    
    professional_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey('professionals.id'),
        nullable=True,
        comment="NULL se alocação automática ainda não realizada"
    )
    
    # ============================================
    # DATA E HORA DO AGENDAMENTO
    # ============================================
    
    appointment_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
        comment="Data do agendamento"
    )
    
    appointment_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
        comment="Horário de início do serviço"
    )
    
    end_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
        comment="Horário estimado de término"
    )
    
    # ============================================
    # DADOS HISTÓRICOS (SNAPSHOT)
    # ============================================
    # Copiados no momento da criação para manter histórico
    
    duration_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Duração em minutos (snapshot do Service)"
    )
    
    price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Preço do serviço (snapshot do Service)"
    )
    
    # ============================================
    # ESTADO E CONTROLE
    # ============================================
    
    status: Mapped[AppointmentStatus] = mapped_column(
        SQLEnum(AppointmentStatus),
        default=AppointmentStatus.CONFIRMED,
        nullable=False,
        index=True,
        comment="Estado atual do agendamento"
    )
    
    # ============================================
    # CAMPOS OPCIONAIS
    # ============================================
    
    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Observações adicionais do cliente"
    )
    
    # ============================================
    # DADOS DE CANCELAMENTO
    # ============================================
    
    cancellation_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Motivo do cancelamento"
    )
    
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp do cancelamento"
    )
    
    cancelled_by_professional_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey('professionals.id'),
        nullable=True,
        comment="Profissional que cancelou (se foi o salão)"
    )

    # ============================================
    # DADOS DE CHECK-IN
    # ============================================

    checked_in_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp do check-in"
    )

    checked_in_by_professional_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey('professionals.id'),
        nullable=True,
        comment="Profissional que realizou o check-in"
    )

    # ============================================
    # DADOS DE NO-SHOW
    # ============================================

    no_show_registered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp do registro de não comparecimento"
    )

    no_show_registered_by_professional_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey('professionals.id'),
        nullable=True,
        comment="Profissional que registrou o não comparecimento"
    )

    # ============================================
    # TIMESTAMPS
    # ============================================
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    
    # ============================================
    # RELACIONAMENTOS
    # ============================================
    
    salon: Mapped["Salon"] = relationship(
        "Salon",
        back_populates="appointments"
    )
    
    customer: Mapped["Customer"] = relationship(
        "Customer",
        back_populates="appointments"
    )
    
    service: Mapped["Service"] = relationship(
        "Service",
        back_populates="appointments"
    )
    
    professional: Mapped["Professional | None"] = relationship(
        "Professional",
        foreign_keys=[professional_id],
        back_populates="appointments"
    )
    
    cancelled_by: Mapped["Professional | None"] = relationship(
        "Professional",
        foreign_keys=[cancelled_by_professional_id]
    )

    checked_in_by: Mapped["Professional | None"] = relationship(
        "Professional",
        foreign_keys=[checked_in_by_professional_id]
    )

    no_show_registered_by: Mapped["Professional | None"] = relationship(
        "Professional",
        foreign_keys=[no_show_registered_by_professional_id]
    )

    # ============================================
    # INDEXES COMPOSTOS PARA PERFORMANCE
    # ============================================
    
    __table_args__ = (
        # Buscar agendamentos por data e hora
        Index(
            'ix_appointments_date_time',
            'appointment_date',
            'appointment_time'
        ),
        
        # Buscar agendamentos de um profissional em uma data
        Index(
            'ix_appointments_professional_date',
            'professional_id',
            'appointment_date'
        ),
        
        # Buscar agendamentos de um salão em uma data
        Index(
            'ix_appointments_salon_date',
            'salon_id',
            'appointment_date'
        ),
    )
    
    def __repr__(self):
        return (
            f"<Appointment(id={self.id}, "
            f"customer_id={self.customer_id}, "
            f"service_id={self.service_id}, "
            f"date={self.appointment_date}, "
            f"time={self.appointment_time}, "
            f"status={self.status.value})>"
        )