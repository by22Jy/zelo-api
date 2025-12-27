# Fase 4: Métricas e Monitoramento - Documentação

**Criado em:** 2025-11-18
**Status:** ✅ Implementado
**Responsável:** Categoria C.2

---

## 📋 Índice

1. [Visão Geral](#visão-geral)
2. [Script de Monitoramento](#script-de-monitoramento)
3. [Métricas Implementadas](#métricas-implementadas)
4. [Queries SQL Úteis](#queries-sql-úteis)
5. [Exemplos de Uso](#exemplos-de-uso)
6. [Interpretação de Métricas](#interpretação-de-métricas)
7. [Alertas e Thresholds](#alertas-e-thresholds)

---

## 🎯 Visão Geral

O sistema de métricas permite monitorar a migração do sistema legado (`WorkSchedule.break_start/end`) para o novo sistema de custom breaks (`ProfessionalBreak`) em tempo real.

### Objetivos

- **Visibilidade:** Ver taxa de adoção de custom breaks
- **Validação:** Confirmar que dual-write está funcionando
- **Diagnóstico:** Identificar profissionais que precisam de migração
- **Decisão:** Embasar decisões sobre rollout gradual

### Ferramentas Disponíveis

| Ferramenta | Descrição | Uso |
|------------|-----------|-----|
| **monitor_migration_status.py** | Script Python para coletar métricas | CLI ou automação |
| **Queries SQL** | Queries diretas no banco de dados | Análise ad-hoc |
| **Logs estruturados** | Logging em tempo real | Debug e auditoria |

---

## 🚀 Script de Monitoramento

### Localização

```
scripts/monitor_migration_status.py
```

### Uso Básico

```bash
# Output formatado em tabela ASCII
python scripts/monitor_migration_status.py

# Output em JSON (para automação)
python scripts/monitor_migration_status.py --json

# Relatório detalhado por profissional
python scripts/monitor_migration_status.py --detailed

# Combinar JSON + detailed
python scripts/monitor_migration_status.py --json --detailed
```

### Exemplo de Output (Tabela)

```
╔════════════════════════════════════════════════╗
║  Custom Breaks Migration Status                ║
╠════════════════════════════════════════════════╣
║  Feature Flag (Global): ENABLED                ║
║  Total Salons: 15                              ║
║  Salons with Custom Breaks: 3 (20.0%)          ║
║  Active Professional Breaks: 47                ║
║  WorkSchedules with Break: 120                 ║
║  Sync Status: ✅ GOOD (98.5% sync rate)        ║
║  Overall Migration: PILOT_PHASE                ║
╚════════════════════════════════════════════════╝

💡 Dicas:
   - Use --json para output programático
   - Use --detailed para ver lista de profissionais
   - Execute periodicamente para acompanhar progresso
```

### Exemplo de Output (JSON)

```json
{
  "metrics": {
    "timestamp": "2025-11-18T10:30:00",
    "feature_flag": {
      "enabled": true,
      "env_var": "USE_CUSTOM_BREAKS"
    },
    "salons": {
      "total": 15,
      "with_custom_breaks_enabled": 3,
      "with_custom_breaks_disabled": 12,
      "adoption_rate_percent": 20.0
    },
    "professionals": {
      "total_active": 45,
      "with_custom_breaks": 12,
      "in_enabled_salons": 15,
      "without_custom_breaks": 33
    },
    "work_schedules": {
      "total": 280,
      "with_break": 120,
      "without_break": 160,
      "break_usage_percent": 42.9
    },
    "professional_breaks": {
      "total_active": 47,
      "recurring": 42,
      "ponctual": 5,
      "avg_per_professional": 3.9
    },
    "sync": {
      "total_schedules_with_break": 120,
      "synced": 118,
      "unsynced": 2,
      "sync_rate_percent": 98.3,
      "status": "GOOD"
    },
    "adoption": {
      "salon_adoption_percent": 20.0,
      "professional_adoption_percent": 26.7,
      "breaks_created": true,
      "overall_status": "PILOT_PHASE"
    }
  }
}
```

### Exemplo de Output (Detailed)

```
==================================================================================================
DETAILED REPORT - Professional Status
==================================================================================================
ID     Professional              Salon                     WS w/ Break  Custom Breaks   Needs Migration
--------------------------------------------------------------------------------------------------
10     João Silva                Salão Premium             4            4               ✅ No
15     Maria Santos              Salão Premium             3            3               ✅ No
25     Carlos Oliveira           Barbearia Clássica        5            0               ⚠️  YES
30     Ana Costa                 Spa Luxo                  2            2               ✅ No
--------------------------------------------------------------------------------------------------
Total professionals: 15
Needs migration: 1
```

---

## 📊 Métricas Implementadas

### 1. Feature Flag Status

**Descrição:** Status da feature flag global `USE_CUSTOM_BREAKS`

**Valores possíveis:**
- `enabled: true` - Feature habilitada globalmente
- `enabled: false` - Feature desabilitada globalmente

**Onde está definida:** `.env` → `USE_CUSTOM_BREAKS=true`

**Uso:**
```json
{
  "feature_flag": {
    "enabled": true,
    "env_var": "USE_CUSTOM_BREAKS"
  }
}
```

---

### 2. Salon Metrics

#### Total Salons
**Descrição:** Número total de salões cadastrados

#### Salons with Custom Breaks Enabled
**Descrição:** Salões com `allow_custom_breaks = true`

#### Adoption Rate
**Descrição:** Percentual de salões usando custom breaks

**Cálculo:**
```python
adoption_rate = (salons_with_custom_breaks / total_salons) * 100
```

**Thresholds:**
- `< 10%` - Testing phase
- `10-30%` - Pilot phase
- `30-70%` - Rollout in progress
- `> 70%` - Rollout complete

**Uso:**
```json
{
  "salons": {
    "total": 15,
    "with_custom_breaks_enabled": 3,
    "with_custom_breaks_disabled": 12,
    "adoption_rate_percent": 20.0
  }
}
```

---

### 3. Professional Metrics

#### Total Active Professionals
**Descrição:** Profissionais ativos no sistema

#### Professionals with Custom Breaks
**Descrição:** Profissionais que têm pelo menos 1 `ProfessionalBreak` ativo

#### Professionals in Enabled Salons
**Descrição:** Profissionais em salões que permitem custom breaks

#### Adoption Rate
**Descrição:** Percentual de profissionais usando custom breaks

**Cálculo:**
```python
adoption_rate = (professionals_with_breaks / total_professionals) * 100
```

**Uso:**
```json
{
  "professionals": {
    "total_active": 45,
    "with_custom_breaks": 12,
    "in_enabled_salons": 15,
    "without_custom_breaks": 33
  }
}
```

---

### 4. WorkSchedule Metrics

#### Total WorkSchedules
**Descrição:** Total de horários de trabalho ativos

#### With Break
**Descrição:** WorkSchedules com `break_start` e `break_end` definidos

#### Break Usage Percent
**Descrição:** Percentual de schedules que usam breaks

**Cálculo:**
```python
break_usage = (schedules_with_break / total_schedules) * 100
```

**Uso:**
```json
{
  "work_schedules": {
    "total": 280,
    "with_break": 120,
    "without_break": 160,
    "break_usage_percent": 42.9
  }
}
```

---

### 5. ProfessionalBreak Metrics

#### Total Active Breaks
**Descrição:** Total de `ProfessionalBreak` ativos

#### Recurring Breaks
**Descrição:** Breaks do tipo `RECURRING` (se repetem toda semana)

#### Ponctual Breaks
**Descrição:** Breaks do tipo `PONCTUAL` (data específica)

#### Average Breaks per Professional
**Descrição:** Média de breaks por profissional

**Cálculo:**
```python
avg = sum(breaks_count) / count(distinct professional_id)
```

**Uso:**
```json
{
  "professional_breaks": {
    "total_active": 47,
    "recurring": 42,
    "ponctual": 5,
    "avg_per_professional": 3.9
  }
}
```

---

### 6. Sync Metrics (Dual-Write Validation)

**Descrição:** Valida se dual-write está funcionando corretamente

#### Total Schedules with Break
**Descrição:** Total de `WorkSchedule` com break definido

#### Synced
**Descrição:** Schedules que TÊM um `ProfessionalBreak` correspondente

#### Unsynced
**Descrição:** Schedules que NÃO TÊM um `ProfessionalBreak` correspondente

#### Sync Rate
**Descrição:** Percentual de sincronização

**Cálculo:**
```python
sync_rate = (synced / total_schedules_with_break) * 100
```

#### Status
**Descrição:** Status geral de sincronização

**Valores:**
- `GOOD` - Sync rate ≥ 95%
- `WARNING` - Sync rate 80-94%
- `CRITICAL` - Sync rate < 80%

**Uso:**
```json
{
  "sync": {
    "total_schedules_with_break": 120,
    "synced": 118,
    "unsynced": 2,
    "sync_rate_percent": 98.3,
    "status": "GOOD"
  }
}
```

**⚠️ Importante:** Se `status != "GOOD"`, dual-write pode não estar funcionando corretamente!

---

### 7. Adoption Metrics

#### Salon Adoption
**Descrição:** Taxa de adoção baseada em salões

#### Professional Adoption
**Descrição:** Taxa de adoção baseada em profissionais

#### Overall Status
**Descrição:** Status geral da migração

**Valores possíveis:**
- `NOT_STARTED` - Adoção = 0%
- `TESTING_PHASE` - Adoção 1-19%
- `PILOT_PHASE` - Adoção 20-49%
- `ROLLOUT_PROGRESS` - Adoção 50-79%
- `ROLLOUT_COMPLETE` - Adoção ≥ 80%

**Uso:**
```json
{
  "adoption": {
    "salon_adoption_percent": 20.0,
    "professional_adoption_percent": 26.7,
    "breaks_created": true,
    "overall_status": "PILOT_PHASE"
  }
}
```

---

## 🗃️ Queries SQL Úteis

### Query 1: Salões com Custom Breaks Habilitados

```sql
-- Listar salões que permitem custom breaks
SELECT
    id,
    name,
    slug,
    allow_custom_breaks
FROM salons
WHERE allow_custom_breaks = TRUE
ORDER BY name;
```

---

### Query 2: Total de Professional Breaks por Profissional

```sql
-- Profissionais com mais custom breaks
SELECT
    p.id AS professional_id,
    p.name AS professional_name,
    s.name AS salon_name,
    COUNT(pb.id) AS breaks_count
FROM professionals p
LEFT JOIN professional_breaks pb ON pb.professional_id = p.id AND pb.is_active = TRUE
JOIN salons s ON s.id = p.salon_id
WHERE p.is_active = TRUE
GROUP BY p.id, p.name, s.name
ORDER BY breaks_count DESC, p.id;
```

---

### Query 3: WorkSchedules com Break vs ProfessionalBreaks

```sql
-- Verificar sincronização entre WorkSchedule e ProfessionalBreak
SELECT
    ws.id AS schedule_id,
    ws.professional_id,
    ws.day_of_week,
    ws.break_start,
    ws.break_end,
    CASE
        WHEN pb.id IS NOT NULL THEN 'SYNCED'
        ELSE 'UNSYNCED'
    END AS sync_status
FROM work_schedules ws
LEFT JOIN professional_breaks pb
    ON pb.professional_id = ws.professional_id
    AND pb.day_of_week = ws.day_of_week
    AND pb.break_type = 'RECURRING'
    AND pb.is_active = TRUE
WHERE ws.is_available = TRUE
    AND ws.break_start IS NOT NULL
    AND ws.break_end IS NOT NULL
ORDER BY sync_status, ws.professional_id;
```

---

### Query 4: Breaks Recorrentes vs Pontuais

```sql
-- Distribuição de tipos de breaks
SELECT
    break_type,
    COUNT(*) AS total,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM professional_breaks WHERE is_active = TRUE), 1) AS percentage
FROM professional_breaks
WHERE is_active = TRUE
GROUP BY break_type
ORDER BY total DESC;
```

---

### Query 5: Profissionais que Precisam de Migração

```sql
-- Profissionais com WorkSchedule.break mas sem ProfessionalBreak
SELECT DISTINCT
    p.id AS professional_id,
    p.name AS professional_name,
    s.id AS salon_id,
    s.name AS salon_name,
    COUNT(ws.id) AS schedules_with_break
FROM professionals p
JOIN salons s ON s.id = p.salon_id
JOIN work_schedules ws ON ws.professional_id = p.id
LEFT JOIN professional_breaks pb ON pb.professional_id = p.id AND pb.is_active = TRUE
WHERE p.is_active = TRUE
    AND ws.is_available = TRUE
    AND ws.break_start IS NOT NULL
    AND ws.break_end IS NOT NULL
    AND pb.id IS NULL
    AND s.allow_custom_breaks = TRUE
GROUP BY p.id, p.name, s.id, s.name
ORDER BY s.id, p.id;
```

---

## 💡 Exemplos de Uso

### Exemplo 1: Monitorar Progresso do Rollout

**Objetivo:** Acompanhar evolução da adoção de custom breaks

**Passo 1:** Executar script semanalmente
```bash
# Semana 1
python scripts/monitor_migration_status.py > metrics_week1.txt

# Semana 2
python scripts/monitor_migration_status.py > metrics_week2.txt

# Comparar
diff metrics_week1.txt metrics_week2.txt
```

**Passo 2:** Extrair métricas-chave
```bash
# Taxa de adoção de salões
grep "Salons with Custom Breaks" metrics_*.txt

# Output:
# metrics_week1.txt:║  Salons with Custom Breaks: 3 (20.0%)
# metrics_week2.txt:║  Salons with Custom Breaks: 5 (33.3%)
```

---

### Exemplo 2: Validar Dual-Write

**Objetivo:** Confirmar que dual-write está funcionando

**Comando:**
```bash
python scripts/monitor_migration_status.py --json | jq '.metrics.sync'
```

**Output esperado:**
```json
{
  "total_schedules_with_break": 120,
  "synced": 120,
  "unsynced": 0,
  "sync_rate_percent": 100.0,
  "status": "GOOD"
}
```

**Interpretação:**
- ✅ `sync_rate = 100%` → Dual-write funcionando perfeitamente
- ⚠️ `sync_rate < 95%` → Investigar falhas de dual-write
- 🔴 `sync_rate < 80%` → Dual-write provavelmente quebrado

---

### Exemplo 3: Identificar Profissionais para Migração

**Objetivo:** Listar profissionais que precisam de migração manual

**Comando:**
```bash
python scripts/monitor_migration_status.py --detailed | grep "⚠️  YES"
```

**Output:**
```
25     Carlos Oliveira           Barbearia Clássica        5            0               ⚠️  YES
```

**Ação:** Executar migração manual ou investigar por que dual-write não criou breaks para este profissional.

---

### Exemplo 4: Automação com Cron

**Objetivo:** Executar monitoramento diariamente e enviar para log

**Crontab:**
```bash
# Executar todo dia às 9h
0 9 * * * cd /path/to/zelo-api && python scripts/monitor_migration_status.py --json >> logs/migration_metrics.jsonl
```

**Análise posterior:**
```bash
# Métricas dos últimos 7 dias
tail -7 logs/migration_metrics.jsonl | jq '.metrics.adoption.overall_status'
```

---

## 📈 Interpretação de Métricas

### Cenário 1: Início da Migração

**Métricas observadas:**
```
Salons with Custom Breaks: 1 (5%)
Active Professional Breaks: 12
Sync Status: ✅ GOOD (100%)
Overall Migration: TESTING_PHASE
```

**Interpretação:**
- ✅ Apenas 1 salão piloto habilitado
- ✅ Dual-write funcionando (sync 100%)
- ✅ Fase de testes em andamento

**Próximo passo:** Habilitar mais 1-2 salões piloto

---

### Cenário 2: Rollout em Progresso

**Métricas observadas:**
```
Salons with Custom Breaks: 8 (53%)
Active Professional Breaks: 95
Sync Status: ✅ GOOD (97.5%)
Overall Migration: ROLLOUT_PROGRESS
```

**Interpretação:**
- ✅ Mais da metade dos salões migraram
- ✅ Dual-write estável (97.5%)
- ✅ Rollout progredindo bem

**Próximo passo:** Continuar rollout gradual, mirar 70-80%

---

### Cenário 3: Problema Detectado

**Métricas observadas:**
```
Salons with Custom Breaks: 5 (33%)
Active Professional Breaks: 47
Sync Status: 🔴 CRITICAL (65%)
Overall Migration: PILOT_PHASE
```

**Interpretação:**
- ⚠️ Adoção está OK (33%)
- 🔴 **PROBLEMA:** Sync rate muito baixo (65%)
- 🔴 35% dos schedules não têm ProfessionalBreak correspondente

**Ação imediata:**
1. Verificar logs de dual-write (filtrar por `"event": "dual_write"`)
2. Identificar erros recorrentes
3. Executar script de migração manual se necessário
4. Pausar rollout até resolver sync

---

### Cenário 4: Rollout Completo

**Métricas observadas:**
```
Salons with Custom Breaks: 14 (93%)
Active Professional Breaks: 198
Sync Status: ✅ GOOD (99.5%)
Overall Migration: ROLLOUT_COMPLETE
```

**Interpretação:**
- ✅ 93% dos salões migraram
- ✅ Dual-write estável (99.5%)
- ✅ Migração praticamente completa

**Próximo passo:** Considerar deprecar sistema legado (Fase 5)

---

## ⚠️ Alertas e Thresholds

### Alertas Críticos (Ação Imediata)

| Métrica | Threshold | Ação |
|---------|-----------|------|
| **Sync Rate** | < 80% | 🔴 Investigar dual-write, pausar rollout |
| **Feature Flag** | DISABLED | 🔴 Verificar configuração, custom breaks desabilitados globalmente |
| **Errors in Logs** | > 10/dia | 🔴 Analisar logs, identificar causa raiz |

### Alertas de Atenção (Monitorar)

| Métrica | Threshold | Ação |
|---------|-----------|------|
| **Sync Rate** | 80-95% | ⚠️ Monitorar de perto, investigar causas |
| **Adoption Stalled** | Sem mudança por 2 semanas | ⚠️ Avaliar bloqueios, acelerar rollout se possível |
| **Avg Breaks per Prof** | < 1.0 | ⚠️ Profissionais podem não estar criando breaks |

### Indicadores Positivos

| Métrica | Threshold | Status |
|---------|-----------|--------|
| **Sync Rate** | ≥ 95% | ✅ Dual-write funcionando bem |
| **Adoption Rate** | Crescendo | ✅ Rollout progredindo |
| **Overall Status** | ROLLOUT_PROGRESS ou COMPLETE | ✅ Migração em boa fase |

---

## 🔄 Monitoramento Contínuo

### Frequência Recomendada

| Fase | Frequência | Comando |
|------|-----------|---------|
| **Testing Phase** | Diária | `python scripts/monitor_migration_status.py` |
| **Pilot Phase** | 2-3x por semana | `python scripts/monitor_migration_status.py --detailed` |
| **Rollout Progress** | Semanal | `python scripts/monitor_migration_status.py --json` |
| **Rollout Complete** | Mensal | `python scripts/monitor_migration_status.py` |

### Checklist de Monitoramento

**Toda execução, verificar:**
- [ ] Feature flag está habilitada?
- [ ] Sync rate ≥ 95%?
- [ ] Adoption rate crescendo?
- [ ] Nenhum alerta crítico?

**Semanalmente, verificar:**
- [ ] Relatório detalhado (`--detailed`)
- [ ] Profissionais que precisam de migração
- [ ] Logs de dual-write (sem erros recorrentes)

**Mensalmente, analisar:**
- [ ] Tendência de adoção (gráfico de evolução)
- [ ] Métricas de performance (tempo de resposta)
- [ ] Feedback de usuários

---

## 📚 Referências

### Documentos Relacionados
- **Tasks da Categoria C:** [`docs/fase4_migration_tasks.md`](./fase4_migration_tasks.md) - Linha 728-850
- **Logging:** [`docs/fase4_logging.md`](./fase4_logging.md) - Logs estruturados
- **Rollout Strategy:** [`docs/fase4_rollout_strategy.md`](./fase4_rollout_strategy.md) - Estratégia de rollout
- **Impact Analysis:** [`docs/fase4_impact_analysis.md`](./fase4_impact_analysis.md) - Análise de riscos

### Código-Fonte
- **Script de Monitoramento:** `scripts/monitor_migration_status.py`
- **Models:** `app/models/professional_break.py`, `app/models/work_schedule.py`

---

**Última atualização:** 2025-11-18
**Status da Categoria C.2:** ✅ CONCLUÍDA
**Próxima tarefa:** C.3 - Dashboard CLI de Status da Migração
