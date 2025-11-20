# Fase 5: APIs e Testes Completos
## Endpoints, Documentação e Cobertura de Testes

**Duração Estimada:** 3-4 dias
**Objetivo:** Sistema 100% funcional e testado

---

## 🎯 Objetivos

1. ✅ Criar endpoints para gerenciar `ProfessionalBreak`
2. ✅ Atualizar documentação da API (OpenAPI/Swagger)
3. ✅ Migrar testes existentes (break_start/end → ProfessionalBreak)
4. ✅ Criar novos testes completos
5. ✅ Testes E2E end-to-end
6. ✅ **100% dos testes passando**

---

## 📦 Deliverables

### 1. API Endpoints

#### app/api/v1/endpoints/professional_breaks.py (NOVO)

```python
# app/api/v1/endpoints/professional_breaks.py
"""Endpoints para gerenciar intervalos customizados."""

from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.db.database import get_db
from app.dependencies.auth import get_current_professional
from app.models import Professional
from app.schemas.professional_break import (
    RecurringBreakCreate,
    PonctualBreakCreate,
    ProfessionalBreakUpdate,
    ProfessionalBreakResponse,
    ProfessionalBreakListResponse
)
from app.services.professional_break_service import ProfessionalBreakService
from app.core.exceptions import (
    ConflictException,
    PermissionDeniedException,
    InvalidOperationException
)

router = APIRouter(prefix="/breaks", tags=["Professional Breaks"])


@router.post(
    "/recurring",
    response_model=ProfessionalBreakResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar intervalo recorrente"
)
def create_recurring_break(
    data: RecurringBreakCreate,
    db: Session = Depends(get_db),
    current_professional: Professional = Depends(get_current_professional)
):
    """
    Cria intervalo recorrente (padrão semanal).

    Exemplo: "Toda segunda das 12-13h".
    """
    try:
        break_obj = ProfessionalBreakService.create_recurring_break(
            db, current_professional.id, data
        )
        return break_obj
    except PermissionDeniedException as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post(
    "/ponctual",
    response_model=ProfessionalBreakResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar intervalo pontual"
)
def create_ponctual_break(
    data: PonctualBreakCreate,
    db: Session = Depends(get_db),
    current_professional: Professional = Depends(get_current_professional)
):
    """
    Cria intervalo pontual (data específica).

    Exemplo: "15/11/2025 das 10-12h".
    """
    try:
        break_obj = ProfessionalBreakService.create_ponctual_break(
            db, current_professional.id, data
        )
        return break_obj
    except PermissionDeniedException as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get(
    "",
    response_model=ProfessionalBreakListResponse,
    summary="Listar intervalos"
)
def list_breaks(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    current_professional: Professional = Depends(get_current_professional)
):
    """Lista todos os intervalos do profissional."""
    breaks = ProfessionalBreakService.list_breaks(
        db, current_professional.id, include_inactive
    )
    return {
        "professional_id": current_professional.id,
        "breaks": breaks,
        "total": len(breaks)
    }


@router.put(
    "/{break_id}",
    response_model=ProfessionalBreakResponse,
    summary="Atualizar intervalo"
)
def update_break(
    break_id: int,
    data: ProfessionalBreakUpdate,
    db: Session = Depends(get_db),
    current_professional: Professional = Depends(get_current_professional)
):
    """Atualiza intervalo existente."""
    try:
        break_obj = ProfessionalBreakService.update_break(
            db, break_id, data, current_professional.id
        )
        return break_obj
    except InvalidOperationException as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionDeniedException as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.delete(
    "/{break_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deletar intervalo"
)
def delete_break(
    break_id: int,
    db: Session = Depends(get_db),
    current_professional: Professional = Depends(get_current_professional)
):
    """Deleta (desativa) intervalo."""
    try:
        ProfessionalBreakService.delete_break(
            db, break_id, current_professional.id
        )
        return None
    except PermissionDeniedException as e:
        raise HTTPException(status_code=403, detail=str(e))
```

