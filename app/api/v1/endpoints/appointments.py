# ============================================
# app/api/v1/endpoints/appointments.py
# ============================================
"""
Endpoints privados para gestão de agendamentos.

Rotas acessíveis APENAS com autenticação (JWT).
Usadas por profissionais do salão para gerenciar agendamentos.

Rotas:
- GET /appointments - Listar agendamentos (com filtros)
- GET /appointments/{appointment_id} - Buscar por ID
- POST /appointments - Criar agendamento interno
- PATCH /appointments/{appointment_id} - Atualizar agendamento
- POST /appointments/{appointment_id}/cancel - Cancelar
- PATCH /appointments/{appointment_id}/status - Atualizar status
- PATCH /appointments/{appointment_id}/check-in - Fazer check-in
- PATCH /appointments/{appointment_id}/no-show - Registrar não comparecimento
- GET /appointments/stats - Estatísticas
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status, Query
from sqlalchemy.orm import Session
from datetime import date
from typing import Optional

from app.core.database import get_db
from app.dependencies.auth import get_current_professional
from app.models import Professional, ProfessionalRole, AppointmentStatus
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentUpdate,
    AppointmentStatusUpdate,
    AppointmentCancel,
    AppointmentCheckIn,
    AppointmentNoShow,
    AppointmentResponse,
    AppointmentListResponse
)
from app.services.appointment_service import AppointmentService
from app.core.exceptions import InsufficientPermissionsException
from app.core.config import settings
from app.core.rate_limit import limiter

router = APIRouter(prefix="/appointments", tags=["Gestão de Agendamentos"])


# ================================================
# HELPER: VERIFICAR PERMISSÕES
# ================================================

def check_permission(
    current_user: Professional,
    required_roles: list[ProfessionalRole]
):
    """
    Verifica se usuário tem permissão necessária.
    
    Args:
        current_user: Profissional autenticado
        required_roles: Lista de roles permitidas
        
    Raises:
        HTTPException 403: Se não tem permissão
    """
    if current_user.role not in required_roles:
        raise InsufficientPermissionsException(
            f"Acesso negado. Apenas {', '.join([r.value for r in required_roles])} podem acessar este recurso."
        )

# ================================================
# GET /appointments - Listar
# ================================================

@router.get(
    "",
    response_model=AppointmentListResponse,
    summary="Listar agendamentos",
    description="""
    Lista agendamentos do salão com diversos filtros.
    
    **Filtros disponíveis:**
    - Data específica
    - Intervalo de datas (start_date, end_date)
    - Profissional específico
    - Cliente específico
    - Status
    
    **Paginação:**
    - limit: quantidade máxima de resultados
    - offset: quantos pular (para paginação)
    
    **Permissões:**
    - OWNER/ADMIN: Vê todos os agendamentos do salão
    - PROFESSIONAL: Vê apenas seus próprios agendamentos
    """
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def list_appointments(
    request: Request,
    appointment_date: Optional[date] = Query(None, description="Data específica"),
    start_date: Optional[date] = Query(None, description="Data inicial (intervalo)"),
    end_date: Optional[date] = Query(None, description="Data final (intervalo)"),
    professional_id: Optional[int] = Query(None, description="Filtrar por profissional"),
    customer_id: Optional[int] = Query(None, description="Filtrar por cliente"),
    status: Optional[AppointmentStatus] = Query(None, description="Filtrar por status"),
    limit: int = Query(100, ge=1, le=500, description="Limite de resultados"),
    offset: int = Query(0, ge=0, description="Offset para paginação"),
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Listar agendamentos com filtros.
    
    **Exemplos:**
    
    1. Agendamentos de hoje:
```
       GET /appointments?appointment_date=2025-10-20
```
    
    2. Agendamentos da semana:
```
       GET /appointments?start_date=2025-10-20&end_date=2025-10-26
```
    
    3. Meus agendamentos (profissional):
```
       GET /appointments?professional_id=2
```
    
    4. Agendamentos confirmados:
```
       GET /appointments?status=CONFIRMED
```
    """
    
    # Se é PROFESSIONAL, só pode ver seus próprios agendamentos
    if current_user.role == ProfessionalRole.PROFESSIONAL:
        if professional_id and professional_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Você só pode ver seus próprios agendamentos"
            )
        # Forçar filtro para seus agendamentos
        professional_id = current_user.id
    
    # Listar agendamentos
    result = AppointmentService.list_appointments(
        db=db,
        salon_id=current_user.salon_id,
        appointment_date=appointment_date,
        start_date=start_date,
        end_date=end_date,
        professional_id=professional_id,
        customer_id=customer_id,
        status=status,
        limit=limit,
        offset=offset
    )
    
    return AppointmentListResponse(
        total=result["total"],
        appointments=result["appointments"]
    )


