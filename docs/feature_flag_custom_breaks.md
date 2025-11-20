# Feature Flag: Custom Professional Breaks (USE_CUSTOM_BREAKS)

**Status:** ✅ Implementado (Fase 3 - Etapa 5)
**Versão:** 1.0.0
**Data:** 2025-11-16

---

## 📋 Sumário

Este documento descreve a feature flag `USE_CUSTOM_BREAKS` que controla o sistema de intervalos customizados para profissionais.

---

## 🎯 Objetivo

Permitir habilitar/desabilitar globalmente o sistema de **intervalos customizados** (custom breaks) sem necessidade de redeploy da aplicação.

### Benefícios

- **Kill-switch em produção**: Desabilitar rapidamente em caso de bugs
- **Rollout gradual**: Ativar para alguns salões antes de liberar para todos
- **A/B testing**: Testar performance entre sistema antigo e novo
- **Zero downtime**: Reverter sem redeploy

---

## ⚙️ Configuração

### 1. Variável de Ambiente

**Arquivo:** `.env`

```bash
# Feature Flags
USE_CUSTOM_BREAKS=True  # Habilita sistema de intervalos customizados
```

**Valores aceitos:**
- `True` ou `true` ou `1` → Feature **habilitada**
- `False` ou `false` ou `0` → Feature **desabilitada**

**Default:** `True` (feature habilitada por padrão)

---

### 2. Controle por Salão

Além da flag global, cada salão possui sua própria configuração:

**Modelo:** `Salon`
**Campo:** `allow_custom_breaks: bool`
**Default:** `False`

```python
# Verificar se salão permite custom breaks
salon = db.query(Salon).filter(Salon.id == salon_id).first()
if salon.allow_custom_breaks:
    print("Salão permite intervalos customizados")
```

---

## 🔄 Lógica de Ativação (Combinada)

O sistema de custom breaks **só é ativado** quando:

```python
if settings.USE_CUSTOM_BREAKS and salon.allow_custom_breaks:
    # Usar intervalos customizados
    professional_breaks = ProfessionalBreakService.get_active_breaks_for_date(...)
else:
    # Usar sistema legado (WorkSchedule.break_start/break_end)
    break_ranges = []
```

### Tabela de Decisão

| USE_CUSTOM_BREAKS | salon.allow_custom_breaks | Resultado |
|-------------------|---------------------------|-----------|
| True | True | ✅ **Custom breaks ativado** |
| True | False | ❌ Usa WorkSchedule.break |
| False | True | ❌ Usa WorkSchedule.break |
| False | False | ❌ Usa WorkSchedule.break |

**Resumo:** Ambas flags devem ser `True` para ativar custom breaks.

---

## 📍 Locais de Implementação

### Arquivo 1: `app/core/config.py`
```python
# ============================================
# FEATURE FLAGS
# ============================================
USE_CUSTOM_BREAKS: bool = True
```

### Arquivo 2: `app/services/availability_service.py`

**Métodos afetados:**

1. **`_calculate_slots_for_professional()`** (linha ~314)
2. **`check_slot_availability()`** (linha ~531)
3. **`_is_professional_available()`** (linha ~672)

**Código aplicado em todos os 3 métodos:**

```python
# Buscar breaks customizados se feature flag habilitada E salão permite
if settings.USE_CUSTOM_BREAKS and salon.allow_custom_breaks:
    professional_breaks = ProfessionalBreakService.get_active_breaks_for_date(
        db=db,
        professional_id=professional.id,
        target_date=target_date
    )

    # Converter para break_ranges
    break_ranges = [
        (brk.start_time, brk.end_time)
        for brk in professional_breaks
    ]
else:
    # Feature desabilitada ou salão não permite: usar lista vazia
    break_ranges = []

# Fallback para break padrão do WorkSchedule se não houver breaks customizados
if not break_ranges and work_schedule.break_start and work_schedule.break_end:
    break_ranges = [(work_schedule.break_start, work_schedule.break_end)]
```

---

## 🧪 Como Testar

### Teste 1: Feature Habilitada (Padrão)

```bash
# .env
USE_CUSTOM_BREAKS=True
```

**Comportamento esperado:**
- ✅ Custom breaks são buscados do banco de dados
- ✅ Sistema funciona com múltiplos breaks por profissional
- ✅ Fallback para WorkSchedule.break quando não há custom breaks

### Teste 2: Feature Desabilitada

```bash
# .env
USE_CUSTOM_BREAKS=False
```

