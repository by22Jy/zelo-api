# FAQ - Sistema de Dual-Write e Migração (Fase 4)

**Data:** 2025-11-18
**Versão:** 1.0.0
**Fase:** 4 - Dual-Write & Migration

---

## 📋 Índice

1. [Conceitos Básicos](#conceitos-básicos)
2. [Dual-Write](#dual-write)
3. [Migração de Dados](#migração-de-dados)
4. [Performance](#performance)
5. [Operações](#operações)
6. [Troubleshooting](#troubleshooting)
7. [Rollback](#rollback)

---

## Conceitos Básicos

### O que é dual-write?

**Resposta:** Dual-write é um padrão de sincronização onde uma mudança em um sistema (WorkSchedule) é automaticamente replicada para outro sistema (ProfessionalBreak), mantendo ambos consistentes.

**Exemplo:**
```python
# Você cria apenas um WorkSchedule
schedule = WorkScheduleService.create_schedule(...)

# Sistema automaticamente:
# 1. Cria WorkSchedule ✅
# 2. Cria ProfessionalBreak ✅ (dual-write)
# 3. Invalida cache ✅
```

### Por que implementar dual-write?

**Resposta:** Para permitir transição segura entre sistema legado (WorkSchedule) e novo sistema (ProfessionalBreak) sem perda de dados e com rollback instantâneo.

**Benefícios:**
- ✅ Rollback sem perda de dados
- ✅ Migração gradual (salão por salão)
- ✅ Zero downtime
- ✅ Dados sempre sincronizados

### Qual a diferença entre WorkSchedule e ProfessionalBreak?

| Aspecto | WorkSchedule | ProfessionalBreak |
|---------|--------------|-------------------|
| **Breaks por dia** | 1 fixo | Múltiplos |
| **Tipos** | Apenas recorrente | Recorrente + Pontual |
| **Flexibilidade** | Baixa | Alta |
| **Campos** | break_start, break_end | start_time, end_time, break_type, reason |

---

## Dual-Write

### Como funciona o dual-write?

**Resposta:** Quando você modifica um WorkSchedule com breaks:

1. **Operação principal** é executada (ex: create_schedule)
2. **Sistema verifica** se há break (break_start + break_end)
3. **Dual-write sincroniza** ProfessionalBreak automaticamente
4. **Cache é invalidado** para manter consistência
5. **Operação é concluída** mesmo se dual-write falhar (fallback)

### O dual-write pode falhar?

**Resposta:** Sim, mas **não quebra a operação principal**.

**Cenários de falha:**
- Salão não permite custom breaks (`allow_custom_breaks=false`)
- Validação de overlap falha
- Erro de banco de dados

**Comportamento:**
- ⚠️ Log de warning é gravado
- ✅ WorkSchedule é criado normalmente
- ✅ Aplicação continua funcionando

### Como saber se dual-write está funcionando?

**Resposta:**
```bash
# Dashboard CLI
python -m app migration-status

# Deve mostrar:
# Sync rate: > 95% ✅
```

**Logs:**
```bash
tail -f logs/app.log | grep "dual_write"

# Esperado:
# [INFO] Dual-write success: ProfessionalBreak criado
```

### Dual-write afeta performance?

**Resposta:** Sim, mas impacto é aceitável.

**Overhead:**
- **Tempo:** +15.15ms por operação (create_schedule)
- **Queries:** +3-4 extras (busca, validação, insert, cache)
- **Impacto em leitura:** Zero (get_availability não afetado)

**Análise:** Operação de criação de schedule é rara (configuração inicial), então overhead é aceitável.

Ver `docs/fase4_performance_benchmark.md` para detalhes.

---

## Migração de Dados

### Preciso migrar dados legados?

**Resposta:** **Não necessariamente**.

**Caso 1 - Sistema novo (sem dados):**
- ❌ Não precisa migrar
- ✅ Dual-write mantém tudo sincronizado

**Caso 2 - Sistema em produção (com dados legados):**
- ✅ Recomendado migrar para consistência
- ⚠️ Mas dual-write funcionará mesmo sem migração

### Como executar migração de dados?

**Resposta:**
```bash
# 1. DRY-RUN primeiro (SEMPRE)
python scripts/migrate_breaks_to_professional_breaks.py --dry-run

# 2. Revisar relatório gerado
cat migration_YYYYMMDD_HHMMSS_report.json

# 3. Se OK, executar de verdade
python scripts/migrate_breaks_to_professional_breaks.py --execute

# 4. Validar resultado
python -m app migration-status
```

### Posso re-executar a migração?

**Resposta:** ✅ Sim! O script é **idempotente**.

- Não cria duplicatas
- Skip registros já migrados
- Pode executar múltiplas vezes sem problema

### O que acontece se migração falhar?

**Resposta:** Script tem **rollback automático**.

```bash
# Se migração falhar, reverter
python scripts/migrate_breaks_to_professional_breaks.py --rollback

# Valida dados
python scripts/migrate_breaks_to_professional_breaks.py --validate
```

---

## Performance

### Dual-write deixa o sistema mais lento?

**Resposta:** Apenas operações de **write** (create/update/delete schedule).

**Operações afetadas:**
- `create_schedule()`: +15ms
- `update_schedule()`: +15ms
- `delete_schedule()`: +15ms

**Operações NÃO afetadas:**
- `get_availability()`: 0ms (sem overhead)
- `list_schedules()`: 0ms
- `get_appointments()`: 0ms

**Conclusão:** Operações críticas (leitura) não são afetadas.

### Como monitorar performance em produção?

**Resposta:**
```bash
# Métricas em tempo real
python -m app migration-status

# Logs de performance
tail -f logs/app.log | grep "operation_time"

# APM (se configurado)
# - Tempo médio create_schedule
# - p95, p99
# - Taxa de erro
```

**Thresholds recomendados:**
- Tempo médio < 50ms ✅
- p95 < 100ms ✅
- Taxa de erro < 1% ✅

---

## Operações

### Como criar um WorkSchedule com break?

**Resposta:**
```python
from app.services.work_schedule_service import WorkScheduleService
from app.schemas.work_schedule import WorkScheduleCreate
from datetime import time

# Criar schedule com break
schedule = WorkScheduleService.create_schedule(
    db,
    professional_id=1,
    data=WorkScheduleCreate(
        day_of_week=0,  # Segunda-feira
        start_time=time(8, 0),
        end_time=time(18, 0),
        break_start=time(12, 0),  # ← Ativa dual-write
        break_end=time(13, 0),
        is_available=True
    )
)

# Sistema automaticamente:
# ✅ Cria WorkSchedule
# ✅ Cria ProfessionalBreak (dual-write)
# ✅ Invalida cache
```

### Como atualizar um break existente?

**Resposta:**
```python
# Modificar break
updated = WorkScheduleService.update_schedule(
    db,
    schedule_id=123,
    data=WorkScheduleUpdate(
        break_start=time(13, 0),  # Novo horário
        break_end=time(14, 0)
    )
)

# Sistema automaticamente:
# ✅ Atualiza WorkSchedule
# ✅ Atualiza ProfessionalBreak (dual-write)
# ✅ Invalida cache
```

### Como remover um break?

**Resposta:**
```python
# Remover break (set to NULL)
updated = WorkScheduleService.update_schedule(
    db,
    schedule_id=123,
    data=WorkScheduleUpdate(
        break_start=None,  # Remove break
        break_end=None
    )
)

# Sistema automaticamente:
# ✅ Atualiza WorkSchedule (NULL)
# ✅ Soft-delete ProfessionalBreak (dual-write)
# ✅ Invalida cache
```

### OWNER pode criar breaks mesmo com flag desabilitada?

**Resposta:** ✅ Sim! OWNER e ADMIN sempre têm permissão.

**Regra de permissões:**
```python
# OWNER → Sempre pode
# ADMIN → Sempre pode
# PROFESSIONAL → Depende de salon.allow_custom_breaks
```

---

## Troubleshooting

### Dual-write não está criando ProfessionalBreak

**Possíveis causas:**

1. **Salão não permite custom breaks**
   ```sql
   SELECT allow_custom_breaks FROM salons WHERE id = X;
   -- Deve ser TRUE
   ```

2. **Break já existe**
   ```sql
   SELECT * FROM professional_breaks
   WHERE professional_id = X
   AND day_of_week = Y
   AND is_active = true;
   ```

3. **Validação de overlap falhou**
   - Checar logs: `grep "overlap" logs/app.log`

**Solução:**
```bash
# Verificar logs de dual-write
tail -f logs/app.log | grep "dual_write"

# Dashboard de sincronização
python -m app migration-status
```

### Dados inconsistentes entre WorkSchedule e ProfessionalBreak

**Resposta:** Executar script de validação:

```bash
# Validar sincronização
python scripts/migrate_breaks_to_professional_breaks.py --validate

# Corrigir inconsistências
python scripts/migrate_breaks_to_professional_breaks.py --fix-inconsistencies
```

### Cache não está invalidando

**Sintomas:**
- Mudanças não aparecem em `get_availability()`
- Slots antigos ainda visíveis

**Solução:**
```bash
# Verificar logs de cache invalidation
tail -f logs/app.log | grep "cache_invalidation"

# Forçar limpeza de cache
curl -X POST http://localhost:8000/api/v1/admin/clear-cache
```

---

## Rollback

### Como fazer rollback para sistema legado?

**Resposta:**
```bash
# 1. Desabilitar feature flag
# Em .env
USE_CUSTOM_BREAKS=False

# 2. Reiniciar aplicação
sudo systemctl restart zelo-api

# ✅ Sistema volta para WorkSchedule imediatamente
# ✅ Zero perda de dados (dual-write manteve sincronizado)
```

**Tempo:** < 1 minuto
**Downtime:** ~5 segundos
**Perda de dados:** Zero

### Posso fazer rollback parcial (por salão)?

**Resposta:** ✅ Sim!

```sql
-- Desabilitar para salão específico
UPDATE salons
SET allow_custom_breaks = false
WHERE id = 123;

-- ✅ Rollback imediato
-- ✅ Zero downtime
-- ✅ Outros salões não afetados
```

### Como validar que rollback funcionou?

**Resposta:**
```bash
# 1. Verificar feature flag
grep "USE_CUSTOM_BREAKS" .env
# Deve ser False

# 2. Testar availability
curl http://localhost:8000/api/v1/public/salon/seu-salao/availability

# 3. Verificar logs
tail -f logs/app.log | grep "custom_breaks_disabled"
# Esperado: [INFO] Custom breaks feature is DISABLED globally
```

---

## 📞 Suporte

### Onde encontro mais documentação?

- **[Tarefas Fase 4](./fase4_migration_tasks.md)** - Implementação completa
- **[Performance Benchmark](./fase4_performance_benchmark.md)** - Análise de overhead
- **[Procedimento Migração](./fase4_migration_procedure.md)** - Migração de dados
- **[Rollout Strategy](./fase4_rollout_strategy.md)** - Habilitação gradual
- **[Relatório de Testes](./fase4_test_report_e1.md)** - 277 testes validados

### Como reportar bugs?

GitHub Issues: https://github.com/ominia/zelo-api/issues

**Template:**
```
Título: [Dual-Write] Descrição breve

Descrição:
- O que esperava: ...
- O que aconteceu: ...
- Logs relevantes: ...
- Passos para reproduzir: ...
```

---

**Última Atualização:** 2025-11-18
**Responsável:** Equipe de Desenvolvimento
**Status:** ✅ Completo
