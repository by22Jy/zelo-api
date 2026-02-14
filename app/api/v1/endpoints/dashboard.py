# ============================================
# app/api/v1/endpoints/dashboard.py
# ============================================
"""
Endpoints do Dashboard.

Rotas para obter métricas e indicadores do salão.
Acessível apenas para OWNER e ADMIN.

Rotas:
- GET /dashboard - Métricas consolidadas do dashboard
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status, Query
from sqlalchemy.orm import Session
from datetime import date

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.dependencies.auth import get_current_professional
from app.models import Professional, ProfessionalRole
from app.schemas.dashboard import DashboardResponse
from app.services.dashboard_service import DashboardService
from app.core.exceptions import InsufficientPermissionsException

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


# ================================================
# HELPER: VERIFICAR PERMISSÕES
# ================================================

def check_admin_permission(current_user: Professional):
    """
    Verifica se usuário tem permissão de admin.

    Args:
        current_user: Profissional autenticado

    Raises:
        InsufficientPermissionsException: Se não tem permissão
    """
    if current_user.role not in [ProfessionalRole.OWNER, ProfessionalRole.ADMIN]:
        raise InsufficientPermissionsException(
            "Acesso negado. Apenas OWNER e ADMIN podem acessar o dashboard."
        )


# ================================================
# GET /dashboard - Métricas do Dashboard
# ================================================

@router.get(
    "",
    response_model=DashboardResponse,
    summary="Obter métricas do dashboard",
    description="""
    Retorna métricas consolidadas do salão para um período específico.

    **Métricas incluídas:**

    **Financeiras:**
    - Receita total no período
    - Ticket médio
    - Receita por profissional
    - Receita por serviço

    **Agendamentos:**
    - Total de agendamentos
    - Distribuição por status (confirmados, concluídos, cancelados, no-show)
    - Taxa de no-show
    - Taxa de cancelamento
    - Agendamentos por profissional

    **Clientes:**
    - Total de clientes ativos
    - Novos clientes no período
    - Taxa de retorno
    - Top 5 clientes

    **Operacionais:**
    - Top 5 serviços mais populares
    - Horários de pico
    - Dia da semana mais movimentado

    **Permissões:**
    - Apenas OWNER e ADMIN
    """,
    responses={
        200: {
            "description": "Métricas calculadas com sucesso",
            "content": {
                "application/json": {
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
            }
        },
        400: {"description": "Parâmetros inválidos"},
        403: {"description": "Sem permissão"}
    }
)
@limiter.limit(settings.RATE_LIMIT_AUTHENTICATED)
def get_dashboard(
    request: Request,
    start_date: date = Query(..., description="Data inicial do período"),
    end_date: date = Query(..., description="Data final do período"),
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Obter métricas do dashboard.

    **Exemplos:**

    1. Métricas do mês atual:
```
    GET /dashboard?start_date=2025-01-01&end_date=2025-01-31
```

    2. Métricas da semana:
```
    GET /dashboard?start_date=2025-01-20&end_date=2025-01-26
```

    **Use cases:**
    - Dashboard administrativo
    - Relatórios gerenciais
    - Análise de performance do salão
    """

    # Verificar permissões
    check_admin_permission(current_user)

    # Validar datas
    if end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_date deve ser maior ou igual a start_date"
        )

    # Calcular métricas
    dashboard = DashboardService.get_dashboard_metrics(
        db=db,
        salon_id=current_user.salon_id,
        start_date=start_date,
        end_date=end_date
    )

    return dashboard
