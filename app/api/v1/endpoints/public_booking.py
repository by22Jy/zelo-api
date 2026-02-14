# ============================================
# app/api/v1/endpoints/public_booking.py
# ============================================
"""
Endpoints públicos para agendamentos.

Rotas acessíveis SEM autenticação, usadas por clientes
através do link público do salão.

Rotas:
- GET /public/salon/{slug} - Informações do salão
- GET /public/salon/{slug}/services/{service_id}/professionals - Profissionais
- POST /public/salon/{slug}/availability - Calcular disponibilidade
- POST /public/salon/{slug}/check-customer - Verificar se cliente existe
- POST /public/salon/{slug}/appointments - Criar agendamento
"""
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Salon, Service, Professional, ProfessionalService
from app.schemas.appointment import (
    PublicSalonInfo,
    PublicServiceInfo,
    PublicProfessionalInfo,
    PublicProfessionalsResponse,
    AvailabilityRequest,
    AvailabilityResponse,
    PublicAppointmentCreate,
    AppointmentResponse,
    CheckCustomerRequest,
    CheckCustomerResponse
)
from app.core.config import settings
from app.core.rate_limit import limiter
from app.services.appointment_service import AppointmentService
from app.services.availability_service import AvailabilityService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/public", tags=["Agendamentos Públicos"])


# ================================================
# HELPER: BUSCAR SALÃO POR SLUG
# ================================================

def get_salon_by_slug_or_fail(db: Session, slug: str) -> Salon:
    """
    Busca salão por slug ou lança exceção 404.
    
    Args:
        db: Sessão do banco
        slug: Slug do salão
        
    Returns:
        Salon encontrado
        
    Raises:
        HTTPException 404: Se salão não existe ou inativo
    """
    salon = db.query(Salon).filter(
        Salon.slug == slug,
        Salon.is_active
    ).first()
    
    if not salon:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Salão não encontrado ou inativo"
        )
    
    return salon


# ================================================
# GET /public/salon/{slug}
# ================================================

@router.get(
    "/salon/{slug}",
    response_model=PublicSalonInfo,
    summary="Obter informações públicas do salão",
    description="""
    Retorna informações públicas de um salão acessível via slug.
    
    Esta é geralmente a primeira requisição feita pelo cliente
    ao acessar o link de agendamento do salão.
    
    Inclui:
    - Dados do salão (nome, endereço, telefone)
    - Lista de serviços ativos
    - Configuração de escolha de profissional
    """
)
@limiter.limit(settings.RATE_LIMIT_PUBLIC)
def get_public_salon_info(
    request: Request,
    slug: str,
    db: Session = Depends(get_db)
):
    """
    Obter informações públicas do salão.
    
    **Exemplo de URL:**
    - `/public/salon/salao-beleza-total`
    
    **Retorna:**
    - Dados do salão
    - Lista de serviços disponíveis
    - Se permite escolher profissional
    """
    
    # Buscar salão
    salon = get_salon_by_slug_or_fail(db, slug)
    
    # Buscar serviços ativos
    services = db.query(Service).filter(
        Service.salon_id == salon.id,
        Service.is_active
    ).order_by(Service.name).all()
    
    # Converter para schema de resposta
    return PublicSalonInfo(
        id=salon.id,
        name=salon.name,
        address=salon.address,
        phone=salon.phone,
        allow_professional_selection=salon.allow_professional_selection,
        services=[
            PublicServiceInfo(
                id=s.id,
                name=s.name,
                description=s.description,
                price=s.price,
                duration_minutes=s.duration_minutes
            )
            for s in services
        ]
    )


# ================================================
# GET /public/salon/{slug}/services/{service_id}/professionals
# ================================================

