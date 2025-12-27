# Fase 1: Estrutura de Dados
## Criação de Modelos, Schemas e Migrations

**Duração Estimada:** 2-3 dias
**Prioridade:** 🔴 Crítica (fundação de tudo)

---

## 🎯 Objetivos da Fase

1. ✅ Criar modelo `ProfessionalBreak` no banco de dados
2. ✅ Adicionar flag `allow_custom_breaks` no modelo `Salon`
3. ✅ Criar schemas Pydantic para validação
4. ✅ Gerar e testar migrations do Alembic
5. ✅ Criar testes unitários dos modelos
6. ✅ **NÃO modificar sistema existente** - apenas adicionar

---

## 📦 Deliverables

### 1. Modelos SQLAlchemy

#### app/models/professional_break.py (NOVO)

```python
# ============================================
# app/models/professional_break.py
# ============================================
"""
Modelo ProfessionalBreak - Intervalos customizados do profissional.

Suporta dois tipos de intervalos:
- RECURRING: Intervalo recorrente (ex: toda segunda das 12-13h)
- PONCTUAL: Intervalo pontual (ex: 15/11/2025 das 10-12h)

Relacionamentos:
- Pertence a um Professional (N:1)
"""

from __future__ import annotations
from typing import TYPE_CHECKING
import enum

from sqlalchemy import Integer, ForeignKey, Time, Date, Boolean, String, Text
from sqlalchemy import Enum as SQLEnum, CheckConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime, timezone, time, date

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.professional import Professional


class BreakType(str, enum.Enum):
    """
    Tipo de intervalo/bloqueio.

    - RECURRING: Intervalo recorrente (repete semanalmente)
    - PONCTUAL: Intervalo pontual (data específica)
    """
    RECURRING = "RECURRING"
    PONCTUAL = "PONCTUAL"


class ProfessionalBreak(Base):
    """
    Modelo de Intervalo/Bloqueio Customizado do Profissional.

    Permite que profissionais definam seus próprios horários de
    descanso ou bloqueios, de forma recorrente ou pontual.

    Attributes:
        id: Identificador único
        professional_id: ID do profissional
        break_type: Tipo (RECURRING | PONCTUAL)
        start_time: Horário de início do bloqueio
        end_time: Horário de fim do bloqueio
        day_of_week: Dia da semana (0-6) - apenas para RECURRING
        break_date: Data específica - apenas para PONCTUAL
        is_active: Se o bloqueio está ativo
        reason: Motivo do bloqueio (opcional)
        created_at: Data de criação
        updated_at: Data da última atualização
        professional: Relacionamento com Professional
    """
    __tablename__ = 'professional_breaks'

    # ============================================
    # CHAVE PRIMÁRIA
    # ============================================

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    # ============================================
    # FOREIGN KEYS
    # ============================================

    professional_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('professionals.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    # ============================================
    # TIPO DE INTERVALO
    # ============================================

    break_type: Mapped[BreakType] = mapped_column(
        SQLEnum(BreakType),
        nullable=False,
        index=True,
        comment="Tipo de intervalo: RECURRING (semanal) ou PONCTUAL (data específica)"
    )

    # ============================================
    # HORÁRIOS
    # ============================================

    start_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
        comment="Horário de início do bloqueio"
    )

    end_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
        comment="Horário de fim do bloqueio"
    )

    # ============================================
    # RECORRÊNCIA (apenas para RECURRING)
    # ============================================

    day_of_week: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Dia da semana (0=segunda, 6=domingo) - apenas para RECURRING"
    )

    # ============================================
    # DATA ESPECÍFICA (apenas para PONCTUAL)
    # ============================================

    break_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        index=True,
        comment="Data específica do bloqueio - apenas para PONCTUAL"
    )

    # ============================================
    # ESTADO E CONTROLE
    # ============================================

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
        comment="Se o bloqueio está ativo (pode ser desativado sem deletar)"
    )

    reason: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Motivo do bloqueio (ex: 'Almoço', 'Reunião', 'Compromisso pessoal')"
    )

    # ============================================
    # TIMESTAMPS
    # ============================================

    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # ============================================
    # RELACIONAMENTOS
    # ============================================

    professional: Mapped[Professional] = relationship(
        "Professional",
        back_populates="custom_breaks"
    )

    # ============================================
    # CONSTRAINTS E VALIDAÇÕES
    # ============================================

    __table_args__ = (
        # Horário de fim deve ser após início
        CheckConstraint(
            'end_time > start_time',
            name='ck_professional_breaks_valid_hours'
        ),

        # RECURRING: day_of_week obrigatório e válido
        CheckConstraint(
            "(break_type != 'RECURRING') OR "
            "(day_of_week IS NOT NULL AND day_of_week >= 0 AND day_of_week <= 6)",
            name='ck_professional_breaks_recurring_day_required'
        ),

        # PONCTUAL: break_date obrigatório
        CheckConstraint(
            "(break_type != 'PONCTUAL') OR "
            "(break_date IS NOT NULL)",
            name='ck_professional_breaks_ponctual_date_required'
        ),

        # RECURRING: break_date deve ser NULL
        CheckConstraint(
            "(break_type != 'RECURRING') OR "
            "(break_date IS NULL)",
            name='ck_professional_breaks_recurring_no_date'
        ),

        # PONCTUAL: day_of_week deve ser NULL
        CheckConstraint(
            "(break_type != 'PONCTUAL') OR "
            "(day_of_week IS NULL)",
            name='ck_professional_breaks_ponctual_no_day'
        ),

        # ============================================
        # ÍNDICES COMPOSTOS PARA PERFORMANCE
        # ============================================

        # Busca rápida: profissional + tipo + ativo
        Index(
            'ix_professional_breaks_lookup',
            'professional_id',
            'break_type',
            'is_active'
        ),

        # Busca rápida: intervalos recorrentes por dia
        Index(
            'ix_professional_breaks_recurring_day',
            'professional_id',
            'day_of_week',
            postgresql_where=(break_type == BreakType.RECURRING) & (is_active == True)
        ),

        # Busca rápida: intervalos pontuais por data
        Index(
            'ix_professional_breaks_ponctual_date',
            'professional_id',
            'break_date',
            postgresql_where=(break_type == BreakType.PONCTUAL) & (is_active == True)
        ),
    )

    def __repr__(self):
        if self.break_type == BreakType.RECURRING:
            return (
                f"<ProfessionalBreak(id={self.id}, "
                f"professional_id={self.professional_id}, "
                f"type=RECURRING, day={self.day_of_week}, "
                f"{self.start_time}-{self.end_time})>"
            )
        else:
            return (
                f"<ProfessionalBreak(id={self.id}, "
                f"professional_id={self.professional_id}, "
                f"type=PONCTUAL, date={self.break_date}, "
                f"{self.start_time}-{self.end_time})>"
            )

    # ============================================
    # MÉTODOS DE CONVENIÊNCIA
    # ============================================

    def is_recurring(self) -> bool:
        """Retorna True se é intervalo recorrente."""
        return self.break_type == BreakType.RECURRING

    def is_ponctual(self) -> bool:
        """Retorna True se é intervalo pontual."""
        return self.break_type == BreakType.PONCTUAL

    def applies_to_date(self, target_date: date) -> bool:
        """
        Verifica se este intervalo se aplica a uma data específica.

        Args:
            target_date: Data a verificar

        Returns:
            True se o intervalo se aplica a esta data
        """
        if not self.is_active:
            return False

        if self.is_recurring():
            return target_date.weekday() == self.day_of_week
        else:  # PONCTUAL
            return self.break_date == target_date
```

