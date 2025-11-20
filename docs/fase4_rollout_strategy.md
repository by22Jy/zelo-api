# Fase 4: Estratégia de Rollout Gradual - Custom Breaks

**Data:** 2025-11-16
**Branch:** feature/permite-config-customizada-intervalos
**Status:** 📋 Planejado

---

## 📋 Sumário Executivo

Esta estratégia define o processo de habilitação gradual de custom breaks em produção, minimizando riscos e permitindo validação progressiva da funcionalidade.

**Contexto:**
- ✅ Sistema NÃO está em produção ainda
- ✅ Dual-write será implementado na Fase 4
- ✅ Feature flags permitem controle fino (global + por salão)
- ✅ Sistema de fallback garante continuidade

**Abordagem:**
- **Rollout em 5 fases** (teste → 1-2 salões → 10% → 50% → 100%)
- **Validação em cada etapa** antes de prosseguir
- **Rollback imediato** se problemas críticos forem detectados

---

## 🎯 1. Critérios de Seleção de Salões Piloto

### 1.1 Características Ideais

#### Perfil de Salão Piloto (Fase 2 - Primeiros Salões)

| Critério | Ideal | Razão |
|----------|-------|-------|
| **Tamanho** | Pequeno/Médio (2-5 profissionais) | Fácil de monitorar e reverter |
| **Volume de agendamentos** | Médio (50-200/semana) | Dados suficientes sem risco alto |
| **Complexidade de horários** | Média | Testa funcionalidade real |
| **Engajamento com produto** | Alto | Feedback rápido e construtivo |
| **Suporte técnico** | Disponível | Pode resolver issues rapidamente |
| **Horários variáveis** | Sim | Testa breaks em diferentes contextos |

---

#### Perfil de Salão para Expansão (Fase 3-4)

| Critério | Ideal | Razão |
|----------|-------|-------|
| **Tamanho** | Variado (mix de pequeno, médio, grande) | Valida escalabilidade |
| **Volume de agendamentos** | Alto (200+/semana) | Testa performance sob carga |
| **Complexidade de horários** | Alta | Valida cenários complexos |
| **Engajamento com produto** | Médio/Alto | Feedback contínuo |
| **Estabilidade operacional** | Alta | Menos risco de impacto negativo |

---

### 1.2 Critérios de Exclusão (Não Usar Como Piloto)

❌ **Salões a evitar na fase inicial:**
1. Salões com histórico de problemas técnicos
2. Salões com baixo engajamento (baixa resposta a suporte)
3. Salões em período crítico (ex: Black Friday, Natal)
4. Salões sem profissionais ativos
5. Salões com configuração incompleta

---

### 1.3 Checklist de Seleção

```markdown
## Checklist para Seleção de Salão Piloto

### Dados Básicos
- [ ] Nome do salão: _____________
- [ ] ID do salão: _____________
- [ ] Número de profissionais ativos: _____________
- [ ] Volume de agendamentos/semana: _____________

### Critérios Técnicos
- [ ] Possui work schedules configurados
- [ ] Tem agendamentos nos últimos 30 dias
- [ ] Não tem issues técnicos abertos
- [ ] Sistema de pagamento configurado
- [ ] Email/notificações funcionando

### Critérios de Negócio
- [ ] Engajamento alto (responde a suporte em < 24h)
- [ ] Feedback histórico positivo
- [ ] Não está em período crítico
- [ ] Aceita participar de programa piloto

### Critérios de Risco
- [ ] Tem backup de dados recente
- [ ] Tem horários de baixo movimento para testes
- [ ] Equipe de suporte ciente do teste
- [ ] Plano de rollback documentado

### Aprovação
- [ ] Aprovado por: _____________
- [ ] Data: _____________
```

---

## 📊 2. Métricas de Sucesso

### 2.1 Métricas de Performance