# ================================================
# GET /appointments/{appointment_id} - Buscar por ID
# ================================================

@router.get(
    "/{appointment_id}",
    response_model=AppointmentResponse,
    summary="Buscar agendamento por ID",
    description="""
    Retorna detalhes completos de um agendamento específico.
    
    **Inclui:**
    - Dados do cliente
    - Dados do serviço
    - Dados do profissional
    - Status, horários, preço, etc
    
    **Permissões:**
    - OWNER/ADMIN: Pode ver qualquer agendamento
    - PROFESSIONAL: Só pode ver seus próprios agendamentos
    """
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_appointment(
    request: Request,
    appointment_id: int,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Buscar agendamento por ID.
    
    **Exemplo:**
```
    GET /appointments/42
```
    """
    
    # Buscar agendamento
    appointment = AppointmentService.get_appointment_by_id(
        db=db,
        appointment_id=appointment_id,
        salon_id=current_user.salon_id
    )
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agendamento não encontrado"
        )
    
    # Se é PROFESSIONAL, verificar se é seu agendamento
    if current_user.role == ProfessionalRole.PROFESSIONAL:
        if appointment.professional_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Você só pode ver seus próprios agendamentos"
            )
    
    return appointment


# ================================================
# POST /appointments - Criar (interno)
# ================================================

@router.post(
    "",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar agendamento (gestão interna)",
    description="""
    Cria agendamento através da gestão interna do salão.
    
    **Diferenças do endpoint público:**
    - Requer autenticação
    - Usa customer_id (cliente já cadastrado)
    - Permite mais flexibilidade (ex: agendar no passado para registro histórico)
    - Registra quem criou (auditoria)
    
    **Permissões:**
    - OWNER/ADMIN: Pode criar qualquer agendamento
    - PROFESSIONAL: Só pode criar seus próprios agendamentos
    """,
    responses={
        201: {"description": "Agendamento criado com sucesso"},
        400: {"description": "Dados inválidos"},
        403: {"description": "Sem permissão"},
        404: {"description": "Cliente ou serviço não encontrado"}
    }
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def create_appointment(
    request: Request,
    data: AppointmentCreate,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Criar agendamento internamente.
    
    **Body esperado:**
```json
    {
      "customer_id": 15,
      "service_id": 1,
      "professional_id": 2,  // Opcional
      "appointment_date": "2025-10-25",
      "appointment_time": "14:00",
      "notes": "Cliente preferencial"  // Opcional
    }
```
    
    **Use cases:**
    - Recepcionista agenda para cliente que ligou
    - Registrar agendamento antigo para histórico
    - Admin criando agendamento para outro profissional
    """
    
    # Verificar permissões
    check_permission(current_user, [
        ProfessionalRole.OWNER,
        ProfessionalRole.ADMIN,
        ProfessionalRole.PROFESSIONAL
    ])
    
    # Se é PROFESSIONAL, só pode criar para si mesmo
    if current_user.role == ProfessionalRole.PROFESSIONAL:
        if data.professional_id and data.professional_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Você só pode criar agendamentos para si mesmo"
            )
        # Forçar professional_id
        data.professional_id = current_user.id
    
    try:
        # Criar agendamento
        appointment = AppointmentService.create_appointment(
            db=db,
            salon_id=current_user.salon_id,
            data=data,
            created_by_professional_id=current_user.id
        )
        
        return appointment
        
    except Exception as e:
        # Determinar status code apropriado
        if "não encontrado" in str(e).lower():
            status_code = status.HTTP_404_NOT_FOUND
        elif "não disponível" in str(e).lower():
            status_code = status.HTTP_409_CONFLICT
        else:
            status_code = status.HTTP_400_BAD_REQUEST
        
        raise HTTPException(
            status_code=status_code,
            detail=str(e)
        )


# ================================================
# PATCH /appointments/{appointment_id} - Atualizar
# ================================================

@router.patch(
    "/{appointment_id}",
    response_model=AppointmentResponse,
    summary="Atualizar agendamento",
    description="""
    Atualiza dados de um agendamento existente.
    
    **Campos atualizáveis:**
    - Data e horário (reagendar)
    - Profissional
    - Observações
    
    **Validações:**
    - Não pode atualizar agendamento cancelado ou concluído
    - Se mudar data/hora, valida disponibilidade
    - Recalcula end_time automaticamente
    
    **Permissões:**
    - OWNER/ADMIN: Pode atualizar qualquer agendamento
    - PROFESSIONAL: Só pode atualizar seus próprios
    """
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def update_appointment(
    request: Request,
    appointment_id: int,
    data: AppointmentUpdate,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Atualizar agendamento.
    
    **Body esperado (todos campos opcionais):**
```json
    {
      "appointment_date": "2025-10-26",
      "appointment_time": "15:00",
      "professional_id": 3,
      "notes": "Cliente pediu para mudar horário"
    }
```
    
    **Use cases:**
    - Reagendar para outro dia/horário
    - Trocar profissional
    - Adicionar observações
    """
    
    # Verificar permissões
    check_permission(current_user, [
        ProfessionalRole.OWNER,
        ProfessionalRole.ADMIN,
        ProfessionalRole.PROFESSIONAL
    ])
    
    # Buscar agendamento
    appointment = AppointmentService.get_appointment_by_id(
        db=db,
        appointment_id=appointment_id,
        salon_id=current_user.salon_id
    )
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agendamento não encontrado"
        )
    
    # Se é PROFESSIONAL, verificar se é seu agendamento
    if current_user.role == ProfessionalRole.PROFESSIONAL:
        if appointment.professional_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Você só pode atualizar seus próprios agendamentos"
            )
    
    try:
        # Atualizar
        updated = AppointmentService.update_appointment(
            db=db,
            appointment_id=appointment_id,
            salon_id=current_user.salon_id,
            data=data
        )
        
        return updated
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ================================================
# POST /appointments/{appointment_id}/cancel - Cancelar
# ================================================

@router.post(
    "/{appointment_id}/cancel",
    response_model=AppointmentResponse,
    summary="Cancelar agendamento",
    description="""
    Cancela um agendamento existente.
    
    **Efeitos:**
    - Muda status para CANCELLED
    - Registra motivo do cancelamento
    - Registra timestamp e quem cancelou
    - Libera horário para novos agendamentos
    
    **Validações:**
    - Não pode cancelar agendamento já cancelado
    - Não pode cancelar agendamento já concluído
    
    **Permissões:**
    - OWNER/ADMIN: Pode cancelar qualquer agendamento
    - PROFESSIONAL: Só pode cancelar seus próprios
    """
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def cancel_appointment(
    request: Request,
    appointment_id: int,
    data: AppointmentCancel,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Cancelar agendamento.
    
    **Body esperado:**
```json
    {
      "cancellation_reason": "Cliente solicitou cancelamento por telefone"
    }
```
    
    **Use cases:**
    - Cliente ligou para cancelar
    - Profissional ficou doente
    - Salão fechou inesperadamente
    """
    
    # Verificar permissões
    check_permission(current_user, [
        ProfessionalRole.OWNER,
        ProfessionalRole.ADMIN,
        ProfessionalRole.PROFESSIONAL
    ])
    
    # Buscar agendamento
    appointment = AppointmentService.get_appointment_by_id(
        db=db,
        appointment_id=appointment_id,
        salon_id=current_user.salon_id
    )
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agendamento não encontrado"
        )
    
    # Se é PROFESSIONAL, verificar se é seu agendamento
    if current_user.role == ProfessionalRole.PROFESSIONAL:
        if appointment.professional_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Você só pode cancelar seus próprios agendamentos"
            )
    
    try:
        # Cancelar
        cancelled = AppointmentService.cancel_appointment(
            db=db,
            appointment_id=appointment_id,
            salon_id=current_user.salon_id,
            data=data,
            cancelled_by_professional_id=current_user.id
        )
        
        return cancelled
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ================================================
# PATCH /appointments/{appointment_id}/status - Atualizar Status
# ================================================

@router.patch(
    "/{appointment_id}/status",
    response_model=AppointmentResponse,
    summary="Atualizar status do agendamento",
    description="""
    Atualiza apenas o status do agendamento.
    
    **Status possíveis:**
    - CONFIRMED: Confirmado (padrão na criação)
    - COMPLETED: Serviço realizado
    - NO_SHOW: Cliente não compareceu
    - CANCELLED: Cancelado (use endpoint /cancel preferível)
    
    **Use cases:**
    - Marcar como concluído após atendimento
    - Marcar como no-show se cliente não apareceu
    
    **Permissões:**
    - OWNER/ADMIN: Pode atualizar qualquer agendamento
    - PROFESSIONAL: Só pode atualizar seus próprios
    """
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def update_appointment_status(
    request: Request,
    appointment_id: int,
    data: AppointmentStatusUpdate,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Atualizar status do agendamento.
    
    **Body esperado:**
```json
    {
      "status": "COMPLETED",
      "notes": "Serviço realizado com sucesso"  // Opcional
    }
```
    
    **Exemplos:**
    
    1. Marcar como concluído:
```json
       {"status": "COMPLETED"}
```
    
    2. Marcar como no-show:
```json
       {"status": "NO_SHOW", "notes": "Cliente não compareceu"}
```
    """
    
    # Verificar permissões
    check_permission(current_user, [
        ProfessionalRole.OWNER,
        ProfessionalRole.ADMIN,
        ProfessionalRole.PROFESSIONAL
    ])
    
    # Buscar agendamento
    appointment = AppointmentService.get_appointment_by_id(
        db=db,
        appointment_id=appointment_id,
        salon_id=current_user.salon_id
    )
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agendamento não encontrado"
        )
    
    # Se é PROFESSIONAL, verificar se é seu agendamento
    if current_user.role == ProfessionalRole.PROFESSIONAL:
        if appointment.professional_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Você só pode atualizar status dos seus próprios agendamentos"
            )
    
    try:
        # Atualizar status
        updated = AppointmentService.update_status(
            db=db,
            appointment_id=appointment_id,
            salon_id=current_user.salon_id,
            data=data
        )
        
        return updated
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ================================================
# PATCH /appointments/{appointment_id}/check-in - Check-in
# ================================================

@router.patch(
    "/{appointment_id}/check-in",
    response_model=AppointmentResponse,
    summary="Fazer check-in do agendamento",
    description="""
    Confirma o comparecimento do cliente e marca agendamento como COMPLETED.

    **Validações:**
    - Agendamento deve estar com status CONFIRMED
    - Não permite check-in de agendamentos cancelados ou no-show
    - Não permite check-in duplicado (já COMPLETED)
    - Profissional só pode fazer check-in dos próprios agendamentos
    - Check-in só é permitido 15 minutos antes do horário agendado

    **Comportamento:**
    - Altera status para COMPLETED
    - Registra timestamp do check-in
    - Registra qual profissional fez o check-in
    - Permite adicionar observações opcionais

    **Permissões:**
    - PROFESSIONAL: Só pode fazer check-in dos próprios agendamentos
    - ADMIN/OWNER: Pode fazer check-in de qualquer agendamento do salão
    """
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def check_in_appointment(
    request: Request,
    appointment_id: int,
    data: AppointmentCheckIn,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Fazer check-in de agendamento (confirmar comparecimento).

    **Body esperado:**
```json
    {
      "notes": "Cliente chegou no horário"  // Opcional
    }
```

    **Exemplos:**

    1. Check-in simples (sem observações):
```json
       {}
```

    2. Check-in com observação:
```json
       {"notes": "Cliente chegou 5 minutos atrasado"}
```
    """

    # Verificar permissões
    check_permission(current_user, [
        ProfessionalRole.OWNER,
        ProfessionalRole.ADMIN,
        ProfessionalRole.PROFESSIONAL
    ])

    try:
        # Fazer check-in
        checked_in = AppointmentService.check_in_appointment(
            db=db,
            appointment_id=appointment_id,
            salon_id=current_user.salon_id,
            professional_id=current_user.id,
            notes=data.notes
        )

        return checked_in

    except Exception as e:
        # Traduzir erro para HTTP status apropriado
        error_msg = str(e)

        if "não encontrado" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_msg
            )
        elif any(word in error_msg.lower() for word in ["não é possível", "só pode", "permissão", "já está marcado"]):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=error_msg
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_msg
            )


@router.patch(
    "/{appointment_id}/no-show",
    response_model=AppointmentResponse,
    summary="Registrar não comparecimento (no-show)",
    description="""
    Registra que o cliente não compareceu ao agendamento.

    **Validações:**
    - Agendamento deve estar com status CONFIRMED
    - Não permite registrar no-show de agendamentos cancelados ou já concluídos
    - Não permite registrar no-show duplicado (já NO_SHOW)
    - PROFESSIONAL só pode registrar no-show dos próprios agendamentos
    - ADMIN/OWNER podem registrar no-show de qualquer agendamento
    - Sem validação de tempo (pode registrar a qualquer momento)

    **Comportamento:**
    - Altera status para NO_SHOW
    - Registra timestamp do registro
    - Registra qual profissional fez o registro
    - Permite adicionar observações opcionais

    **Permissões:**
    - PROFESSIONAL: Só pode registrar no-show dos próprios agendamentos
    - ADMIN/OWNER: Podem registrar no-show de qualquer agendamento do salão
    """
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def register_no_show_appointment(
    request: Request,
    appointment_id: int,
    data: AppointmentNoShow,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Registrar não comparecimento de agendamento.

    **Body esperado:**
```json
    {
      "notes": "Cliente não compareceu e não avisou"  // Opcional
    }
```

    **Exemplos:**

    1. No-show simples (sem observações):
```json
       {}
```

    2. No-show com observação:
```json
       {"notes": "Cliente não atendeu ligações de confirmação"}
```
    """

    # Verificar permissões
    check_permission(current_user, [
        ProfessionalRole.OWNER,
        ProfessionalRole.ADMIN,
        ProfessionalRole.PROFESSIONAL
    ])

    try:
        # Registrar no-show
        no_show_registered = AppointmentService.register_no_show(
            db=db,
            appointment_id=appointment_id,
            salon_id=current_user.salon_id,
            professional_id=current_user.id,
            professional_role=current_user.role.value,
            notes=data.notes
        )

        return no_show_registered

    except Exception as e:
        # Traduzir erro para HTTP status apropriado
        error_msg = str(e)

        if "não encontrado" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_msg
            )
        elif any(word in error_msg.lower() for word in ["não é possível", "só pode", "permissão", "já está marcado"]):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=error_msg
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_msg
            )


# ================================================
# GET /appointments/stats - Estatísticas
# ================================================

@router.get(
    "/stats",
    summary="Obter estatísticas de agendamentos",
    description="""
    Retorna estatísticas agregadas de agendamentos.
    
    **Métricas:**
    - Total de agendamentos no período
    - Agrupamento por status
    - Receita total (apenas COMPLETED)
    
    **Filtros:**
    - start_date: Data inicial (obrigatório)
    - end_date: Data final (obrigatório)
    
    **Permissões:**
    - Apenas OWNER e ADMIN
    """,
    responses={
        200: {
            "description": "Estatísticas calculadas",
            "content": {
                "application/json": {
                    "example": {
                        "total": 45,
                        "by_status": {
                            "CONFIRMED": 12,
                            "COMPLETED": 28,
                            "CANCELLED": 4,
                            "NO_SHOW": 1
                        },
                        "revenue": "1400.00"
                    }
                }
            }
        }
    }
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_appointment_stats(
    request: Request,
    start_date: date = Query(..., description="Data inicial"),
    end_date: date = Query(..., description="Data final"),
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Obter estatísticas de agendamentos.
    
    **Exemplo:**
```
    GET /appointments/stats?start_date=2025-10-01&end_date=2025-10-31
```
    
    **Use case:**
    - Dashboard administrativo
    - Relatórios mensais
    - Análise de performance
    """
    
    # Apenas OWNER e ADMIN podem ver estatísticas
    check_permission(current_user, [
        ProfessionalRole.OWNER,
        ProfessionalRole.ADMIN
    ])
    
    # Validar datas
    if end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_date deve ser maior ou igual a start_date"
        )
    
    # Calcular estatísticas
    stats = AppointmentService.get_appointment_stats(
        db=db,
        salon_id=current_user.salon_id,
        start_date=start_date,
        end_date=end_date
    )
    
    return stats