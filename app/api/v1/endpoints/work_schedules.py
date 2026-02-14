# app/api/endpoints/work_schedule.py
"""
Endpoints para gerenciamento de horários de trabalho (WorkSchedule).

Rotas para criar, listar, atualizar e deletar horários de profissionais.
"""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session
from typing import List

from app.core.database import get_db
from app.services.professional_service import ProfessionalService
from app.dependencies.auth import get_current_professional
from app.models import Professional, ProfessionalRole
from app.schemas.work_schedule import (
    WorkScheduleCreate,
    WorkScheduleUpdate,
    WorkScheduleResponse,
    WorkScheduleBulkCreate,
    WorkScheduleWeekResponse,
)
from app.services.work_schedule_service import WorkScheduleService
from app.core.exceptions import (
    InsufficientPermissionsException,
    WorkScheduleNotFoundException,
)
from app.core.config import settings
from app.core.rate_limit import limiter


router = APIRouter(prefix="/work-schedules", tags=["Horários de Trabalho"])


# ========== CRIAR HORÁRIOS ==========

@router.post(
    "/",
    response_model=WorkScheduleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar horário de trabalho",
    description="Cria um novo horário de trabalho para o profissional autenticado"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def create_work_schedule(
    request: Request,
    data: WorkScheduleCreate,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Cria um horário de trabalho para o dia especificado.

    - **day_of_week**: 0=segunda, 1=terça, ..., 6=domingo
    - **start_time**: Horário de início do expediente
    - **end_time**: Horário de fim do expediente
    - **is_available**: Se o profissional trabalha neste dia

    NOTA: Intervalos agora são gerenciados via ProfessionalBreak.
          Use os endpoints /professionals/me/breaks para gerenciar intervalos.

    Regras:
    - Não pode ter dois horários no mesmo dia
    - Horário de fim deve ser após o início
    """
    schedule = WorkScheduleService.create_schedule(
        db=db,
        professional_id=current_user.id,
        data=data
    )
    
    return schedule


@router.post(
    "/bulk",
    response_model=List[WorkScheduleResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Criar múltiplos horários",
    description="Cria vários horários de uma vez (útil para definir a semana completa)"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def create_bulk_work_schedules(
    request: Request,
    data: WorkScheduleBulkCreate,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Cria múltiplos horários de trabalho em uma única requisição.
    
    Útil para definir a semana completa de trabalho de uma só vez.
    
    - Máximo de 7 horários (um por dia da semana)
    - Não pode ter dias duplicados
    - Mesmas regras de validação dos horários individuais
    """
    schedules = WorkScheduleService.create_bulk_schedules(
        db=db,
        professional_id=current_user.id,
        data=data
    )
    
    return schedules


# ========== LISTAR HORÁRIOS ==========

@router.get(
    "/me",
    response_model=List[WorkScheduleResponse],
    summary="Listar meus horários",
    description="Lista todos os horários de trabalho do profissional autenticado"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def list_my_work_schedules(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Retorna todos os horários de trabalho do profissional autenticado,
    ordenados por dia da semana.
    """
    schedules = WorkScheduleService.get_schedules_by_professional(
        db=db,
        professional_id=current_user.id
    )
    
    return schedules


@router.get(
    "/me/week",
    response_model=WorkScheduleWeekResponse,
    summary="Visualizar semana completa",
    description="Retorna todos os horários organizados em formato de semana"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_my_week_schedule(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Retorna a semana completa de horários do profissional,
    incluindo resumo formatado.
    """
    schedules = WorkScheduleService.get_schedules_by_professional(
        db=db,
        professional_id=current_user.id
    )
    
    return {
        "professional_id": current_user.id,
        "schedules": schedules
    }


@router.get(
    "/me/day/{day_of_week}",
    response_model=WorkScheduleResponse,
    summary="Buscar horário de um dia específico",
    description="Retorna o horário de trabalho de um dia da semana específico"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_schedule_by_day(
    request: Request,
    day_of_week: int,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Busca o horário de trabalho de um dia específico.
    
    - **day_of_week**: 0=segunda, 1=terça, ..., 6=domingo
    """
    
    schedule = WorkScheduleService.get_schedule_by_day(
        db=db,
        professional_id=current_user.id,
        day_of_week=day_of_week
    )
    
    if not schedule:
        raise WorkScheduleNotFoundException(
            f"Horário não encontrado para o dia {day_of_week}"
        )
    
    return schedule


@router.get("/me/summary",
    summary="Resumo da semana",
    description="Retorna resumo formatado de todos os horários da semana"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_week_summary(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
        Retorna resumo formatado de todos os horários.

        Exemplo de resposta:
    ```json
        {
            "0": "Segunda-feira: 08:00 - 18:00",
            "1": "Terça-feira: 08:00 - 18:00",
            ...
        }
    """
    schedules = WorkScheduleService.get_schedules_by_professional(
        db=db,
        professional_id=current_user.id
    )

    summary = WorkScheduleService.get_week_summary(schedules)
    return summary

@router.get(
"/me/available-slots/{day_of_week}",
summary="Horários disponíveis do dia",
description="Retorna lista de slots disponíveis para agendamento")
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_available_slots(
    request: Request,
    day_of_week: int,
    slot_duration: int = 30,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Retorna lista de horários disponíveis para agendamento no dia.
    - **day_of_week**: 0=segunda, 1=terça, ..., 6=domingo
    - **slot_duration**: Duração de cada slot em minutos (padrão: 30)

    Retorna apenas horários dentro do expediente e fora do intervalo.
    """

    schedule = WorkScheduleService.get_schedule_by_day(
        db=db,
        professional_id=current_user.id,
        day_of_week=day_of_week
    )

    if not schedule:
        raise WorkScheduleNotFoundException(
            f"Horário não encontrado para o dia {day_of_week}"
        )

    slots = WorkScheduleService.get_available_time_slots(
        schedule=schedule,
        slot_duration_minutes=slot_duration
    )

    return {
        "day_of_week": day_of_week,
        "day_name": WorkScheduleService.get_weekday_name(day_of_week),
        "slot_duration_minutes": slot_duration,
        "available_slots": [slot.strftime("%H:%M") for slot in slots],
        "total_slots": len(slots)
    }

# ========== LISTAR HORÁRIOS DE OUTROS PROFISSIONAIS ==========
@router.get(
"/professional/{professional_id}",
response_model=List[WorkScheduleResponse],
summary="Listar horários de outro profissional",
description="Lista horários de trabalho de outro profissional do mesmo salão"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def list_professional_schedules(
    request: Request,
    professional_id: int,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Lista horários de outro profissional do mesmo salão.
    Apenas OWNER/ADMIN podem ver horários de outros profissionais.
    """

    # Validar permissões
    if current_user.role not in [ProfessionalRole.OWNER, ProfessionalRole.ADMIN]:
        if current_user.id != professional_id:
            raise InsufficientPermissionsException(
                "Você não tem permissão para ver horários de outros profissionais"
            )

    # Buscar profissional
    professional = ProfessionalService.get_professional_by_id_or_fail(db, professional_id)

    # Validar que pertence ao mesmo salão
    if professional.salon_id != current_user.salon_id:
        raise InsufficientPermissionsException(
            "Este profissional não pertence ao seu salão"
        )

    schedules = WorkScheduleService.get_schedules_by_professional(
        db=db,
        professional_id=professional_id
    )

    return schedules

# ========== ATUALIZAR HORÁRIOS ==========

@router.put("/{schedule_id}",
    response_model=WorkScheduleResponse,
    summary="Atualizar horário",
    description="Atualiza um horário de trabalho existente"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def update_work_schedule(
    request: Request,
    schedule_id: int,
    data: WorkScheduleUpdate,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Atualiza um horário de trabalho existente.
    - Todos os campos são opcionais
    - Apenas o profissional dono do horário pode atualizar
    - Mesmas regras de validação da criação
    """
    schedule = WorkScheduleService.update_schedule(
        db=db,
        schedule_id=schedule_id,
        data=data,
        professional_id=current_user.id
    )

    return schedule

@router.patch("/{schedule_id}/toggle-availability",
    response_model=WorkScheduleResponse,
    summary="Ativar/desativar dia",
    description="Alterna disponibilidade de um dia específico"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def toggle_schedule_availability(
    request: Request,
    schedule_id: int,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Alterna o status is_available de um horário.
    Útil para marcar dias de folga sem deletar o horário configurado.
    """
    schedule = WorkScheduleService.get_schedule_by_id_or_fail(db, schedule_id)

    # Validar que pertence ao profissional
    if schedule.professional_id != current_user.id:
        raise InsufficientPermissionsException(
            "Você não pode modificar horários de outros profissionais"
        )

    # Alternar disponibilidade
    schedule.is_available = not schedule.is_available
    db.commit()
    db.refresh(schedule)

    return schedule

# ========== DELETAR HORÁRIOS ==========
@router.delete("/{schedule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deletar horário",
    description="Remove um horário de trabalho"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def delete_work_schedule(
    request: Request,
    schedule_id: int,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Deleta um horário de trabalho específico.
    Apenas o profissional dono do horário pode deletar.
    """
    WorkScheduleService.delete_schedule(
        db=db,
        schedule_id=schedule_id,
        professional_id=current_user.id
    )

    return {
        "message": "Horário deletado com sucesso",
        "schedule_id": schedule_id
    }

@router.delete("/me/all",
    status_code=status.HTTP_200_OK,
    summary="Deletar todos os horários",
    description="Remove todos os horários de trabalho do profissional"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def delete_all_my_schedules(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Deleta todos os horários de trabalho do profissional autenticado.
    Use com cuidado! Esta ação não pode ser desfeita.
    """
    deleted_count = WorkScheduleService.delete_all_schedules(
        db=db,
        professional_id=current_user.id
    )

    return {
        "message": f"{deleted_count} horário(s) deletado(s) com sucesso",
        "deleted_count": deleted_count
    }

# ========== ENDPOINTS ADMINISTRATIVOS ==========
@router.post("/professional/{professional_id}",
    response_model=WorkScheduleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="[ADMIN] Criar horário para profissional",
    description="Permite OWNER/ADMIN criar horário para outro profissional"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def admin_create_schedule(
    request: Request,
    professional_id: int,
    data: WorkScheduleCreate,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Cria horário de trabalho para outro profissional.
    Apenas OWNER/ADMIN podem usar este endpoint.
    """
    from app.services.professional_service import ProfessionalService

    # Validar permissões
    if current_user.role not in [ProfessionalRole.OWNER, ProfessionalRole.ADMIN]:
        raise InsufficientPermissionsException(
            "Apenas administradores podem criar horários para outros profissionais"
        )

    # Validar que profissional existe e pertence ao mesmo salão
    professional = ProfessionalService.get_professional_by_id_or_fail(db, professional_id)

    if professional.salon_id != current_user.salon_id:
        raise InsufficientPermissionsException(
            "Este profissional não pertence ao seu salão"
        )

    schedule = WorkScheduleService.create_schedule(
        db=db,
        professional_id=professional_id,
        data=data
    )

    return schedule

@router.delete("/professional/{professional_id}/all",
    status_code=status.HTTP_200_OK,
    summary="[ADMIN] Deletar todos os horários de um profissional",
    description="Permite OWNER/ADMIN deletar todos os horários de outro profissional"
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def admin_delete_all_schedules(
    request: Request,
    professional_id: int,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional)
):
    """
    Deleta todos os horários de outro profissional.
    Apenas OWNER/ADMIN podem usar este endpoint.
    """
    from app.services.professional_service import ProfessionalService

    # Validar permissões
    if current_user.role not in [ProfessionalRole.OWNER, ProfessionalRole.ADMIN]:
        raise InsufficientPermissionsException(
            "Apenas administradores podem deletar horários de outros profissionais"
        )

    # Validar que profissional existe e pertence ao mesmo salão
    professional = ProfessionalService.get_professional_by_id_or_fail(db, professional_id)

    if professional.salon_id != current_user.salon_id:
        raise InsufficientPermissionsException(
            "Este profissional não pertence ao seu salão"
        )

    deleted_count = WorkScheduleService.delete_all_schedules(
        db=db,
        professional_id=professional_id
    )

    return {
        "message": f"{deleted_count} horário(s) deletado(s) com sucesso",
        "deleted_count": deleted_count,
        "professional_id": professional_id
    }