| Métrica | Baseline (Antigo) | Target (Novo) | Threshold Crítico |
|---------|-------------------|---------------|-------------------|
| **Tempo de resposta - Availability** | < 200ms | < 250ms | > 400ms ⛔ |
| **Tempo de resposta - Create Schedule** | < 150ms | < 200ms | > 300ms ⛔ |
| **Queries por operação** | 2-3 | 3-5 | > 8 ⛔ |
| **Taxa de cache hit** | ~70% | ~70% | < 50% ⛔ |
| **Uso de memória** | Baseline | +10% | +50% ⛔ |

**Como medir:**
```python
# scripts/measure_performance.py
import time
from app.services import AvailabilityService, WorkScheduleService

# Medir tempo de availability
start = time.time()
slots = AvailabilityService.get_available_slots(...)
duration_ms = (time.time() - start) * 1000

# Comparar com baseline
print(f"Duration: {duration_ms:.2f}ms (baseline: 200ms)")
```

---

### 2.2 Métricas de Funcionalidade

| Métrica | Target | Threshold Crítico |
|---------|--------|-------------------|
| **Taxa de erro em APIs** | < 0.1% | > 1% ⛔ |
| **Dual-write success rate** | > 99% | < 95% ⛔ |
| **Taxa de fallback para sistema antigo** | < 1% | > 10% ⛔ |
| **Inconsistências de dados** | 0 | > 5 ⛔ |
| **Agendamentos com conflito** | 0 | > 2 ⛔ |

**Como medir:**
```sql
-- Taxa de sucesso de dual-write (via logs)
SELECT
    COUNT(CASE WHEN success = true THEN 1 END) * 100.0 / COUNT(*) as success_rate
FROM dual_write_logs
WHERE created_at > NOW() - INTERVAL '24 hours';

-- Inconsistências de dados
SELECT COUNT(*) FROM work_schedules ws
LEFT JOIN professional_breaks pb ON (
    pb.professional_id = ws.professional_id
    AND pb.day_of_week = ws.day_of_week
    AND pb.break_type = 'RECURRING'
)
WHERE ws.break_start IS NOT NULL
AND pb.id IS NULL;
```

---

### 2.3 Métricas de Negócio

| Métrica | Target | Threshold Crítico |
|---------|--------|-------------------|
| **Agendamentos completados** | Baseline ±5% | -20% ⛔ |
| **Taxa de cancelamento** | Baseline ±2% | +10% ⛔ |
| **Taxa de no-show** | Baseline ±2% | +10% ⛔ |
| **Satisfação do cliente (NPS)** | Baseline ±5 pontos | -15 pontos ⛔ |
| **Tickets de suporte relacionados** | < 5/semana | > 20/semana ⛔ |

**Como medir:**
```sql
-- Agendamentos completados (últimos 7 dias)
SELECT COUNT(*)
FROM appointments
WHERE status = 'COMPLETED'
AND created_at > NOW() - INTERVAL '7 days'
AND salon_id IN (SELECT id FROM salons WHERE allow_custom_breaks = TRUE);

-- Comparar com baseline (7 dias anteriores)
SELECT COUNT(*)
FROM appointments
WHERE status = 'COMPLETED'
AND created_at BETWEEN NOW() - INTERVAL '14 days' AND NOW() - INTERVAL '7 days'
AND salon_id IN (...);
```

---

### 2.4 Dashboard de Métricas

**Arquivo:** `scripts/monitor_migration_status.py` (criado na Categoria C)

```bash
# Executar dashboard
python scripts/monitor_migration_status.py

# Output esperado:
╔══════════════════════════════════════════╗
║  Custom Breaks Migration Status          ║
╠══════════════════════════════════════════╣
║  Feature Flag (Global): ENABLED          ║
║  Total Salons: 15                        ║
║  Salons with Custom Breaks: 3 (20%)      ║
║  Active Professional Breaks: 47          ║
║                                          ║
║  Performance Metrics (24h)               ║
║  Avg Response Time: 180ms (✓)            ║
║  Dual-Write Success: 99.2% (✓)           ║
║  Error Rate: 0.05% (✓)                   ║
║                                          ║
║  Status: ALL METRICS HEALTHY             ║
╚══════════════════════════════════════════╝
```

