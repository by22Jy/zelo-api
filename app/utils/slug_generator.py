# ============================================
# app/utils/slug_generator.py
# ============================================
"""
Utilitários para geração de slugs.

Slug é um identificador único, URL-friendly, gerado a partir do nome.
Exemplo: "Salão Beleza Total" -> "salao-beleza-total"

Funções:
- generate_slug: Converte texto em slug
- ensure_unique_slug: Garante unicidade no banco
"""

import re
from typing import Optional
from unidecode import unidecode
from sqlalchemy.orm import Session
from app.models import Salon


def generate_slug(text: str) -> str:
    """
    Gera slug a partir de um texto.
    
    Processo:
    1. Remove acentos (ã -> a, é -> e)
    2. Converte para minúsculas
    3. Remove caracteres especiais (mantém apenas letras, números, hífens)
    4. Substitui espaços por hífens
    5. Remove hífens duplicados
    6. Remove hífens das pontas
    
    Args:
        text: Texto original (nome do salão)
        
    Returns:
        Slug gerado
        
    Examples:
        >>> generate_slug("Salão Beleza Total")
        'salao-beleza-total'
        
        >>> generate_slug("Maria's Hair & Beauty!")
        'marias-hair-beauty'
        
        >>> generate_slug("Espaço   Zen     Spa")
        'espaco-zen-spa'
        
        >>> generate_slug("São Paulo - SP")
        'sao-paulo-sp'
    """
    if not text:
        return ""
    
    # 1. Remover acentos
    slug = unidecode(text)
    
    # 2. Converter para minúsculas
    slug = slug.lower()
    
    # 3. Remover caracteres especiais (manter apenas: a-z, 0-9, espaços, hífens)
    slug = re.sub(r'[^a-z0-9\s-]', '', slug)
    
    # 4. Substituir um ou mais espaços por um único hífen
    slug = re.sub(r'\s+', '-', slug)
    
    # 5. Remover hífens duplicados
    slug = re.sub(r'-+', '-', slug)
    
    # 6. Remover hífens das pontas
    slug = slug.strip('-')
    
    return slug


def ensure_unique_slug(
    db: Session,
    base_slug: str,
    salon_id: Optional[int] = None
) -> str:
    """
    Garante que o slug é único no banco de dados.
    
    Se o slug já existe, adiciona sufixo numérico (-2, -3, etc).
    
    Args:
        db: Sessão do banco de dados
        base_slug: Slug base (gerado por generate_slug)
        salon_id: ID do salão (None para novo, int para update)
        
    Returns:
        Slug único
        
    Examples:
        # Primeira vez: retorna "salao-beleza"
        ensure_unique_slug(db, "salao-beleza")
        
        # Segunda vez: retorna "salao-beleza-2"
        ensure_unique_slug(db, "salao-beleza")
        
        # Terceira vez: retorna "salao-beleza-3"
        ensure_unique_slug(db, "salao-beleza")
        
        # Update do próprio salão: retorna "salao-beleza" (permite mesmo slug)
        ensure_unique_slug(db, "salao-beleza", salon_id=5)
    """
    slug = base_slug
    counter = 1
    
    while True:
        # Verificar se slug já existe
        query = db.query(Salon).filter(Salon.slug == slug)
        
        # Se for update, permitir o mesmo slug para o próprio salão
        if salon_id is not None:
            query = query.filter(Salon.id != salon_id)
        
        existing = query.first()
        
        # Se não existe, podemos usar
        if not existing:
            return slug
        
        # Se existe, adicionar sufixo numérico
        counter += 1
        slug = f"{base_slug}-{counter}"


def generate_unique_slug(
    db: Session,
    text: str,
    salon_id: Optional[int] = None
) -> str:
    """
    Função convenience que combina generate_slug + ensure_unique_slug.
    
    Args:
        db: Sessão do banco de dados
        text: Texto original (nome do salão)
        salon_id: ID do salão (None para novo, int para update)
        
    Returns:
        Slug único e válido
        
    Example:
        >>> generate_unique_slug(db, "Salão Beleza Total")
        'salao-beleza-total'
    """
    base_slug = generate_slug(text)
    unique_slug = ensure_unique_slug(db, base_slug, salon_id)
    return unique_slug


def validate_slug(slug: str) -> bool:
    """
    Valida se uma string é um slug válido.
    
    Regras:
    - Apenas letras minúsculas, números e hífens
    - Não pode começar ou terminar com hífen
    - Não pode ter hífens consecutivos
    - Deve ter pelo menos 2 caracteres
    - Máximo de 100 caracteres
    
    Args:
        slug: String a validar
        
    Returns:
        True se válido, False caso contrário
        
    Examples:
        >>> validate_slug("salao-beleza-total")
        True
        
        >>> validate_slug("Salao-Beleza")  # Maiúsculas
        False
        
        >>> validate_slug("-salao-beleza")  # Começa com hífen
        False
        
        >>> validate_slug("salao--beleza")  # Hífen duplo
        False
        
        >>> validate_slug("s")  # Muito curto
        False
    """
    if not slug or len(slug) < 2 or len(slug) > 100:
        return False
    
    # Regex: ^[a-z0-9]+(-[a-z0-9]+)*$
    # - Começa com letra ou número
    # - Pode ter hífen seguido de letra/número
    # - Termina com letra ou número
    pattern = r'^[a-z0-9]+(-[a-z0-9]+)*$'
    
    return bool(re.match(pattern, slug))


def slugify_salon_name(db: Session, salon_name: str, salon_id: Optional[int] = None) -> str:
    """
    Alias para generate_unique_slug com nome mais descritivo.
    
    Uso recomendado em Services e Endpoints.
    
    Args:
        db: Sessão do banco de dados
        salon_name: Nome do salão
        salon_id: ID do salão (para updates)
        
    Returns:
        Slug único e válido
    """
    return generate_unique_slug(db, salon_name, salon_id)