**Decisões de Design:**

1. **Single Table Inheritance** ao invés de Joined Table
   - ✅ Mais simples
   - ✅ Queries mais rápidas (sem JOINs)
   - ✅ Constraints validam integridade

2. **Campos Nullable** (day_of_week, break_date)
   - ✅ Flexível
   - ✅ Constraints SQL garantem consistência

3. **is_active** ao invés de deletar
   - ✅ Soft delete
   - ✅ Mantém histórico
   - ✅ Pode reativar

---

#### Modificar app/models/salon.py

```python
# Adicionar novo campo
allow_custom_breaks: Mapped[bool] = mapped_column(
    Boolean,
    default=False,
    nullable=False,
    comment="Se profissionais podem criar intervalos customizados. "
            "Se FALSE, apenas admin/owner pode gerenciar via WorkSchedule."
)
```

**Nota:** Padrão `False` para não quebrar salões existentes.

---

#### Modificar app/models/professional.py

```python
# Adicionar relacionamento
custom_breaks: Mapped[list[ProfessionalBreak]] = relationship(
    "ProfessionalBreak",
    back_populates="professional",
    cascade="all, delete-orphan"
)
```

---

### 2. Schemas Pydantic

#### app/schemas/professional_break.py (NOVO)

```python
# ============================================
# app/schemas/professional_break.py
# ============================================
"""
Schemas Pydantic para ProfessionalBreak.
"""

from pydantic import BaseModel, Field, field_validator, ConfigDict
from datetime import datetime, time, date
from typing import Optional, Literal
from app.models.professional_break import BreakType


# ============================================
# BASE SCHEMAS
# ============================================

class ProfessionalBreakBase(BaseModel):
    """Campos comuns de ProfessionalBreak"""
    start_time: time = Field(..., description="Horário de início do bloqueio")
    end_time: time = Field(..., description="Horário de fim do bloqueio")
    is_active: bool = Field(default=True, description="Se o bloqueio está ativo")
    reason: Optional[str] = Field(None, max_length=255, description="Motivo do bloqueio")

    @field_validator('end_time')
    @classmethod
    def validate_end_time(cls, v: time, info) -> time:
        """Valida se horário de fim é depois do início"""
        start_time = info.data.get('start_time')
        if start_time and v <= start_time:
            raise ValueError('Horário de fim deve ser posterior ao horário de início')
        return v


# ============================================
# CREATE SCHEMAS (discriminated union)
# ============================================

class RecurringBreakCreate(ProfessionalBreakBase):
    """Schema para criar intervalo recorrente"""
    break_type: Literal[BreakType.RECURRING] = BreakType.RECURRING
    day_of_week: int = Field(..., ge=0, le=6, description="Dia da semana (0=segunda, 6=domingo)")


class PonctualBreakCreate(ProfessionalBreakBase):
    """Schema para criar intervalo pontual"""
    break_type: Literal[BreakType.PONCTUAL] = BreakType.PONCTUAL
    break_date: date = Field(..., description="Data específica do bloqueio")

    @field_validator('break_date')
    @classmethod
    def validate_future_date(cls, v: date) -> date:
        """Valida que data é presente ou futuro"""
        from datetime import date as date_class
        if v < date_class.today():
            raise ValueError('Data do bloqueio não pode ser no passado')
        return v


# Union type para criação
ProfessionalBreakCreate = RecurringBreakCreate | PonctualBreakCreate


# ============================================
# UPDATE SCHEMA
# ============================================

class ProfessionalBreakUpdate(BaseModel):
    """Schema para atualizar intervalo (campos opcionais)"""
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    is_active: Optional[bool] = None
    reason: Optional[str] = Field(None, max_length=255)

    # Não permite alterar tipo, day_of_week ou break_date
    # Para mudar isso, deletar e criar novo

    @field_validator('end_time')
    @classmethod
    def validate_end_time(cls, v: Optional[time], info) -> Optional[time]:
        if v is None:
            return v
        start_time = info.data.get('start_time')
        if start_time and v <= start_time:
            raise ValueError('Horário de fim deve ser posterior ao horário de início')
        return v


# ============================================
# RESPONSE SCHEMAS
# ============================================

class ProfessionalBreakResponse(ProfessionalBreakBase):
    """Schema para retornar intervalo (saída da API)"""
    id: int
    professional_id: int
    break_type: BreakType
    day_of_week: Optional[int] = None
    break_date: Optional[date] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": 1,
                    "professional_id": 1,
                    "break_type": "RECURRING",
                    "day_of_week": 0,
                    "start_time": "12:00:00",
                    "end_time": "13:00:00",
                    "is_active": True,
                    "reason": "Almoço",
                    "created_at": "2025-11-01T10:00:00Z",
                    "updated_at": "2025-11-01T10:00:00Z"
                },
                {
                    "id": 2,
                    "professional_id": 1,
                    "break_type": "PONCTUAL",
                    "break_date": "2025-11-15",
                    "start_time": "10:00:00",
                    "end_time": "12:00:00",
                    "is_active": True,
                    "reason": "Reunião externa",
                    "created_at": "2025-11-01T10:00:00Z",
                    "updated_at": "2025-11-01T10:00:00Z"
                }
            ]
        }
    )


class ProfessionalBreakListResponse(BaseModel):
    """Schema para listar intervalos"""
    professional_id: int
    breaks: list[ProfessionalBreakResponse]
    total: int

    model_config = ConfigDict(from_attributes=True)
```