---

## 📅 3. Cronograma de Rollout (5 Fases)

### Fase 0: Pré-Rollout (Staging/Dev) - Duração: 3-5 dias

**Objetivo:** Validar implementação completa em ambiente controlado

**Ações:**
1. ✅ Deploy de todo código da Fase 4 em staging
2. ✅ Executar migrations de banco de dados
3. ✅ Habilitar feature flags:
   ```bash
   # .env (staging)
   USE_CUSTOM_BREAKS=True
   ```
4. ✅ Criar 2-3 salões de teste
5. ✅ Executar smoke tests completos (Categoria E.2)
6. ✅ Validar performance benchmarks (Categoria E.3)

**Critérios de Sucesso:**
- [ ] Todos os testes passando (255+)
- [ ] Smoke tests 100% OK
- [ ] Performance dentro do target (< 20% degradação)
- [ ] Zero inconsistências de dados
- [ ] Logging funcionando corretamente

**Go/No-Go:** Aprovação de tech lead

---

### Fase 1: Salões de Teste Interno - Duração: 1-2 semanas

**Objetivo:** Validar com dados reais em salões internos/parceiros

**Ações:**
1. Selecionar 1-2 salões de teste (equipe interna ou parceiros próximos)
2. Habilitar feature flag:
   ```sql
   UPDATE salons
   SET allow_custom_breaks = TRUE
   WHERE id IN (1, 2);  -- IDs dos salões de teste
   ```
3. Migrar breaks existentes:
   ```bash
   python scripts/migrate_breaks_to_professional_breaks.py --salon-ids=1,2 --dry-run
   python scripts/migrate_breaks_to_professional_breaks.py --salon-ids=1,2
   ```
4. Treinar usuários (profissionais do salão)
5. Monitorar diariamente:
   - Logs de erro
   - Métricas de performance
   - Dual-write success rate
6. Coletar feedback qualitativo

**Volume Esperado:**
- 2-5 profissionais
- 50-200 agendamentos/semana
- 10-30 modificações de horário/semana

**Critérios de Sucesso:**
- [ ] Zero erros críticos por 1 semana
- [ ] Performance dentro do target
- [ ] Dual-write success rate > 99%
- [ ] Feedback positivo dos usuários
- [ ] Nenhum agendamento perdido/errado

**Rollback Trigger:**
- > 5 erros críticos em 24h
- Performance degradation > 50%
- Agendamento incorreto/perdido

**Go/No-Go:** Aprovação de product owner + tech lead

---

### Fase 2: Salões Piloto (Early Adopters) - Duração: 2-3 semanas

**Objetivo:** Validar com salões reais em produção

**Ações:**
1. Selecionar 3-5 salões piloto (critérios da seção 1.1)
2. Comunicar salões sobre novo recurso
3. Habilitar feature flag:
   ```sql
   UPDATE salons
   SET allow_custom_breaks = TRUE
   WHERE id IN (3, 4, 5, 6, 7);
   ```
4. Migrar breaks:
   ```bash
   python scripts/migrate_breaks_to_professional_breaks.py --salon-ids=3,4,5,6,7
   ```
5. Oferecer suporte dedicado (response time < 2h)
6. Monitorar 3x/dia:
   - Dashboard de métricas
   - Logs de erro
   - Tickets de suporte
7. Coletar feedback semanal

**Volume Esperado:**
- 10-25 profissionais
- 500-1000 agendamentos/semana
- 50-100 modificações de horário/semana

**Critérios de Sucesso:**
- [ ] Zero erros críticos por 2 semanas
- [ ] Performance dentro do target
- [ ] Dual-write success rate > 99%
- [ ] < 5 tickets de suporte/semana
- [ ] NPS ≥ baseline