#### Registrar Router

```python
# app/api/v1/api.py

from app.api.v1.endpoints import professional_breaks

api_router.include_router(
    professional_breaks.router,
    prefix="/professionals/me/breaks"
)
```

---

### 2. Testes de Integração

#### tests/integration/test_professional_breaks.py (NOVO)

```python
"""Testes de integração para ProfessionalBreak."""
import pytest
from datetime import time, date, timedelta

def test_create_recurring_break(client, auth_headers, professional):
    """Testa criação de intervalo recorrente."""
    data = {
        "break_type": "RECURRING",
        "day_of_week": 0,  # Segunda
        "start_time": "12:00:00",
        "end_time": "13:00:00",
        "reason": "Almoço"
    }

    response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=data,
        headers=auth_headers
    )

    assert response.status_code == 201
    data = response.json()
    assert data["break_type"] == "RECURRING"
    assert data["day_of_week"] == 0


def test_create_ponctual_break(client, auth_headers, professional):
    """Testa criação de intervalo pontual."""
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    data = {
        "break_type": "PONCTUAL",
        "break_date": tomorrow,
        "start_time": "10:00:00",
        "end_time": "12:00:00",
        "reason": "Reunião"
    }

    response = client.post(
        "/api/v1/professionals/me/breaks/ponctual",
        json=data,
        headers=auth_headers
    )

    assert response.status_code == 201
    data = response.json()
    assert data["break_type"] == "PONCTUAL"


def test_cannot_create_overlapping_breaks(client, auth_headers, professional):
    """Valida que não permite breaks sobrepostos."""
    # Criar primeiro break: 12-13h
    data1 = {
        "break_type": "RECURRING",
        "day_of_week": 0,
        "start_time": "12:00:00",
        "end_time": "13:00:00"
    }
    client.post("/api/v1/professionals/me/breaks/recurring",
                json=data1, headers=auth_headers)

    # Tentar criar segundo overlapping: 12:30-13:30
    data2 = {
        "break_type": "RECURRING",
        "day_of_week": 0,
        "start_time": "12:30:00",
        "end_time": "13:30:00"
    }
    response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=data2,
        headers=auth_headers
    )

    assert response.status_code == 409  # Conflict
    assert "já existe intervalo" in response.json()["detail"].lower()


def test_cannot_create_break_with_appointments(
    client, auth_headers, professional, create_appointment_helper
):
    """Valida que não permite criar break se houver agendamentos."""
    # Criar agendamento para próxima segunda 10-11h
    next_monday = date.today() + timedelta(days=(7 - date.today().weekday()))
    create_appointment_helper(
        professional, next_monday, time(10, 0), duration=60
    )

    # Tentar criar break que conflita: 10-12h
    data = {
        "break_type": "RECURRING",
        "day_of_week": 0,  # Segunda
        "start_time": "10:00:00",
        "end_time": "12:00:00"
    }

    response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=data,
        headers=auth_headers
    )

    assert response.status_code == 409
    assert "agendamento" in response.json()["detail"].lower()


def test_cannot_create_without_salon_permission(
    client, auth_headers_professional, professional, db
):
    """Valida permissão do salão."""
    # Desabilitar permissão
    professional.salon.allow_custom_breaks = False
    db.commit()

    data = {
        "break_type": "RECURRING",
        "day_of_week": 0,
        "start_time": "12:00:00",
        "end_time": "13:00:00"
    }

    response = client.post(
        "/api/v1/professionals/me/breaks/recurring",
        json=data,
        headers=auth_headers_professional  # Profissional comum (não OWNER)
    )

    assert response.status_code == 403


# ... mais ~30 testes
```

---

### 3. Migração de Testes Existentes

#### Exemplo: test_availability.py

**ANTES:**
```python
def test_availability_excludes_break_time(client, professional, service):
    # Criar work_schedule com break
    create_work_schedule(
        professional,
        day_of_week=0,
        start_time="08:00",
        end_time="18:00",
        break_start="12:00",  # ⚠️ Sistema antigo
        break_end="13:00"
    )
    # ...
```

