# ============================================
# app/schemas/appointment.py
# ============================================
"""
Schemas Pydantic para Appointment.

Divididos em:
- Schemas públicos: Para clientes agendarem via link público
- Schemas privados: Para gestão interna do salão
"""

from pydantic import BaseModel, Field, field_validator, ConfigDict
from decimal import Decimal
from datetime import date, time, datetime
from typing import Optional
from app.models.appointment import AppointmentStatus

# ============================================
# SCHEMAS AUXILIARES (NESTED)
# ============================================

class CustomerBookingInfo(BaseModel):
    """
    Informações do cliente para agendamento público.
    
    Usado quando cliente está fazendo auto-agendamento.
    Campos mínimos necessários para identificar/criar cliente.
    """
    name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Nome completo do cliente"
    )
    phone: str = Field(
        ...,
        pattern=r'^\(\d{2}\) \d{4,5}-\d{4}$',
        description="Telefone no formato (XX) XXXXX-XXXX"
    )
    email: Optional[str] = Field(
        None,
        max_length=100,
        description="Email do cliente (opcional)"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Carlos Oliveira",
                "phone": "(41) 98765-4321",
                "email": "carlos@email.com"
            }
        }
    )


class TimeSlot(BaseModel):
    """
    Slot de horário disponível.
    
    Usado na resposta de disponibilidade.
    """
    time: str = Field(..., description="Horário de início no formato HH:MM")
    end_time: str = Field(..., description="Horário de término no formato HH:MM")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "time": "09:00",
                "end_time": "09:30"
            }
        }
    )


# ============================================
# SCHEMAS PÚBLICOS (SEM AUTENTICAÇÃO)
# ============================================

class AvailabilityRequest(BaseModel):
    """
    Request para verificar disponibilidade de horários.
    
    Usado quando cliente escolhe serviço e data, e quer ver
    horários disponíveis.
    """
    service_id: int = Field(..., gt=0, description="ID do serviço desejado")
    appointment_date: date = Field(..., description="Data desejada para o agendamento")
    professional_id: Optional[int] = Field(
        None,
        gt=0,
        description="ID do profissional (se salão permite escolha)"
    )
    
    @field_validator('appointment_date')
    @classmethod
    def validate_date_not_past(cls, v: date) -> date:
        """Valida que data não está no passado"""
        if v < date.today():
            raise ValueError('Data não pode ser no passado')
        return v
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "service_id": 1,
                "appointment_date": "2025-10-20",
                "professional_id": 2
            }
        }
    )


class AvailabilityResponse(BaseModel):
    """
    Response com horários disponíveis.
    
    Retorna lista de slots de tempo disponíveis para agendamento.
    """
    date: date
    service_id: int
    professional_id: Optional[int]
    available_slots: list[TimeSlot]
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "date": "2025-10-20",
                "service_id": 1,
                "professional_id": 2,
                "available_slots": [
                    {"time": "09:00", "end_time": "09:30"},
                    {"time": "09:15", "end_time": "09:45"},
                    {"time": "10:30", "end_time": "11:00"}
                ]
            }
        }
    )


class PublicAppointmentCreate(BaseModel):
    """
    Schema para criar agendamento via API pública.
    
    Usado quando cliente faz auto-agendamento através do link público.
    Não requer autenticação.
    """
    service_id: int = Field(..., gt=0, description="ID do serviço")
    professional_id: Optional[int] = Field(
        None,
        gt=0,
        description="ID do profissional (se aplicável)"
    )
    appointment_date: date = Field(..., description="Data do agendamento")
    appointment_time: time = Field(..., description="Horário do agendamento")
    customer: CustomerBookingInfo = Field(..., description="Dados do cliente")
    notes: Optional[str] = Field(
        None,
        max_length=500,
        description="Observações do cliente"
    )
    
    @field_validator('appointment_date')
    @classmethod
    def validate_date_not_past(cls, v: date) -> date:
        """Valida que data não está no passado"""
        if v < date.today():
            raise ValueError('Data não pode ser no passado')
        return v
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "service_id": 1,
                "professional_id": 2,
                "appointment_date": "2025-10-20",
                "appointment_time": "10:30",
                "customer": {
                    "name": "Carlos Oliveira",
                    "phone": "(41) 98765-4321",
                    "email": "carlos@email.com"
                },
                "notes": "Primeira vez no salão"
            }
        }
    )


class CheckCustomerRequest(BaseModel):
    """
    Request para verificar se cliente já existe.
    
    Usado para pré-preencher dados se cliente já é cadastrado.
    """
    phone: str = Field(
        ...,
        pattern=r'^\(\d{2}\) \d{4,5}-\d{4}$',
        description="Telefone do cliente"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "phone": "(41) 98765-4321"
            }
        }
    )