---

#### Modificar app/schemas/salon.py

```python
# Adicionar campo no SalonResponse
allow_custom_breaks: bool = Field(
    default=False,
    description="Se profissionais podem criar intervalos customizados"
)

# Adicionar no SalonUpdate (opcional)
allow_custom_breaks: Optional[bool] = Field(
    None,
    description="Permitir ou bloquear intervalos customizados (OWNER apenas)"
)
```

---

### 3. Migration do Alembic

#### alembic/versions/XXXXX_add_professional_breaks.py (NOVO)

```python
"""add professional breaks table

Revision ID: xxxxx
Revises: 4fb26fa2e329
Create Date: 2025-11-01 ...
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision: str = 'xxxxx'
down_revision: Union[str, None] = '4fb26fa2e329'  # Última migration
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    # ============================================
    # 1. Criar tabela professional_breaks
    # ============================================

    op.create_table(
        'professional_breaks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('professional_id', sa.Integer(), nullable=False),
        sa.Column('break_type', sa.Enum('RECURRING', 'PONCTUAL', name='breaktype'), nullable=False),
        sa.Column('start_time', sa.Time(), nullable=False),
        sa.Column('end_time', sa.Time(), nullable=False),
        sa.Column('day_of_week', sa.Integer(), nullable=True),
        sa.Column('break_date', sa.Date(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('reason', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),

        # Primary Key
        sa.PrimaryKeyConstraint('id', name=op.f('pk_professional_breaks')),

        # Foreign Key
        sa.ForeignKeyConstraint(
            ['professional_id'],
            ['professionals.id'],
            name=op.f('fk_professional_breaks_professional_id_professionals'),
            ondelete='CASCADE'
        ),

        # Check Constraints
        sa.CheckConstraint(
            'end_time > start_time',
            name=op.f('ck_professional_breaks_valid_hours')
        ),
        sa.CheckConstraint(
            "(break_type != 'RECURRING') OR "
            "(day_of_week IS NOT NULL AND day_of_week >= 0 AND day_of_week <= 6)",
            name=op.f('ck_professional_breaks_recurring_day_required')
        ),
        sa.CheckConstraint(
            "(break_type != 'PONCTUAL') OR (break_date IS NOT NULL)",
            name=op.f('ck_professional_breaks_ponctual_date_required')
        ),
        sa.CheckConstraint(
            "(break_type != 'RECURRING') OR (break_date IS NULL)",
            name=op.f('ck_professional_breaks_recurring_no_date')
        ),
        sa.CheckConstraint(
            "(break_type != 'PONCTUAL') OR (day_of_week IS NULL)",
            name=op.f('ck_professional_breaks_ponctual_no_day')
        ),
    )

    # Índices
    op.create_index(
        op.f('ix_professional_breaks_id'),
        'professional_breaks',
        ['id'],
        unique=False
    )
    op.create_index(
        op.f('ix_professional_breaks_professional_id'),
        'professional_breaks',
        ['professional_id'],
        unique=False
    )
    op.create_index(
        op.f('ix_professional_breaks_break_type'),
        'professional_breaks',
        ['break_type'],
        unique=False
    )
    op.create_index(
        op.f('ix_professional_breaks_is_active'),
        'professional_breaks',
        ['is_active'],
        unique=False
    )
    op.create_index(
        op.f('ix_professional_breaks_break_date'),
        'professional_breaks',
        ['break_date'],
        unique=False
    )

    # Índices compostos para performance
    op.create_index(
        'ix_professional_breaks_lookup',
        'professional_breaks',
        ['professional_id', 'break_type', 'is_active'],
        unique=False
    )

    # Índices parciais (PostgreSQL specific)
    op.create_index(
        'ix_professional_breaks_recurring_day',
        'professional_breaks',
        ['professional_id', 'day_of_week'],
        unique=False,
        postgresql_where=sa.and_(
            sa.text("break_type = 'RECURRING'"),
            sa.text("is_active = TRUE")
        )
    )

    op.create_index(
        'ix_professional_breaks_ponctual_date',
        'professional_breaks',
        ['professional_id', 'break_date'],
        unique=False,
        postgresql_where=sa.and_(
            sa.text("break_type = 'PONCTUAL'"),
            sa.text("is_active = TRUE")
        )
    )

    # ============================================
    # 2. Adicionar campo allow_custom_breaks em salons
    # ============================================

    op.add_column(
        'salons',
        sa.Column(
            'allow_custom_breaks',
            sa.Boolean(),
            nullable=False,
            server_default='false',
            comment="Se profissionais podem criar intervalos customizados"
        )
    )

    # Comentários
    op.execute("""
        COMMENT ON COLUMN professional_breaks.break_type IS
        'Tipo de intervalo: RECURRING (semanal) ou PONCTUAL (data específica)';

        COMMENT ON COLUMN professional_breaks.day_of_week IS
        'Dia da semana (0=segunda, 6=domingo) - apenas para RECURRING';

        COMMENT ON COLUMN professional_breaks.break_date IS
        'Data específica do bloqueio - apenas para PONCTUAL';

        COMMENT ON COLUMN salons.allow_custom_breaks IS
        'Se TRUE, profissionais podem criar intervalos customizados. Se FALSE, apenas admin/owner pode gerenciar via WorkSchedule';
    """)


def downgrade() -> None:
    """Downgrade schema."""

    # Remover campo de salons
    op.drop_column('salons', 'allow_custom_breaks')

    # Remover índices
    op.drop_index('ix_professional_breaks_ponctual_date', table_name='professional_breaks')
    op.drop_index('ix_professional_breaks_recurring_day', table_name='professional_breaks')
    op.drop_index('ix_professional_breaks_lookup', table_name='professional_breaks')
    op.drop_index(op.f('ix_professional_breaks_break_date'), table_name='professional_breaks')
    op.drop_index(op.f('ix_professional_breaks_is_active'), table_name='professional_breaks')
    op.drop_index(op.f('ix_professional_breaks_break_type'), table_name='professional_breaks')
    op.drop_index(op.f('ix_professional_breaks_professional_id'), table_name='professional_breaks')
    op.drop_index(op.f('ix_professional_breaks_id'), table_name='professional_breaks')

    # Remover tabela
    op.drop_table('professional_breaks')

    # Remover enum type (PostgreSQL)
    op.execute('DROP TYPE breaktype')
```

