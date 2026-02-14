"""
Endpoints para gerenciamento de intervalos customizados (ProfessionalBreak).

Permite profissionais criarem e gerenciarem intervalos personalizados:
- Intervalos recorrentes (repetem semanalmente)
- Intervalos pontuais (data específica)

Validações incluem:
- Permissões do salão (allow_custom_breaks)
- Sobreposição de intervalos
- Conflitos com agendamentos existentes
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from typing import List

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.dependencies.auth import get_current_professional
from app.models import Professional
from app.schemas.professional_break import (
    RecurringBreakCreate,
    PonctualBreakCreate,
    ProfessionalBreakUpdate,
    ProfessionalBreakResponse,
    ProfessionalBreakListResponse,
)
from app.services.professional_break_service import ProfessionalBreakService
from app.core.exceptions import (
    PermissionDeniedException,
    ConflictException,
    InvalidOperationException,
)


router = APIRouter(prefix="/professionals/me/breaks", tags=["Professional Breaks"])


# ========== CRIAR INTERVALOS ==========

@router.post(
    "/recurring",
    response_model=ProfessionalBreakResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar intervalo recorrente",
    description="""
    Cria um intervalo recorrente que se repete semanalmente no dia da semana especificado.

    **Casos de Uso:**
    - Bloquear horário de almoço toda segunda-feira (12:00-13:00)
    - Reservar tempo para reuniões de equipe toda quarta-feira (15:00-16:00)
    - Bloquear manhãs de sexta-feira para tarefas administrativas (08:00-12:00)

    **Regras de Negócio:**
    1. **Permissão do Salão:** Salão deve ter `allow_custom_breaks=True` (exceto para profissionais OWNER)
    2. **Sem Sobreposição:** Não pode sobrepor horários com outros breaks do mesmo profissional
    3. **Sem Conflitos:** Não pode conflitar com agendamentos já confirmados
    4. **Horários Válidos:** `end_time` deve ser posterior a `start_time`

    **Autenticação:** Requer token JWT de professional válido
    """,
    responses={
        201: {
            "description": "Break criado com sucesso",
            "content": {
                "application/json": {
                    "example": {
                        "id": 1,
                        "professional_id": 42,
                        "break_type": "RECURRING",
                        "day_of_week": 0,
                        "break_date": None,
                        "start_time": "12:00:00",
                        "end_time": "13:00:00",
                        "is_active": True,
                        "reason": "Almoço",
                        "created_at": "2025-11-21T10:30:00Z",
                        "updated_at": "2025-11-21T10:30:00Z"
                    }
                }
            }
        },
        403: {
            "description": "Sem permissão (salão não permite breaks customizados)",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "Salão não permite intervalos customizados para profissionais. Entre em contato com o administrador."
                    }
                }
            }
        },
        409: {
            "description": "Conflito com break ou agendamento existente",
            "content": {
                "application/json": {
                    "examples": {
                        "overlap": {
                            "summary": "Sobreposição com outro break",
                            "value": {"detail": "Já existe intervalo configurado para este horário"}
                        },
                        "appointment": {
                            "summary": "Conflito com agendamento",
                            "value": {"detail": "Existe agendamento confirmado neste horário. Cancele o agendamento primeiro."}
                        }
                    }
                }
            }
        },
        422: {
            "description": "Erro de validação",
            "content": {
                "application/json": {
                    "example": {
                        "detail": [
                            {
                                "loc": ["body", "end_time"],
                                "msg": "Horário de fim deve ser posterior ao horário de início",
                                "type": "value_error"
                            }
                        ]
                    }
                }
            }
        }
    }
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def create_recurring_break(
    request: Request,
    data: RecurringBreakCreate,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional),
):
    """
    Cria um intervalo recorrente (semanal).

    **Exemplo de uso:**
    Profissional quer bloquear todas as segundas-feiras das 12h às 13h para almoço.

    **Validações:**
    - Salão deve ter `allow_custom_breaks=True` (exceto para OWNER)
    - Não pode sobrepor com outros breaks
    - Não pode conflitar com agendamentos existentes
    """
    try:
        break_obj = ProfessionalBreakService.create_recurring_break(
            db=db,
            professional_id=current_user.id,
            data=data
        )
        return break_obj
    except PermissionDeniedException as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e.detail)
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e.detail)
        )


@router.post(
    "/ponctual",
    response_model=ProfessionalBreakResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar intervalo pontual",
    description="""
    Cria um intervalo pontual que ocorre em uma data específica única.

    **Casos de Uso:**
    - Bloquear dia específico para consulta médica (15/11/2025 10:00-12:00)
    - Reservar horário para evento externo (20/12/2025 14:00-18:00)
    - Bloquear dia completo para férias pessoais (25/12/2025 08:00-18:00)

    **Regras de Negócio:**
    1. **Permissão do Salão:** Salão deve ter `allow_custom_breaks=True` (exceto para profissionais OWNER)
    2. **Data Futura:** Data não pode ser no passado
    3. **Sem Conflitos:** Não pode conflitar com agendamentos já confirmados para aquela data
    4. **Horários Válidos:** `end_time` deve ser posterior a `start_time`

    **Autenticação:** Requer token JWT de professional válido
    """,
    responses={
        201: {
            "description": "Break criado com sucesso",
            "content": {
                "application/json": {
                    "example": {
                        "id": 2,
                        "professional_id": 42,
                        "break_type": "PONCTUAL",
                        "day_of_week": None,
                        "break_date": "2025-12-15",
                        "start_time": "10:00:00",
                        "end_time": "12:00:00",
                        "is_active": True,
                        "reason": "Consulta médica",
                        "created_at": "2025-11-21T10:30:00Z",
                        "updated_at": "2025-11-21T10:30:00Z"
                    }
                }
            }
        },
        403: {
            "description": "Sem permissão (salão não permite breaks customizados)",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "Salão não permite intervalos customizados para profissionais. Entre em contato com o administrador."
                    }
                }
            }
        },
        409: {
            "description": "Conflito com break ou agendamento existente",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "Existe agendamento confirmado neste horário. Cancele o agendamento primeiro."
                    }
                }
            }
        },
        422: {
            "description": "Erro de validação",
            "content": {
                "application/json": {
                    "examples": {
                        "past_date": {
                            "summary": "Data no passado",
                            "value": {
                                "detail": [
                                    {
                                        "loc": ["body", "break_date"],
                                        "msg": "Data não pode ser no passado",
                                        "type": "value_error"
                                    }
                                ]
                            }
                        },
                        "invalid_time": {
                            "summary": "Horário inválido",
                            "value": {
                                "detail": [
                                    {
                                        "loc": ["body", "end_time"],
                                        "msg": "Horário de fim deve ser posterior ao horário de início",
                                        "type": "value_error"
                                    }
                                ]
                            }
                        }
                    }
                }
            }
        }
    }
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def create_ponctual_break(
    request: Request,
    data: PonctualBreakCreate,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional),
):
    """
    Cria um intervalo pontual (data específica).

    **Exemplo de uso:**
    Profissional precisa bloquear dia 15/11/2025 das 10h às 12h para reunião.

    **Validações:**
    - Salão deve ter `allow_custom_breaks=True` (exceto para OWNER)
    - Data não pode ser no passado
    - Não pode conflitar com agendamentos existentes
    """
    try:
        break_obj = ProfessionalBreakService.create_ponctual_break(
            db=db,
            professional_id=current_user.id,
            data=data
        )
        return break_obj
    except PermissionDeniedException as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e.detail)
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e.detail)
        )


# ========== LISTAR INTERVALOS ==========

@router.get(
    "/",
    response_model=ProfessionalBreakListResponse,
    status_code=status.HTTP_200_OK,
    summary="Listar intervalos",
    description="""
    Retorna todos os intervalos (recorrentes e pontuais) do profissional autenticado.

    **Filtros Disponíveis:**
    - `include_inactive=false` (padrão): Retorna apenas intervalos ativos
    - `include_inactive=true`: Retorna todos os intervalos, incluindo desativados

    **Ordenação:**
    - Intervalos são ordenados por data de criação (mais recentes primeiro)
    - Recorrentes e pontuais são mesclados na mesma lista

    **Autenticação:** Requer token JWT de professional válido
    """,
    responses={
        200: {
            "description": "Lista de intervalos retornada com sucesso",
            "content": {
                "application/json": {
                    "example": {
                        "professional_id": 42,
                        "total": 3,
                        "breaks": [
                            {
                                "id": 1,
                                "professional_id": 42,
                                "break_type": "RECURRING",
                                "day_of_week": 0,
                                "break_date": None,
                                "start_time": "12:00:00",
                                "end_time": "13:00:00",
                                "is_active": True,
                                "reason": "Almoço",
                                "created_at": "2025-11-21T10:30:00Z",
                                "updated_at": "2025-11-21T10:30:00Z"
                            },
                            {
                                "id": 2,
                                "professional_id": 42,
                                "break_type": "PONCTUAL",
                                "day_of_week": None,
                                "break_date": "2025-12-15",
                                "start_time": "10:00:00",
                                "end_time": "12:00:00",
                                "is_active": True,
                                "reason": "Consulta médica",
                                "created_at": "2025-11-21T11:00:00Z",
                                "updated_at": "2025-11-21T11:00:00Z"
                            },
                            {
                                "id": 3,
                                "professional_id": 42,
                                "break_type": "RECURRING",
                                "day_of_week": 4,
                                "break_date": None,
                                "start_time": "08:00:00",
                                "end_time": "12:00:00",
                                "is_active": True,
                                "reason": "Reunião de equipe",
                                "created_at": "2025-11-21T11:15:00Z",
                                "updated_at": "2025-11-21T11:15:00Z"
                            }
                        ]
                    }
                }
            }
        }
    }
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def list_breaks(
    request: Request,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional),
):
    """
    Lista todos os intervalos do profissional autenticado.

    **Parâmetros:**
    - `include_inactive`: Se True, inclui intervalos desativados (padrão: False)

    **Retorna:**
    - Lista de intervalos (recorrentes e pontuais)
    - Total de intervalos
    """
    breaks = ProfessionalBreakService.list_breaks(
        db=db,
        professional_id=current_user.id,
        include_inactive=include_inactive
    )

    return ProfessionalBreakListResponse(
        professional_id=current_user.id,
        breaks=breaks,
        total=len(breaks)
    )


# ========== ATUALIZAR INTERVALO ==========

@router.put(
    "/{break_id}",
    response_model=ProfessionalBreakResponse,
    status_code=status.HTTP_200_OK,
    summary="Atualizar intervalo",
    description="""
    Atualiza um intervalo existente do profissional autenticado.

    **⚠️ LIMITAÇÕES:**
    Não é possível alterar:
    - `break_type` (RECURRING ↔ PONCTUAL)
    - `day_of_week` (para recorrentes)
    - `break_date` (para pontuais)

    Para mudar essas características, delete o intervalo e crie um novo.

    **Campos Atualizáveis:**
    - `start_time` - Novo horário de início
    - `end_time` - Novo horário de fim
    - `is_active` - Ativar/desativar intervalo
    - `reason` - Atualizar motivo

    **Casos de Uso:**
    - Ajustar horário de almoço de 12:00-13:00 para 12:30-13:30
    - Desativar temporariamente um intervalo recorrente (`is_active=false`)
    - Estender break pontual de 2h para 3h

    **Validações:**
    - Apenas o dono do intervalo pode atualizar
    - Não pode criar conflitos com outros intervalos
    - Não pode conflitar com agendamentos existentes
    - `end_time` deve ser posterior a `start_time`

    **Autenticação:** Requer token JWT de professional válido
    """,
    responses={
        200: {
            "description": "Break atualizado com sucesso",
            "content": {
                "application/json": {
                    "example": {
                        "id": 1,
                        "professional_id": 42,
                        "break_type": "RECURRING",
                        "day_of_week": 0,
                        "break_date": None,
                        "start_time": "12:30:00",
                        "end_time": "13:30:00",
                        "is_active": True,
                        "reason": "Almoço (atualizado)",
                        "created_at": "2025-11-21T10:30:00Z",
                        "updated_at": "2025-11-21T14:45:00Z"
                    }
                }
            }
        },
        403: {
            "description": "Sem permissão (break não pertence ao profissional)",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "Você não tem permissão para modificar este intervalo"
                    }
                }
            }
        },
        404: {
            "description": "Break não encontrado",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "Intervalo não encontrado"
                    }
                }
            }
        },
        409: {
            "description": "Conflito com outro break ou agendamento",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "Já existe intervalo configurado para este horário"
                    }
                }
            }
        },
        422: {
            "description": "Erro de validação",
            "content": {
                "application/json": {
                    "example": {
                        "detail": [
                            {
                                "loc": ["body", "end_time"],
                                "msg": "Horário de fim deve ser posterior ao horário de início",
                                "type": "value_error"
                            }
                        ]
                    }
                }
            }
        }
    }
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def update_break(
    request: Request,
    break_id: int,
    data: ProfessionalBreakUpdate,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional),
):
    """
    Atualiza um intervalo existente.

    **IMPORTANTE:** Não permite alterar tipo (break_type), dia da semana (day_of_week)
    ou data (break_date). Para mudar essas características, delete e crie novo.

    **Campos atualizáveis:**
    - start_time
    - end_time
    - is_active
    - reason

    **Validações:**
    - Apenas o dono do intervalo pode atualizar
    - Não pode criar conflitos com outros intervalos
    - Não pode conflitar com agendamentos existentes
    """
    try:
        break_obj = ProfessionalBreakService.update_break(
            db=db,
            break_id=break_id,
            data=data,
            professional_id=current_user.id
        )
        return break_obj
    except InvalidOperationException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e.detail)
        )
    except PermissionDeniedException as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e.detail)
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e.detail)
        )


# ========== DELETAR INTERVALO ==========

@router.delete(
    "/{break_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deletar intervalo",
    description="""
    Deleta (desativa) um intervalo do profissional autenticado.

    **💡 Soft Delete:**
    O intervalo é marcado como inativo (`is_active=false`), não é removido do banco.

    **Benefícios:**
    - Mantém histórico de intervalos passados
    - Permite auditoria e análise
    - Possibilita reativação futura via PUT (alterando `is_active=true`)

    **Comportamento:**
    - Intervalos inativos não bloqueiam mais agendamentos
    - Não aparecem em `GET /` por padrão (use `include_inactive=true` para vê-los)
    - Recorrentes desativados param de afetar semanas futuras

    **Validações:**
    - Apenas o dono do intervalo pode deletar

    **Autenticação:** Requer token JWT de professional válido
    """,
    responses={
        204: {
            "description": "Break deletado com sucesso (sem corpo de resposta)"
        },
        403: {
            "description": "Sem permissão (break não pertence ao profissional)",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "Você não tem permissão para deletar este intervalo"
                    }
                }
            }
        },
        404: {
            "description": "Break não encontrado",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "Intervalo não encontrado"
                    }
                }
            }
        }
    }
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def delete_break(
    request: Request,
    break_id: int,
    db: Session = Depends(get_db),
    current_user: Professional = Depends(get_current_professional),
):
    """
    Deleta (desativa) um intervalo.

    **Nota:** O intervalo é marcado como inativo (soft delete), não é removido do banco.

    **Validações:**
    - Apenas o dono do intervalo pode deletar
    """
    try:
        deleted = ProfessionalBreakService.delete_break(
            db=db,
            break_id=break_id,
            professional_id=current_user.id
        )

        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Intervalo não encontrado"
            )

        return None
    except PermissionDeniedException as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e.detail)
        )