class CheckCustomerResponse(BaseModel):
    """
    Response indicando se cliente existe.
    """
    exists: bool
    customer: Optional[dict] = None
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "exists": True,
                "customer": {
                    "name": "Carlos Oliveira",
                    "phone": "(41) 98765-4321",
                    "email": "carlos@email.com"
                }
            }
        }
    )


# ============================================
# SCHEMAS PRIVADOS (COM AUTENTICAÇÃO)
# ============================================

class AppointmentCreate(BaseModel):
    """
    Schema para criar agendamento via API privada (gestão).
    
    Usado por profissionais autenticados para criar agendamentos
    de clientes já cadastrados.
    """
    customer_id: int = Field(..., gt=0, description="ID do cliente existente")
    service_id: int = Field(..., gt=0, description="ID do serviço")
    professional_id: Optional[int] = Field(
        None,
        gt=0,
        description="ID do profissional"
    )
    appointment_date: date = Field(..., description="Data do agendamento")
    appointment_time: time = Field(..., description="Horário do agendamento")
    notes: Optional[str] = Field(
        None,
        max_length=500,
        description="Observações"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "customer_id": 5,
                "service_id": 1,
                "professional_id": 2,
                "appointment_date": "2025-10-20",
                "appointment_time": "10:30",
                "notes": "Cliente preferencial"
            }
        }
    )


class AppointmentUpdate(BaseModel):
    """
    Schema para atualizar agendamento.
    
    Todos os campos são opcionais.
    Usado para reagendar ou alterar dados do agendamento.
    """
    appointment_date: Optional[date] = None
    appointment_time: Optional[time] = None
    professional_id: Optional[int] = Field(None, gt=0)
    notes: Optional[str] = Field(None, max_length=500)
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "appointment_date": "2025-10-21",
                "appointment_time": "14:00"
            }
        }
    )


class AppointmentStatusUpdate(BaseModel):
    """
    Schema para atualizar apenas o status do agendamento.
    
    Usado para marcar como COMPLETED, NO_SHOW, etc.
    """
    status: AppointmentStatus = Field(..., description="Novo status")
    notes: Optional[str] = Field(
        None,
        max_length=500,
        description="Observações sobre a mudança de status"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "COMPLETED",
                "notes": "Serviço realizado com sucesso"
            }
        }
    )


class AppointmentCancel(BaseModel):
    """
    Schema para cancelar agendamento.

    Requer motivo do cancelamento.
    """
    cancellation_reason: str = Field(
        ...,
        min_length=5,
        max_length=500,
        description="Motivo do cancelamento"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "cancellation_reason": "Cliente solicitou cancelamento por telefone"
            }
        }
    )


class AppointmentCheckIn(BaseModel):
    """
    Schema para fazer check-in de agendamento.

    Confirma que o cliente compareceu ao agendamento e altera
    o status para COMPLETED.
    """
    notes: Optional[str] = Field(
        None,
        max_length=500,
        description="Observações sobre o check-in (opcional)"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "notes": "Cliente chegou no horário"
            }
        }
    )


class AppointmentNoShow(BaseModel):
    """
    Schema para registrar não comparecimento (no-show) de agendamento.

    Marca que o cliente não compareceu ao agendamento e altera
    o status para NO_SHOW.
    """
    notes: Optional[str] = Field(
        None,
        max_length=500,
        description="Observações sobre o não comparecimento (opcional)"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "notes": "Cliente não compareceu e não avisou"
            }
        }
    )


# ============================================
# SCHEMAS DE RESPONSE (SAÍDA)
# ============================================

class CustomerSimple(BaseModel):
    """
    Cliente simplificado para retorno em agendamento.
    """
    id: int
    name: str
    phone: str
    email: Optional[str] = None
    
    model_config = ConfigDict(from_attributes=True)


class ServiceSimple(BaseModel):
    """
    Serviço simplificado para retorno em agendamento.
    """
    id: int
    name: str
    duration_minutes: int
    price: Decimal
    
    model_config = ConfigDict(from_attributes=True)


class ProfessionalSimpleForAppointment(BaseModel):
    """
    Profissional simplificado para retorno em agendamento.
    """
    id: int
    name: str
    
    model_config = ConfigDict(from_attributes=True)