**Rollback Trigger:**
- > 10 erros críticos em 24h
- > 20 tickets de suporte em 1 semana
- Performance degradation > 40%
- Perda de agendamentos

**Go/No-Go:** Aprovação de product owner + customer success + tech lead

---

### Fase 3: Rollout 10-20% - Duração: 3-4 semanas

**Objetivo:** Validar escalabilidade com carga significativa

**Ações:**
1. Selecionar 10-20% dos salões (mix de tamanhos)
2. Comunicação via email + in-app notification
3. Habilitar feature flag em lotes de 5-10 salões/dia:
   ```python
   # Script de habilitação gradual
   # scripts/enable_custom_breaks_batch.py
   ```
4. Migrar breaks em lotes (fora do horário de pico)
5. Monitorar 2x/dia:
   - Dashboard de métricas agregadas
   - Alertas automáticos
6. Coletar feedback via survey

**Volume Esperado:**
- 50-100 profissionais
- 2000-5000 agendamentos/semana
- 200-500 modificações de horário/semana

**Critérios de Sucesso:**
- [ ] Zero erros críticos por 3 semanas
- [ ] Performance dentro do target
- [ ] Dual-write success rate > 99%
- [ ] < 10 tickets de suporte/semana
- [ ] Taxa de adoção > 80% (salões usando custom breaks)

**Rollback Trigger:**
- > 20 erros críticos em 24h
- > 50 tickets de suporte em 1 semana
- Performance degradation > 30%
- Perda de agendamentos em múltiplos salões

**Go/No-Go:** Aprovação de product owner + customer success + tech lead

---

### Fase 4: Rollout 50% - Duração: 3-4 semanas

**Objetivo:** Preparação para rollout completo

**Ações:**
1. Habilitar para 50% dos salões restantes
2. Comunicação via múltiplos canais (email, in-app, blog)
3. Habilitar em lotes maiores (20-30 salões/dia)
4. Migrar breaks em background (processo automatizado)
5. Monitorar 1x/dia:
   - Dashboard agregado
   - Alertas automáticos para anomalias
6. Oferecer webinar/tutorial sobre custom breaks

**Volume Esperado:**
- 200-500 profissionais
- 10000+ agendamentos/semana
- 1000+ modificações de horário/semana

**Critérios de Sucesso:**
- [ ] Zero erros críticos por 4 semanas
- [ ] Performance estável
- [ ] Dual-write success rate > 99.5%
- [ ] < 15 tickets de suporte/semana
- [ ] Taxa de adoção > 85%

**Rollback Trigger:**
- > 50 erros críticos em 24h
- > 100 tickets de suporte em 1 semana
- Performance degradation > 25%
- Impacto negativo em NPS

**Go/No-Go:** Aprovação de product owner + customer success + tech lead + CEO

---

### Fase 5: Rollout 100% - Duração: Ongoing

**Objetivo:** Habilitação completa e deprecação do sistema antigo

**Ações:**
1. Habilitar para 100% dos salões
   ```sql
   UPDATE salons
   SET allow_custom_breaks = TRUE
   WHERE allow_custom_breaks = FALSE;
   ```
2. Migrar todos os breaks restantes
3. Monitorar continuamente (alertas automáticos)
4. Após 4 semanas de estabilidade, iniciar deprecação:
   ```python
   # Adicionar DeprecationWarning em APIs antigas
   warnings.warn(
       "WorkSchedule.break_start/end será removido em 3 meses. "
       "Use ProfessionalBreak.",
       DeprecationWarning
   )
   ```
5. Após 3 meses, remover campos antigos:
   - Migration para remover colunas `break_start/break_end`
   - Remover dual-write code
   - Cleanup de código antigo

**Volume Esperado:**
- Todos os salões
- Todos os profissionais
- Volume total de agendamentos