**Comportamento esperado:**
- ✅ Custom breaks **não** são buscados
- ✅ Sistema usa apenas `WorkSchedule.break_start/break_end`
- ✅ Backward compatibility 100%
- ✅ Performance idêntica ao sistema antigo

### Teste 3: Salão Não Permite (salon.allow_custom_breaks = False)

```bash
# .env
USE_CUSTOM_BREAKS=True

# Banco de dados
UPDATE salons SET allow_custom_breaks = FALSE WHERE id = 1;
```

**Comportamento esperado:**
- ✅ Custom breaks **não** são buscados para salão #1
- ✅ Outros salões com `allow_custom_breaks = True` continuam funcionando
- ✅ Controle granular por salão

---

## 🚀 Cenários de Uso

### Cenário 1: Rollout Gradual

1. **Fase 1:** `USE_CUSTOM_BREAKS=True` (global habilitado)
2. **Fase 2:** Ativar `allow_custom_breaks=True` para salão piloto
3. **Fase 3:** Monitorar métricas e bugs
4. **Fase 4:** Ativar para mais salões gradualmente

### Cenário 2: Bug em Produção

1. Detectar bug no sistema de custom breaks
2. **Ação imediata:** `USE_CUSTOM_BREAKS=False` (via .env ou variável de ambiente)
3. Reiniciar aplicação (sem redeploy!)
4. Sistema volta a usar WorkSchedule.break (legado)
5. Investigar e corrigir bug offline
6. Reativar: `USE_CUSTOM_BREAKS=True`

### Cenário 3: A/B Testing de Performance

**Grupo A:** `USE_CUSTOM_BREAKS=True` (novo sistema)
**Grupo B:** `USE_CUSTOM_BREAKS=False` (sistema legado)

Comparar métricas:
- Tempo de resposta de `/availability`
- Número de queries ao banco de dados
- Cache hit rate
- Experiência do usuário

---

## 📊 Monitoramento

### Métricas Recomendadas

```python
# Log quando feature está desabilitada
if not settings.USE_CUSTOM_BREAKS:
    logger.warning("USE_CUSTOM_BREAKS is disabled - using legacy break system")

# Log quando salão não permite
if settings.USE_CUSTOM_BREAKS and not salon.allow_custom_breaks:
    logger.info(f"Salon {salon.id} does not allow custom breaks")
```

### Alertas Sugeridos

- ⚠️ **Alerta:** Feature desabilitada em produção por mais de 1 hora
- 📊 **Métrica:** % de salões com `allow_custom_breaks=True`
- 🔍 **Trace:** Número de chamadas a `get_active_breaks_for_date()` vs esperado

---

## 🔧 Troubleshooting

### Problema 1: Custom breaks não estão sendo aplicados

**Checklist:**
1. ✅ `USE_CUSTOM_BREAKS=True` em `.env`?
2. ✅ `salon.allow_custom_breaks=True` no banco?
3. ✅ Breaks foram criados para o profissional?
4. ✅ Breaks estão ativos (`is_active=True`)?
5. ✅ Data/dia da semana corresponde aos breaks?

**Debug:**
```python
# Adicionar log temporário
logger.debug(f"USE_CUSTOM_BREAKS: {settings.USE_CUSTOM_BREAKS}")
logger.debug(f"salon.allow_custom_breaks: {salon.allow_custom_breaks}")
logger.debug(f"professional_breaks count: {len(professional_breaks)}")
```

### Problema 2: Performance degradada com feature habilitada

**Possíveis causas:**
- Cache não está funcionando
- Queries N+1 ao banco de dados
- TTL do cache muito baixo

**Solução:**
1. Verificar `CACHE_TTL_SECONDS` em `.env`
2. Monitorar cache hit rate
3. Considerar desabilitar temporariamente: `USE_CUSTOM_BREAKS=False`

---

## 📚 Referências

- **Código fonte:** `app/core/config.py:58`, `app/services/availability_service.py`
- **Modelo de dados:** `app/models/salon.py:74-80`, `app/models/professional_break.py`
- **Service:** `app/services/professional_break_service.py`
- **Documentação completa:** `docs/fase3_algoritmos_tasks.md`
- **Rollback plan:** `docs/rollback_plan_custom_breaks.md`

---

## ✅ Checklist de Ativação

Antes de ativar em produção:

- [ ] Testes automatizados passando (255 testes)
- [ ] Cache implementado e validado (Etapa 4)
- [ ] Feature flag testada em staging
- [ ] Documentação atualizada
- [ ] Procedimento de rollback documentado
- [ ] Monitoramento configurado
- [ ] Time treinado no procedimento de emergência
- [ ] `.env` em produção atualizado
- [ ] Salões pilotos selecionados