class AppointmentResponse(BaseModel):
    """
    Response completo de agendamento.
    
    Usado em endpoints que retornam dados completos do agendamento.
    Inclui objetos nested (customer, service, professional).
    """
    id: int
    salon_id: int
    
    # Nested objects
    customer: CustomerSimple
    service: ServiceSimple
    professional: Optional[ProfessionalSimpleForAppointment]
    
    # Data e hora
    appointment_date: date
    appointment_time: time
    end_time: time
    
    # Snapshots
    duration_minutes: int
    price: Decimal
    
    # Status
    status: AppointmentStatus
    notes: Optional[str]
    
    # Cancelamento
    cancellation_reason: Optional[str]
    cancelled_at: Optional[datetime]

    # Check-in
    checked_in_at: Optional[datetime]
    checked_in_by_professional_id: Optional[int]

    # No-show
    no_show_registered_at: Optional[datetime]
    no_show_registered_by_professional_id: Optional[int]

    # Timestamps
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 42,
                "salon_id": 1,
                "customer": {
                    "id": 5,
                    "name": "Carlos Oliveira",
                    "phone": "(41) 98765-4321",
                    "email": "carlos@email.com"
                },
                "service": {
                    "id": 1,
                    "name": "Corte Masculino",
                    "duration_minutes": 30,
                    "price": "50.00"
                },
                "professional": {
                    "id": 2,
                    "name": "Maria Santos"
                },
                "appointment_date": "2025-10-20",
                "appointment_time": "10:30:00",
                "end_time": "11:00:00",
                "duration_minutes": 30,
                "price": "50.00",
                "status": "CONFIRMED",
                "notes": "Primeira vez no salão",
                "cancellation_reason": None,
                "cancelled_at": None,
                "checked_in_at": None,
                "checked_in_by_professional_id": None,
                "no_show_registered_at": None,
                "no_show_registered_by_professional_id": None,
                "created_at": "2025-10-14T15:30:00Z",
                "updated_at": "2025-10-14T15:30:00Z"
            }
        }
    )


class AppointmentSimple(BaseModel):
    """
    Agendamento simplificado para listagens.
    
    Usado em endpoints que retornam listas de agendamentos,
    onde não precisamos de todos os detalhes.
    """
    id: int
    customer_name: str
    service_name: str
    professional_name: Optional[str]
    appointment_date: date
    appointment_time: time
    status: AppointmentStatus
    price: Decimal
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 42,
                "customer_name": "Carlos Oliveira",
                "service_name": "Corte Masculino",
                "professional_name": "Maria Santos",
                "appointment_date": "2025-10-20",
                "appointment_time": "10:30:00",
                "status": "CONFIRMED",
                "price": "50.00"
            }
        }
    )


class AppointmentListResponse(BaseModel):
    """
    Response para listagem de agendamentos com paginação.
    """
    total: int
    appointments: list[AppointmentResponse]
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "total": 15,
                "appointments": [
                    # ... lista de AppointmentResponse
                ]
            }
        }
    )


# ============================================
# SCHEMAS PARA INFORMAÇÕES PÚBLICAS DO SALÃO
# ============================================

class PublicServiceInfo(BaseModel):
    """
    Informações públicas de um serviço.
    
    Usado quando cliente acessa link público do salão.
    """
    id: int
    name: str
    description: Optional[str]
    price: Decimal
    duration_minutes: int
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "Corte Masculino",
                "description": "Corte tradicional com acabamento",
                "price": "50.00",
                "duration_minutes": 30
            }
        }
    )


class PublicProfessionalInfo(BaseModel):
    """
    Informações públicas de um profissional.
    
    Usado quando salão permite escolha de profissional.
    """
    id: int
    name: str
    photo_url: Optional[str] = None
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 2,
                "name": "Maria Santos",
                "photo_url": None
            }
        }
    )


class PublicSalonInfo(BaseModel):
    """
    Informações públicas do salão.
    
    Primeira tela que o cliente vê ao acessar o link público.
    """
    id: int
    name: str
    address: Optional[str]
    phone: str
    allow_professional_selection: bool
    services: list[PublicServiceInfo]
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "Salão Beleza Total",
                "address": "Rua das Flores, 123",
                "phone": "(41) 99999-9999",
                "allow_professional_selection": True,
                "services": [
                    {
                        "id": 1,
                        "name": "Corte Masculino",
                        "description": "Corte tradicional",
                        "price": "50.00",
                        "duration_minutes": 30
                    }
                ]
            }
        }
    )


class PublicProfessionalsResponse(BaseModel):
    """
    Response com lista de profissionais para um serviço.
    """
    allow_selection: bool
    professionals: list[PublicProfessionalInfo]
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "allow_selection": True,
                "professionals": [
                    {"id": 2, "name": "Maria Santos", "photo_url": None},
                    {"id": 3, "name": "José Alves", "photo_url": None}
                ]
            }
        }
    )