**Critérios de Sucesso:**
- [ ] 100% dos salões habilitados
- [ ] Performance estável por 4 semanas
- [ ] Zero inconsistências de dados
- [ ] Dual-write pode ser desabilitado (sistema novo 100% funcional)

**Deprecação Final (após 3 meses):**
- [ ] Migration para remover colunas antigas
- [ ] Remover dual-write code
- [ ] Atualizar documentação
- [ ] Celebrar migração completa! 🎉

---

## 🛠️ 4. Procedimentos Operacionais

### 4.1 Procedimento de Ativação para Salão

**Pré-requisitos:**
- [ ] Salão selecionado e aprovado
- [ ] Comunicação enviada ao salão
- [ ] Backup de dados realizado
- [ ] Equipe de suporte ciente

**Passo-a-passo:**

```bash
# 1. Verificar estado atual do salão
python scripts/check_salon_status.py --salon-id=123

# Output esperado:
# Salon ID: 123
# Name: Salão Exemplo
# allow_custom_breaks: False
# Professional count: 5
# WorkSchedules with breaks: 15
# Estimated migration time: 30s

# 2. Habilitar feature flag (dry-run)
python scripts/enable_custom_breaks.py --salon-id=123 --dry-run

# 3. Habilitar feature flag (real)
python scripts/enable_custom_breaks.py --salon-id=123

# 4. Migrar breaks existentes (dry-run)
python scripts/migrate_breaks_to_professional_breaks.py --salon-id=123 --dry-run

# 5. Migrar breaks existentes (real)
python scripts/migrate_breaks_to_professional_breaks.py --salon-id=123

# 6. Validar migração
python scripts/validate_migration.py --salon-id=123

# 7. Monitorar por 24h
python scripts/monitor_salon.py --salon-id=123 --duration=24h
```

**Scripts SQL Equivalentes:**

```sql
-- 1. Verificar estado atual
SELECT
    id, name, slug, allow_custom_breaks,
    (SELECT COUNT(*) FROM professionals WHERE salon_id = salons.id) as prof_count,
    (SELECT COUNT(*) FROM work_schedules ws
     JOIN professionals p ON p.id = ws.professional_id
     WHERE p.salon_id = salons.id AND ws.break_start IS NOT NULL) as breaks_count
FROM salons
WHERE id = 123;

-- 2. Habilitar feature flag
UPDATE salons
SET allow_custom_breaks = TRUE,
    updated_at = NOW()
WHERE id = 123;

-- 3. Verificar habilitação
SELECT id, name, allow_custom_breaks
FROM salons
WHERE id = 123;
```

---

### 4.2 Procedimento de Validação Pós-Ativação

**Checklist de Validação:**

```markdown
## Validação Pós-Ativação - Salão ID: ______

### Imediato (0-1h após ativação)
- [ ] Feature flag habilitado (allow_custom_breaks = TRUE)
- [ ] Breaks migrados corretamente (count match)
- [ ] Dual-write funcionando (check logs)
- [ ] Availability API respondendo (< 250ms)
- [ ] Zero erros em logs (últimos 10min)

### Curto Prazo (1-24h após ativação)
- [ ] Agendamentos sendo criados normalmente
- [ ] Modificações de schedule sincronizando
- [ ] Cache invalidation funcionando
- [ ] Performance dentro do target
- [ ] Zero tickets de suporte relacionados

### Médio Prazo (1-7 dias após ativação)
- [ ] Métricas de negócio estáveis (agendamentos ±5%)
- [ ] Dual-write success rate > 99%
- [ ] Zero inconsistências de dados
- [ ] Feedback positivo do salão
- [ ] Nenhum rollback necessário

### Aprovação Final
- [ ] Aprovado por: _____________
- [ ] Data: _____________
- [ ] Pode prosseguir para próximo salão: SIM / NÃO
```

**Script de Validação Automatizada:**