---

### 4. Testes Unitários

#### tests/unit/test_professional_break_model.py (NOVO)

```python
"""
Testes unitários para o modelo ProfessionalBreak.
"""
import pytest
from datetime import time, date
from app.models.professional_break import ProfessionalBreak, BreakType


def test_recurring_break_creation(db, professional):
    """Testa criação de intervalo recorrente"""
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # Segunda
        start_time=time(12, 0),
        end_time=time(13, 0),
        reason="Almoço"
    )

    db.add(break_obj)
    db.commit()
    db.refresh(break_obj)

    assert break_obj.id is not None
    assert break_obj.is_recurring()
    assert not break_obj.is_ponctual()
    assert break_obj.day_of_week == 0
    assert break_obj.break_date is None


def test_ponctual_break_creation(db, professional):
    """Testa criação de intervalo pontual"""
    target_date = date(2025, 11, 15)

    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.PONCTUAL,
        break_date=target_date,
        start_time=time(10, 0),
        end_time=time(12, 0),
        reason="Reunião"
    )

    db.add(break_obj)
    db.commit()
    db.refresh(break_obj)

    assert break_obj.id is not None
    assert break_obj.is_ponctual()
    assert not break_obj.is_recurring()
    assert break_obj.break_date == target_date
    assert break_obj.day_of_week is None


def test_applies_to_date_recurring(db, professional):
    """Testa applies_to_date() para intervalo recorrente"""
    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # Segunda
        start_time=time(12, 0),
        end_time=time(13, 0)
    )

    # 04/11/2025 é uma terça (day_of_week=1)
    # 03/11/2025 é uma segunda (day_of_week=0)
    terça = date(2025, 11, 4)
    segunda = date(2025, 11, 3)

    assert not break_obj.applies_to_date(terça)
    assert break_obj.applies_to_date(segunda)


def test_applies_to_date_ponctual(db, professional):
    """Testa applies_to_date() para intervalo pontual"""
    target_date = date(2025, 11, 15)

    break_obj = ProfessionalBreak(
        professional_id=professional.id,
        break_type=BreakType.PONCTUAL,
        break_date=target_date,
        start_time=time(10, 0),
        end_time=time(12, 0)
    )

    assert break_obj.applies_to_date(target_date)
    assert not break_obj.applies_to_date(date(2025, 11, 16))


# ... mais testes de constraints, validações, etc
```

