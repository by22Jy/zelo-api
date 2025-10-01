# ============================================
# app/models/base.py
# ============================================
"""
Base declarativa centralizada com convenção de nomenclatura.

IMPORTANTE: Todos os modelos devem importar Base deste arquivo.

Convenção de nomenclatura:
- Garante nomes consistentes para constraints
- Facilita identificação em migrations
- Previne conflitos entre bancos de dados
"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase


# Convenção de nomenclatura recomendada pelo Alembic
naming_convention = {
    # Índices: ix_<nome_da_coluna>
    "ix": "ix_%(column_0_label)s",
    
    # Unique constraints: uq_<nome_tabela>_<nome_coluna>
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    
    # Check constraints: ck_<nome_tabela>_<nome_constraint>
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    
    # Foreign keys: fk_<tabela_origem>_<coluna>_<tabela_destino>
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    
    # Primary keys: pk_<nome_tabela>
    "pk": "pk_%(table_name)s"
}


class Base(DeclarativeBase):
    """
    Base declarativa para todos os modelos.
    
    Configurada com naming_convention para garantir
    nomes consistentes de constraints.
    """
    metadata = MetaData(naming_convention=naming_convention)
