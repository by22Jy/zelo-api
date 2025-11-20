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

from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.core.database import get_db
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
    Cria um intervalo recorrente (semanal).

    **Exemplo de uso:**
    Profissional quer bloquear todas as segundas-feiras das 12h às 13h para almoço.

    **Validações:**
    - Salão deve ter `allow_custom_breaks=True` (exceto para OWNER)
    - Não pode sobrepor com outros breaks
    - Não pode conflitar com agendamentos existentes
    """,
    responses={
        201: {"description": "Break criado com sucesso"},
        403: {"description": "Sem permissão (salão não permite breaks customizados)"},
        409: {"description": "Conflito com break ou agendamento existente"}
    }
)
def create_recurring_break(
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
    Cria um intervalo pontual (data específica).

    **Exemplo de uso:**
    Profissional precisa bloquear dia 15/11/2025 das 10h às 12h para reunião.

    **Validações:**
    - Salão deve ter `allow_custom_breaks=True` (exceto para OWNER)
    - Data não pode ser no passado
    - Não pode conflitar com agendamentos existentes
    """,
    responses={
        201: {"description": "Break criado com sucesso"},
        403: {"description": "Sem permissão (salão não permite breaks customizados)"},
        409: {"description": "Conflito com break ou agendamento existente"},
        422: {"description": "Validação falhou (ex: data no passado)"}
    }
)
def create_ponctual_break(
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
    Lista todos os intervalos do profissional autenticado.

    **Parâmetros:**
    - `include_inactive`: Se True, inclui intervalos desativados (padrão: False)

    **Retorna:**
    - Lista de intervalos (recorrentes e pontuais)
    - Total de intervalos
    - Professional ID
    """,
    responses={
        200: {"description": "Lista de intervalos retornada com sucesso"}
    }
)
def list_breaks(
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
    """,
    responses={
        200: {"description": "Break atualizado com sucesso"},
        403: {"description": "Sem permissão (break não pertence ao profissional)"},
        404: {"description": "Break não encontrado"},
        409: {"description": "Conflito com outro break ou agendamento"}
    }
)
def update_break(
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
    Deleta (desativa) um intervalo.

    **Nota:** O intervalo é marcado como inativo (soft delete), não é removido do banco.
    Isso permite manter histórico e possível reativação futura.

    **Validações:**
    - Apenas o dono do intervalo pode deletar
    """,
    responses={
        204: {"description": "Break deletado com sucesso"},
        403: {"description": "Sem permissão (break não pertence ao profissional)"},
        404: {"description": "Break não encontrado"}
    }
)
def delete_break(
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