@router.get(
    "/salon/{slug}/services/{service_id}/professionals",
    response_model=PublicProfessionalsResponse,
    summary="Listar profissionais para um serviço",
    description="""
    Retorna lista de profissionais disponíveis para um serviço específico.
    
    **Importante:**
    - Só retorna profissionais se `allow_professional_selection = true`
    - Apenas profissionais ativos que prestam o serviço
    """
)
@limiter.limit(settings.RATE_LIMIT_PUBLIC)
def get_professionals_for_service(
    request: Request,
    slug: str,
    service_id: int,
    db: Session = Depends(get_db)
):
    """
    Listar profissionais que prestam determinado serviço.
    
    **Quando usar:**
    - Depois que cliente escolheu o serviço
    - Apenas se o salão permitir escolha de profissional
    
    **Exemplo:**
    - `/public/salon/salao-beleza-total/services/1/professionals`
    """
    
    # Buscar salão
    salon = get_salon_by_slug_or_fail(db, slug)
    
    # Verificar se serviço existe
    service = db.query(Service).filter(
        Service.id == service_id,
        Service.salon_id == salon.id,
        Service.is_active
    ).first()
    
    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Serviço não encontrado"
        )
    
    # Se salão NÃO permite escolher profissional, retornar lista vazia
    if not salon.allow_professional_selection:
        return PublicProfessionalsResponse(
            allow_selection=False,
            professionals=[]
        )
    
    # Buscar profissionais que prestam este serviço
    professionals = db.query(Professional).join(
        ProfessionalService,
        ProfessionalService.professional_id == Professional.id
    ).filter(
        Professional.salon_id == salon.id,
        Professional.is_active,
        ProfessionalService.service_id == service_id
    ).order_by(Professional.name).all()
    
    return PublicProfessionalsResponse(
        allow_selection=True,
        professionals=[
            PublicProfessionalInfo(
                id=p.id,
                name=p.name,
                photo_url=None  # Futuro: foto do profissional
            )
            for p in professionals
        ]
    )


# ================================================
# POST /public/salon/{slug}/availability
# ================================================

@router.post(
    "/salon/{slug}/availability",
    response_model=AvailabilityResponse,
    summary="Calcular horários disponíveis",
    description="""
    Calcula e retorna slots de horário disponíveis para agendamento.
    
    **Considera:**
    - Horários de trabalho dos profissionais
    - Agendamentos já existentes
    - Intervalos de descanso
    - Antecedência mínima configurada
    
    **Performance:**
    - Pode demorar alguns segundos para datas distantes
    - Cache pode ser implementado no futuro
    """
)
@limiter.limit(settings.RATE_LIMIT_PUBLIC)
def calculate_availability(
    request: Request,
    slug: str,
    data: AvailabilityRequest,
    db: Session = Depends(get_db)
):
    """
    Calcular disponibilidade de horários.
    
    **Quando usar:**
    - Depois que cliente escolheu serviço e data
    - Opcionalmente: depois de escolher profissional
    
    **Body esperado:**
```json
    {
      "service_id": 1,
      "date": "2025-10-20",
      "professional_id": 2  // Opcional
    }
```
    
    **Retorna:**
    - Lista de slots disponíveis (time, end_time)
    """
    
    # Buscar salão
    salon = get_salon_by_slug_or_fail(db, slug)
    
    try:
        # Calcular disponibilidade
        result = AvailabilityService.get_available_slots(
            db=db,
            salon_id=salon.id,
            service_id=data.service_id,
            target_date=data.appointment_date,
            professional_id=data.professional_id
        )
        
        return result
        
    except Exception as e:
        logger.error(f"Erro ao calcular disponibilidade: {e}", exc_info=True)

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ================================================
# POST /public/salon/{slug}/check-customer
# ================================================