---

## ✅ Checklist de Conclusão da Fase 1

### Código
- [ ] Modelo `ProfessionalBreak` criado em `app/models/professional_break.py`
- [ ] Enum `BreakType` definido
- [ ] Relacionamento adicionado em `Professional`
- [ ] Campo `allow_custom_breaks` adicionado em `Salon`
- [ ] Schemas Pydantic criados em `app/schemas/professional_break.py`
- [ ] Schemas de Salon atualizados

### Banco de Dados
- [ ] Migration gerada com `alembic revision --autogenerate`
- [ ] Migration revisada manualmente (constraints, índices)
- [ ] Migration testada em ambiente local (`alembic upgrade head`)
- [ ] Migration testada em staging
- [ ] Rollback testado (`alembic downgrade -1`)

### Testes
- [ ] Testes unitários de modelo criados
- [ ] Testes de constraints SQL criados
- [ ] Testes de schemas Pydantic criados
- [ ] 100% de cobertura nos novos arquivos
- [ ] Todos os testes existentes ainda passando

### Documentação
- [ ] Docstrings completas em modelos
- [ ] Docstrings completas em schemas
- [ ] Comentários SQL na migration

### Validações
- [ ] Nenhum teste existente quebrado
- [ ] Nenhuma funcionalidade existente afetada
- [ ] Sistema continua funcionando normalmente

