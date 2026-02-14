"""
Schema genérico de paginação reutilizável.

Usado por todos os endpoints de listagem para retornar
respostas padronizadas com metadata de paginação.
"""

import math
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PaginationMetadata(BaseModel):
    """Metadata de paginação."""

    total: int
    page: int
    page_size: int
    total_pages: int


class PaginatedResponse(BaseModel, Generic[T]):
    """Resposta paginada genérica."""

    data: list[T]
    metadata: PaginationMetadata


def build_paginated_response(*, items: list, total: int, page: int, page_size: int) -> dict:
    """
    Constrói dict compatível com PaginatedResponse.

    Args:
        items: Lista de itens da página atual
        total: Total de registros (sem paginação)
        page: Página atual (1-indexed)
        page_size: Tamanho da página

    Returns:
        Dict com 'data' e 'metadata'
    """
    total_pages = math.ceil(total / page_size) if page_size > 0 else 0
    return {
        "data": items,
        "metadata": {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        },
    }
