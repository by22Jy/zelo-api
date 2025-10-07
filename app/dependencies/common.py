# ============================================
# app/dependencies/common.py
# ============================================
"""
Dependencies comuns e utilitárias.

Funções reutilizáveis para paginação, validações gerais, etc.
"""

from fastapi import Query
from typing import Dict


def get_pagination_params(
    skip: int = Query(0, ge=0, description="Número de registros a pular"),
    limit: int = Query(100, ge=1, le=100, description="Limite de registros (máx: 100)")
) -> Dict[str, int]:
    """
    Dependency para parâmetros de paginação.
    
    Valida e retorna parâmetros de paginação para queries.
    Garante valores dentro de limites seguros.
    
    Args:
        skip: Offset - número de registros a pular (padrão: 0)
        limit: Limite de registros a retornar (padrão: 100, máx: 100)
    
    Returns:
        Dict com skip e limit validados
    
    Usage:
        @router.get("/items")
        def list_items(
            db: Session = Depends(get_db),
            pagination: Dict[str, int] = Depends(get_pagination_params)
        ):
            items = db.query(Item).offset(pagination["skip"]).limit(pagination["limit"]).all()
            return items
    """
    return {"skip": skip, "limit": limit}


def get_search_params(
    q: str = Query(None, min_length=1, max_length=100, description="Termo de busca")
) -> str:
    """
    Dependency para parâmetros de busca/pesquisa.
    
    Valida termo de busca e retorna normalizado.
    
    Args:
        q: Query string de busca (opcional)
    
    Returns:
        Termo de busca normalizado ou None
    
    Usage:
        @router.get("/search")
        def search(
            search_term: str = Depends(get_search_params),
            db: Session = Depends(get_db)
        ):
            if search_term:
                return db.query(Item).filter(Item.name.contains(search_term)).all()
            return []
    """
    if q:
        return q.strip()
    return None