---

## 📅 Cronograma Detalhado

### Dia 1: Modelos e Schemas
- **Manhã:**
  - Criar `app/models/professional_break.py`
  - Adicionar relacionamentos
- **Tarde:**
  - Criar `app/schemas/professional_break.py`
  - Atualizar schemas de Salon

### Dia 2: Migration e Testes
- **Manhã:**
  - Gerar migration do Alembic
  - Revisar e ajustar migration (índices, constraints)
  - Testar upgrade/downgrade localmente
- **Tarde:**
  - Criar testes unitários de modelos
  - Criar testes de schemas
  - Garantir 100% cobertura

### Dia 3: Validação e Staging
- **Manhã:**
  - Executar suite completa de testes
  - Validar que nada quebrou
  - Code review interno
- **Tarde:**
  - Deploy em staging
  - Testes de fumaça
  - Documentação final

---

## 🚨 Riscos Específicos da Fase 1

| Risco | Mitigação |
|-------|-----------|
| Constraints SQL incorretos | Testar exaustivamente, criar testes que validem constraints |
| Índices esquecidos | Revisar queries futuras, benchmarkar |
| Enum PostgreSQL não dropa no downgrade | Adicionar `DROP TYPE` explícito |
| Migration quebra staging | Dry-run em cópia do banco de staging |

---

**Última atualização:** 01/11/2025
**Próximo documento:** [Fase 2 - Lógica de Negócio](./fase2_logica_negocio.md)
