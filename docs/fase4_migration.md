# Fase 4: Migration de Dados e Deprecação
## Transição do Sistema Antigo para Novo

**Duração Estimada:** 2-3 dias
**⚠️ FASE MAIS CRÍTICA:** Envolve dados de produção

---

## 🎯 Objetivos

1. ✅ Migrar dados de `WorkSchedule.break_start/end` → `ProfessionalBreak`
2. ✅ Período de dual-write (ambos sistemas funcionando)
3. ✅ Validar integridade dos dados
4. ✅ Deprecar campos antigos
5. ✅ Rollback testado e documentado

---

## 📦 Etapas

### Etapa 1: Script de Migration de Dados

```python
# scripts/migrate_breaks_to_professional_breaks.py
"""
Migra break_start/break_end de WorkSchedule para ProfessionalBreak.
"""
from sqlalchemy.orm import Session
from app.models import WorkSchedule, ProfessionalBreak
from app.models.professional_break import BreakType
from app.db.database import SessionLocal

def migrate_breaks():
    db: Session = SessionLocal()

    try:
        # Buscar todos WorkSchedules com break
        schedules_with_break = db.query(WorkSchedule).filter(
            WorkSchedule.break_start.isnot(None),
            WorkSchedule.break_end.isnot(None)
        ).all()

        print(f"Encontrados {len(schedules_with_break)} horários com intervalo")

        migrated = 0
        skipped = 0

        for ws in schedules_with_break:
            # Verificar se já foi migrado
            existing = db.query(ProfessionalBreak).filter(
                ProfessionalBreak.professional_id == ws.professional_id,
                ProfessionalBreak.break_type == BreakType.RECURRING,
                ProfessionalBreak.day_of_week == ws.day_of_week,
                ProfessionalBreak.start_time == ws.break_start,
                ProfessionalBreak.end_time == ws.break_end
            ).first()

            if existing:
                print(f"  [SKIP] Professional {ws.professional_id}, "
                      f"day {ws.day_of_week} - já migrado")
                skipped += 1
                continue

            # Criar ProfessionalBreak
            prof_break = ProfessionalBreak(
                professional_id=ws.professional_id,
                break_type=BreakType.RECURRING,
                day_of_week=ws.day_of_week,
                start_time=ws.break_start,
                end_time=ws.break_end,
                is_active=True,
                reason="Migrado automaticamente do sistema antigo"
            )

            db.add(prof_break)
            migrated += 1

            print(f"  [OK] Professional {ws.professional_id}, "
                  f"day {ws.day_of_week}: {ws.break_start}-{ws.break_end}")

        db.commit()

        print(f"\n✅ Migração concluída:")
        print(f"   Migrados: {migrated}")
        print(f"   Pulados (já existentes): {skipped}")

        # Validação pós-migração
        validate_migration(db)

    except Exception as e:
        db.rollback()
        print(f"\n❌ Erro durante migração: {e}")
        raise
    finally:
        db.close()


def validate_migration(db: Session):
    """Valida que todos breaks foram migrados."""
    print("\n🔍 Validando migração...")

    # Contar WorkSchedules com break
    count_ws_breaks = db.query(WorkSchedule).filter(
        WorkSchedule.break_start.isnot(None)
    ).count()

    # Contar ProfessionalBreaks criados
    count_prof_breaks = db.query(ProfessionalBreak).filter(
        ProfessionalBreak.break_type == BreakType.RECURRING
    ).count()

    print(f"   WorkSchedules com break: {count_ws_breaks}")
    print(f"   ProfessionalBreaks criados: {count_prof_breaks}")

    if count_prof_breaks < count_ws_breaks:
        print(f"\n⚠️  ATENÇÃO: Faltam {count_ws_breaks - count_prof_breaks} breaks!")
    else:
        print(f"\n✅ Validação OK")


if __name__ == "__main__":
    print("=== MIGRATION: WorkSchedule breaks → ProfessionalBreak ===\n")
    migrate_breaks()
```

**Executar:**
```bash
# Dry-run em staging
python scripts/migrate_breaks_to_professional_breaks.py

# Produção (após backup!)
python scripts/migrate_breaks_to_professional_breaks.py
```

---

### Etapa 2: Período de Dual-Write

**Objetivo:** Manter ambos sistemas sincronizados durante transição.