**DEPOIS:**
```python
def test_availability_excludes_break_time(client, professional, service):
    # Criar work_schedule SEM break
    create_work_schedule(
        professional,
        day_of_week=0,
        start_time="08:00",
        end_time="18:00"
    )

    # Criar intervalo customizado
    create_recurring_break(
        professional,
        day_of_week=0,
        start_time="12:00",
        end_time="13:00"
    )
    # ...
```

**Quantidade:** ~50-60 testes a migrar

---

### 4. Fixtures e Helpers

```python
# tests/conftest.py

@pytest.fixture
def create_recurring_break(db):
    """Helper para criar intervalo recorrente em testes."""
    def _create(professional, day_of_week, start_time, end_time, **kwargs):
        from app.models.professional_break import ProfessionalBreak, BreakType

        break_obj = ProfessionalBreak(
            professional_id=professional.id,
            break_type=BreakType.RECURRING,
            day_of_week=day_of_week,
            start_time=start_time,
            end_time=end_time,
            is_active=kwargs.get('is_active', True),
            reason=kwargs.get('reason', 'Teste')
        )
        db.add(break_obj)
        db.commit()
        db.refresh(break_obj)
        return break_obj

    return _create


@pytest.fixture
def create_ponctual_break(db):
    """Helper para criar intervalo pontual em testes."""
    def _create(professional, break_date, start_time, end_time, **kwargs):
        from app.models.professional_break import ProfessionalBreak, BreakType

        break_obj = ProfessionalBreak(
            professional_id=professional.id,
            break_type=BreakType.PONCTUAL,
            break_date=break_date,
            start_time=start_time,
            end_time=end_time,
            is_active=kwargs.get('is_active', True),
            reason=kwargs.get('reason', 'Teste')
        )
        db.add(break_obj)
        db.commit()
        db.refresh(break_obj)
        return break_obj

    return _create
```

---

## ✅ Checklist de Conclusão

### APIs
- [ ] Endpoints de ProfessionalBreak criados
- [ ] Router registrado
- [ ] Documentação OpenAPI gerada
- [ ] Postman/Insomnia collection atualizada

### Testes
- [ ] Testes de endpoints novos criados (~40 testes)
- [ ] Testes existentes migrados (~60 testes)
- [ ] Fixtures e helpers criados
- [ ] **100% dos testes passando**
- [ ] Cobertura de código ≥ 90%

### E2E
- [ ] Fluxo completo: criar break → verificar availability → agendar
- [ ] Fluxo de conflito: tentar criar break com agendamento
- [ ] Fluxo de permissão: salão habilita/desabilita
- [ ] Smoke tests em staging

### Documentação
- [ ] README atualizado
- [ ] Changelog atualizado
- [ ] API docs atualizadas
- [ ] Exemplos de uso criados

---

## 📊 Resumo de Testes

### Testes Novos (Estimativa)
- `test_professional_breaks.py`: ~40 testes
- Helpers/fixtures: ~10 utilitários

### Testes Migrados
- `test_work_schedules.py`: ~35 testes
- `test_availability.py`: ~10 testes
- `test_appointments.py`: ~8 testes

### Total
- **~100-110 testes** no final da Fase 5
- **Meta de cobertura:** ≥ 90%

---

## 🎉 Critério de Sucesso Final

**Sistema está pronto quando:**
1. ✅ Todos os endpoints funcionando
2. ✅ 100% dos testes passando (antigos + novos)
3. ✅ Cobertura ≥ 90%
4. ✅ Documentação completa
5. ✅ E2E tests passando
6. ✅ Smoke tests em staging OK
7. ✅ Code review aprovado
8. ✅ Performance igual ou melhor que sistema antigo

---

**🚀 SISTEMA COMPLETO E PRONTO PARA PRODUÇÃO!**