---

**Última atualização:** 2025-11-16
**Responsável:** Equipe de Desenvolvimento
**Versão do documento:** 1.0.0

---

## 🔄 Sistema de Dual-Write (Fase 4)

**Atualização:** 2025-11-18  
**Status:** ✅ Implementado

### Visão Geral

A partir da Fase 4, o sistema implementa **dual-write** para manter `WorkSchedule` e `ProfessionalBreak` sincronizados automaticamente.

### Como Funciona

Quando um `WorkSchedule` é modificado (create/update/delete):

1. **Operação principal** é executada normalmente
2. **Dual-write** sincroniza `ProfessionalBreak` automaticamente
3. **Fallback automático** garante funcionamento mesmo se dual-write falhar
4. **Logging estruturado** registra todas as operações

### Operações Suportadas

| Operação WorkSchedule | Ação ProfessionalBreak | Comportamento |
|----------------------|------------------------|---------------|
| CREATE com break | INSERT (se não existe) | Cria break recorrente |
| UPDATE adiciona break | INSERT | Cria break recorrente |
| UPDATE modifica break | UPDATE | Atualiza horários |
| UPDATE remove break | SOFT-DELETE | Desativa break |
| UPDATE muda dia | DELETE + INSERT | Move para novo dia |
| DELETE com break | SOFT-DELETE | Desativa break |

### Garantias do Dual-Write

- ✅ **Atomicidade:** Falha em dual-write NÃO quebra operação principal
- ✅ **Idempotência:** Re-executar não cria duplicatas
- ✅ **Rollback seguro:** Pode voltar para sistema legado a qualquer momento
- ✅ **Zero downtime:** Funciona transparentemente para usuários

### Impacto na Feature Flag

O dual-write funciona **independente** da feature flag `USE_CUSTOM_BREAKS`:

- **Flag ON:** Sistema usa ProfessionalBreak + dual-write mantém WorkSchedule
- **Flag OFF:** Sistema usa WorkSchedule + dual-write mantém ProfessionalBreak

Isso garante que **rollback é seguro** e não há perda de dados.

### Exemplo de Código

```python
# Criar WorkSchedule - Dual-write automático
schedule = WorkScheduleService.create_schedule(
    db,
    professional_id=1,
    data=WorkScheduleCreate(
        day_of_week=0,
        break_start=time(12, 0),  # ← Dual-write ativado
        break_end=time(13, 0)
    )
)
# ✅ WorkSchedule criado
# ✅ ProfessionalBreak criado (dual-write)
# ✅ Cache invalidado
```

### Monitoramento

```bash
# Ver status de sincronização
python -m app migration-status

# Output:
# ┌────────────────────────────────────┐
# │ Dual-Write Sync Status             │
# ├────────────────────────────────────┤
# │ WorkSchedules with break: 120      │
# │ ProfessionalBreaks created: 115    │
# │ Sync rate: 95.8%                   │
# └────────────────────────────────────┘
```

### Logging

Todos os eventos de dual-write são logados com estrutura padronizada:

```python
logger.info(
    "Dual-write success: ProfessionalBreak criado",
    extra={
        "event": "dual_write",
        "operation": "create_success",
        "professional_id": 123,
        "day_of_week": 0,
        "schedule_id": 456
    }
)
```

**Operações registradas:**
- `create_success` - Break criado com sucesso
- `create_skip_duplicate` - Skip silencioso (já existe)
- `update_success` - Break atualizado
- `delete_success` - Break deletado
- `create_error` - Erro em criação (não quebra operação)

### Performance

| Métrica | Valor | Análise |
|---------|-------|---------|
| Overhead médio | +15.15ms | ✅ Aceitável |
| Queries extras | +3-4 | ✅ Justificado |
| Taxa de sucesso | >99% | ✅ Alta confiabilidade |

Ver `docs/fase4_performance_benchmark.md` para detalhes completos.

### Documentação Relacionada

- **[Tarefas Fase 4](./fase4_migration_tasks.md)** - Implementação completa
- **[Performance Benchmark](./fase4_performance_benchmark.md)** - Análise de overhead
- **[Procedimento Migração](./fase4_migration_procedure.md)** - Migração de dados

---

**Última Atualização:** 2025-11-18  
**Versão do Documento:** 1.1.0 (Fase 4)