```python
# Em app/services/work_schedule_service.py

@staticmethod
def create_schedule(
    db: Session,
    professional_id: int,
    data: WorkScheduleCreate
) -> WorkSchedule:
    """Criar WorkSchedule E ProfessionalBreak (dual-write)"""

    # Criar WorkSchedule (sistema antigo)
    schedule = WorkSchedule(
        professional_id=professional_id,
        day_of_week=data.day_of_week,
        start_time=data.start_time,
        end_time=data.end_time,
        break_start=data.break_start,  # Ainda funciona
        break_end=data.break_end,
        is_available=data.is_available
    )

    db.add(schedule)
    db.flush()  # Para ter o ID

    # ✨ DUAL-WRITE: Criar também ProfessionalBreak (sistema novo)
    if data.break_start and data.break_end:
        from app.services.professional_break_service import ProfessionalBreakService
        from app.schemas.professional_break import RecurringBreakCreate

        break_data = RecurringBreakCreate(
            break_type=BreakType.RECURRING,
            day_of_week=data.day_of_week,
            start_time=data.break_start,
            end_time=data.break_end,
            reason="Criado via WorkSchedule (legacy)"
        )

        try:
            ProfessionalBreakService.create_recurring_break(
                db, professional_id, break_data
            )
        except Exception as e:
            # Log mas não falha (compatibilidade)
            logger.warning(f"Dual-write ProfessionalBreak falhou: {e}")

    db.commit()
    db.refresh(schedule)

    return schedule

# Mesmo para update_schedule() e delete_schedule()
```

**Duração do dual-write:** 1-2 semanas

---

### Etapa 3: Deprecação de Campos

```python
# alembic/versions/XXXXX_deprecate_work_schedule_breaks.py
"""
Adiciona comentários DEPRECATED (NÃO remove campos ainda).
"""

def upgrade():
    op.execute("""
        COMMENT ON COLUMN work_schedules.break_start IS
        'DEPRECATED: Usar ProfessionalBreak. Campo será removido em v2.0';

        COMMENT ON COLUMN work_schedules.break_end IS
        'DEPRECATED: Usar ProfessionalBreak. Campo será removido em v2.0';
    """)


def downgrade():
    op.execute("""
        COMMENT ON COLUMN work_schedules.break_start IS
        'Horário de início do intervalo (opcional)';

        COMMENT ON COLUMN work_schedules.break_end IS
        'Horário de fim do intervalo (opcional)';
    """)
```

---

### Etapa 4: Remoção de Campos (FUTURO)

**Quando:** Após 100% dos salões usando sistema novo (3-6 meses)

```python
# alembic/versions/XXXXX_remove_work_schedule_breaks.py

def upgrade():
    # Remover constraints primeiro
    op.drop_constraint('valid_break_hours', 'work_schedules')

    # Remover colunas
    op.drop_column('work_schedules', 'break_start')
    op.drop_column('work_schedules', 'break_end')


def downgrade():
    # Adicionar colunas de volta
    op.add_column('work_schedules',
        sa.Column('break_start', sa.Time(), nullable=True)
    )
    op.add_column('work_schedules',
        sa.Column('break_end', sa.Time(), nullable=True)
    )

    # Recriar constraint
    op.create_check_constraint(...)
```

---

## ✅ Checklist

### Pré-Migration
- [ ] **Backup completo** de produção
- [ ] Dry-run do script em staging
- [ ] Validação dos dados migrados
- [ ] Rollback testado

### Durante Migration
- [ ] Script de migration executado
- [ ] Validação pós-migration OK
- [ ] Smoke tests passando
- [ ] Nenhum agendamento quebrado

### Pós-Migration
- [ ] Dual-write ativo por 1-2 semanas
- [ ] Monitoramento de erros
- [ ] Campos deprecated documentados
- [ ] Plano de remoção futura agendado

---

## 🚨 Rollback Plan

**Se migration falhar:**
```sql
-- 1. Restaurar backup
pg_restore -d zelo_api backup.dump

-- 2. OU deletar ProfessionalBreaks criados
DELETE FROM professional_breaks
WHERE reason = 'Migrado automaticamente do sistema antigo';

-- 3. Desativar sistema novo via feature flag
UPDATE salons SET allow_custom_breaks = FALSE;
```

---

**Próximo:** [Fase 5 - APIs e Testes](./fase5_apis_testes.md)