```bash
# Executar todas as validações
python scripts/validate_salon_activation.py --salon-id=123

# Output esperado:
✓ Feature flag enabled
✓ Breaks migrated (15/15)
✓ Dual-write working (100% success in last hour)
✓ Availability API healthy (avg 180ms)
✓ Zero errors in logs
✓ Performance within target
✓ Data consistency 100%

ALL CHECKS PASSED ✓
```

---

### 4.3 Procedimento de Rollback

**Quando fazer rollback:**
- Erros críticos (> threshold definido)
- Performance degradation severa (> 50%)
- Perda de agendamentos
- Solicitação explícita do salão
- Decisão de product/tech lead

**Passo-a-passo de Rollback:**

```bash
# 1. PARAR de habilitar novos salões
# (manual - comunicar equipe)

# 2. Desabilitar feature flag para salão afetado
python scripts/disable_custom_breaks.py --salon-id=123

# Equivalente SQL:
UPDATE salons SET allow_custom_breaks = FALSE WHERE id = 123;

# 3. Verificar que fallback está funcionando
python scripts/test_fallback.py --salon-id=123

# 4. (OPCIONAL) Remover ProfessionalBreaks criados via dual-write
# CUIDADO: Isso remove APENAS breaks criados via dual-write
# Breaks criados manualmente pelos profissionais são preservados
python scripts/cleanup_dual_write_breaks.py --salon-id=123 --dry-run
python scripts/cleanup_dual_write_breaks.py --salon-id=123

# 5. Invalidar cache
python scripts/invalidate_cache.py --salon-id=123

# 6. Validar que sistema está funcionando
python scripts/validate_rollback.py --salon-id=123

# 7. Comunicar salão sobre rollback
# (manual - customer success)

# 8. Investigar causa raiz
# (manual - engenharia)
```

**Tempo Esperado de Rollback:**
- ⚡ **Desabilitar feature flag:** < 1 minuto (imediato)
- ⚡ **Sistema volta a funcionar:** < 5 minutos (cache TTL)
- 🔧 **Cleanup completo:** 10-30 minutos (opcional)

**Impacto do Rollback:**
- ✅ **Zero downtime** (fallback é automático)
- ✅ **Zero perda de dados** (WorkSchedule.break_* ainda existe)
- ⚠️ **Breaks customizados criados manualmente são preservados** (não deletados)

---

### 4.4 Procedimento de Monitoramento Contínuo

**Diário (automatizado via cron):**
```bash
# Executar às 9h, 15h, 21h
0 9,15,21 * * * python scripts/monitor_migration_status.py --alert-on-issues

# Se issues detectados, enviar alerta via Slack/Email
```

**Semanal (manual):**
1. Review de métricas agregadas
2. Análise de tickets de suporte
3. Feedback qualitativo de salões
4. Decisão de go/no-go para próxima fase

**Mensal (manual):**
1. Report executivo para stakeholders
2. Review de roadmap
3. Ajustes em estratégia se necessário

---

## 📚 5. Referências

- **Análise de Impactos:** `docs/fase4_impact_analysis.md`
- **Feature Flag:** `docs/feature_flag_custom_breaks.md`
- **Rollback Plan:** `docs/rollback_plan_custom_breaks.md`
- **Fase 4 - Tarefas:** `docs/fase4_migration_tasks.md`

---

## ✅ Conclusão

**Estratégia de rollout gradual planejada e documentada.**

**Próximos Passos:**
1. ✅ Implementar scripts de habilitação/monitoramento (Categoria C)
2. ✅ Executar Fase 0 (Staging) após implementação completa
3. ✅ Selecionar salões piloto para Fase 1-2

**Fases de Rollout:** 5 fases (0 → 100%)
**Duração Total Estimada:** 10-15 semanas
**Critérios de Sucesso:** Definidos e mensuráveis

**Status:** ✅ Pronto para implementação

---

**Documento criado em:** 2025-11-16
**Responsável:** Equipe de Desenvolvimento
**Última revisão:** 2025-11-16