@router.post(
    "/salon/{slug}/check-customer",
    response_model=CheckCustomerResponse,
    summary="Verificar se cliente já existe",
    description="""
    Verifica se um cliente já está cadastrado no salão.
    
    **Útil para:**
    - Pré-preencher dados do formulário
    - Evitar duplicatas de clientes
    - Melhorar UX (cliente não precisa digitar tudo)
    
    **Busca por:** Telefone (unique constraint)
    """
)
@limiter.limit(settings.RATE_LIMIT_PUBLIC)
def check_customer_exists(
    request: Request,
    slug: str,
    data: CheckCustomerRequest,
    db: Session = Depends(get_db)
):
    """
    Verificar se cliente já existe no salão.
    
    **Quando usar:**
    - Quando cliente digitar o telefone
    - Antes de mostrar campos de nome/email
    
    **Body esperado:**
```json
    {
      "phone": "(41) 98765-4321"
    }
```
    
    **Retorna:**
    - `exists: true` + dados do cliente (se existe)
    - `exists: false` (se não existe)
    """
    
    # Buscar salão
    salon = get_salon_by_slug_or_fail(db, slug)
    
    # Buscar cliente por telefone
    from app.models import Customer
    
    customer = db.query(Customer).filter(
        Customer.phone == data.phone,
        Customer.salon_id == salon.id
    ).first()
    
    if customer:
        return CheckCustomerResponse(
            exists=True,
            customer={
                "name": customer.name,
                "phone": customer.phone,
                "email": customer.email
            }
        )
    else:
        return CheckCustomerResponse(
            exists=False,
            customer=None
        )


# ================================================
# POST /public/salon/{slug}/appointments
# ================================================

@router.post(
    "/salon/{slug}/appointments",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar agendamento público",
    description="""
    Cria um novo agendamento através do link público.
    
    **Fluxo completo:**
    1. Valida serviço existe
    2. Busca ou cria cliente
    3. Double-check de disponibilidade
    4. Determina profissional (se necessário)
    5. Cria agendamento
    
    **Importante:**
    - Agendamento é criado com status CONFIRMED
    - Snapshot de preço/duração é feito
    - Cliente recebe confirmação
    """,
    responses={
        201: {
            "description": "Agendamento criado com sucesso",
            "content": {
                "application/json": {
                    "example": {
                        "id": 42,
                        "salon_id": 1,
                        "customer": {
                            "id": 15,
                            "name": "Carlos Oliveira",
                            "phone": "(41) 98765-4321"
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
                        "status": "CONFIRMED"
                    }
                }
            }
        },
        400: {
            "description": "Dados inválidos ou horário não disponível"
        },
        404: {
            "description": "Salão ou serviço não encontrado"
        }
    }
)
@limiter.limit(settings.RATE_LIMIT_PUBLIC)
def create_public_appointment(
    request: Request,
    slug: str,
    data: PublicAppointmentCreate,
    db: Session = Depends(get_db)
):
    """
    Criar agendamento público.
    
    **Este é o endpoint mais importante do módulo!**
    
    **Body esperado:**
```json
    {
      "service_id": 1,
      "professional_id": 2,  // Opcional
      "appointment_date": "2025-10-20",
      "appointment_time": "10:30",
      "customer": {
        "name": "Carlos Oliveira",
        "phone": "(41) 98765-4321",
        "email": "carlos@email.com"  // Opcional
      },
      "notes": "Primeira vez no salão"  // Opcional
    }
```
    
    **Retorna:**
    - Agendamento completo criado
    - Dados do cliente, serviço e profissional
    """
    
    logger.info(
        f"POST /public/salon/{slug}/appointments | "
        f"service_id={data.service_id}, "
        f"customer_phone={data.customer.phone}"
    )
    
    try:

        # Buscar salão
        salon = get_salon_by_slug_or_fail(db, slug)
        
        try:
            # Criar agendamento
            appointment = AppointmentService.create_public_appointment(
                db=db,
                salon_id=salon.id,
                data=data
            )
            
            # Retornar com relacionamentos carregados
            db.refresh(appointment)
            
            return appointment
            
        except Exception as e:
            logger.error(f"Erro ao criar agendamento: {e}", exc_info=True)

            # Determinar código de status apropriado
            if "não encontrado" in str(e).lower():
                status_code = status.HTTP_404_NOT_FOUND
            elif "não disponível" in str(e).lower() or "não está mais disponível" in str(e).lower():
                status_code = status.HTTP_409_CONFLICT
            else:
                status_code = status.HTTP_400_BAD_REQUEST
            
            raise HTTPException(
                status_code=status_code,
                detail=str(e)
            )
    
    except Exception as e:
        logger.warning(
            f"✗ Failed to create public appointment | "
            f"salon_slug={slug}, error={str(e)}"
        )
        raise