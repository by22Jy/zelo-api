# Procedimento de Migração - Custom Breaks

**Data de criação:** 2025-11-18
**Status:** Preparado (aguardando dados de produção)
**Responsável:** Equipe de Desenvolvimento
**Fase:** 4 - Migração e Dual-Write

---

## 📑 Índice

1. [Introdução](#1-introdução)
2. [Checklist Pré-Migração](#2-checklist-pré-migração)
3. [Procedimento de Execução](#3-procedimento-de-execução)
4. [Monitoramento Pós-Migração](#4-monitoramento-pós-migração)
5. [Rollback (Se Necessário)](#5-rollback-se-necessário)
6. [Cenários Especiais](#6-cenários-especiais)
7. [Troubleshooting](#7-troubleshooting)
8. [Anexos](#8-anexos)

---

## 1. INTRODUÇÃO

Este documento descreve o procedimento completo para migrar dados do sistema legado de intervalos (WorkSchedule.break_start/end) para o novo sistema de custom breaks (ProfessionalBreak).

### 1.1 Quando Executar

Execute esta migração quando:

- ✅ Sistema entrou em produção
- ✅ Período de dual-write ativo (1-2 semanas mínimo)
- ✅ Houver dados reais de WorkSchedules com breaks para migrar
- ✅ Janela de manutenção agendada (recomendado, mas não obrigatório)

### 1.2 Pré-requisitos

Antes de executar a migração, certifique-se de que:

- ✅ **Fase 4 concluída:** Dual-write implementado e ativo
- ✅ **Sistema em produção:** Com dados reais de WorkSchedules
- ✅ **Backup recente:** Backup completo do banco de dados (< 24h)
- ✅ **Testes passando:** 265+ testes de integração passando
- ✅ **Dual-write validado:** Logs confirmam sincronização funcionando

### 1.3 Visão Geral do Processo

```
┌─────────────────────────────────────────────────────────────────┐
│                    PROCESSO DE MIGRAÇÃO                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. PREPARAÇÃO (1-2 dias antes)                                │
│     └─ Backup do banco                                         │
│     └─ Validação do ambiente                                   │
│     └─ Comunicação com equipes                                 │
│                                                                 │
│  2. DRY-RUN (4 horas antes)                                    │
│     └─ Executar simulação                                      │
│     └─ Analisar relatório                                      │
│     └─ Validar contagens                                       │
│                                                                 │
│  3. EXECUÇÃO REAL (janela de manutenção)                       │
│     └─ Executar migração                                       │
│     └─ Validar resultados                                      │
│     └─ Verificar integridade                                   │
│                                                                 │
│  4. MONITORAMENTO (primeiras 24h)                              │
│     └─ Monitorar logs                                          │
│     └─ Verificar métricas                                      │
│     └─ Validar agendamentos                                    │
│                                                                 │
│  5. VALIDAÇÃO FINAL (primeira semana)                          │
│     └─ Confirmar estabilidade                                  │
│     └─ Coletar feedback                                        │
│     └─ Documentar resultados                                   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 1.4 Impacto e Riscos

**Impacto no Sistema:**
- ⚠️ Migração adiciona registros em `professional_breaks`
- ✅ Não modifica dados existentes em `work_schedules`
- ✅ Não quebra agendamentos existentes
- ✅ Sistema continua operacional durante migração

**Riscos Identificados:**
1. **Duplicatas:** Mitigado por verificação pré-criação
2. **Performance:** Mitigado por commits em batch
3. **Inconsistência:** Mitigado por validações pós-migração
4. **Rollback complexo:** Mitigado por soft-delete e script de reversão

---

## 2. CHECKLIST PRÉ-MIGRAÇÃO

### 2.1 Preparação (1-2 dias antes)

#### ✅ Backups

- [ ] **Backup completo executado:**
  ```bash
  # Executar backup do banco de dados
  pg_dump -h localhost -U zelo_user -d zelo_api -F c -b -v -f \
    /backups/zelo_api_pre_migration_$(date +%Y%m%d).dump
  ```

- [ ] **Backup testado (restore em ambiente de teste):**
  ```bash
  # Criar database de teste
  createdb -h localhost -U zelo_user zelo_api_test

  # Restore do backup
  pg_restore -h localhost -U zelo_user -d zelo_api_test \
    /backups/zelo_api_pre_migration_20251118.dump

  # Validar que restore funcionou
  psql -h localhost -U zelo_user -d zelo_api_test -c "SELECT COUNT(*) FROM work_schedules;"
  ```

- [ ] **Backup armazenado em local seguro:**
  - Armazenado em: `/backups/` e cópia em S3/cloud
  - Data do backup: __________
  - Tamanho do arquivo: __________

- [ ] **Comando de restore documentado:**
  ```bash
  # EM CASO DE NECESSIDADE DE ROLLBACK TOTAL:
  # 1. Parar aplicação
  sudo systemctl stop zelo-api

  # 2. Restore do backup
  pg_restore -h localhost -U zelo_user -d zelo_api \
    /backups/zelo_api_pre_migration_20251118.dump --clean

  # 3. Reiniciar aplicação
  sudo systemctl start zelo-api
  ```

#### ✅ Validação do Ambiente

- [ ] **Feature flag `USE_CUSTOM_BREAKS` verificada:**
  ```python
  # Verificar em app/core/config.py ou .env
  USE_CUSTOM_BREAKS=true
  ```
  - Status atual: ☐ ENABLED ☐ DISABLED

- [ ] **Dual-write ativo e funcionando:**
  ```bash
  # Verificar logs de dual-write nas últimas 24h
  grep "dual_write" /var/log/zelo-api/app.log | tail -50

  # Deve mostrar eventos como:
  # - dual_write.create_success
  # - dual_write.update_success
  # - dual_write.delete_success
  ```
  - Eventos encontrados: __________
  - Taxa de sucesso: __________ % (esperado: > 95%)

- [ ] **Nenhum erro crítico nos últimos 7 dias:**
  ```bash
  # Verificar erros críticos
  grep "ERROR" /var/log/zelo-api/app.log | grep -i "professional_break\|work_schedule" | wc -l
  ```
  - Erros encontrados: __________ (esperado: 0 ou próximo de 0)

- [ ] **Testes de integração passando:**
  ```bash
  # Executar suite de testes
  pytest tests/integration/ -v
  ```
  - Resultado: ☐ 265+ testes passando ☐ Falhas encontradas

#### ✅ Comunicação

- [ ] **Equipe de desenvolvimento notificada:**
  - Data/hora da migração: __________
  - Canal de comunicação: Slack #dev-team
  - Responsável pela execução: __________

- [ ] **Equipe de suporte notificada:**
  - Possíveis impactos comunicados
  - Procedimento de escalação definido
  - Contato de emergência disponível

- [ ] **Clientes (salões) notificados (se downtime necessário):**
  - ⚠️ Se migração em horário de pico, notificar com antecedência
  - ✅ Se migração em horário de baixo tráfego, notificação pode ser opcional

- [ ] **Plano de rollback comunicado:**
  - Critérios para rollback definidos
  - Responsável pela decisão de rollback: __________

#### ✅ Preparação do Script

- [ ] **Script de migração revisado:**
  ```bash
  # Verificar que script existe e tem versão correta
  ls -lh scripts/migrate_breaks_to_professional_breaks.py
  head -20 scripts/migrate_breaks_to_professional_breaks.py
  ```

- [ ] **Dry-run executado em staging:**
  ```bash
  # Executar dry-run em ambiente de staging
  python scripts/migrate_breaks_to_professional_breaks.py --verbose
  ```
  - Resultado: ☐ Sucesso ☐ Erro encontrado

- [ ] **Relatório de dry-run analisado:**
  - Total de schedules a migrar: __________
  - Skips esperados: __________
  - Erros encontrados: __________ (esperado: 0)

- [ ] **Tempo estimado calculado:**
  - Estimativa: __________ minutos
  - Baseado em: __________ schedules com break

### 2.2 Validação de Dados (4 horas antes)

#### ✅ Contagem de Registros

Execute as queries abaixo e documente os resultados:

```sql
-- 1. Total de WorkSchedules com break
SELECT COUNT(*) AS work_schedules_with_break
FROM work_schedules
WHERE break_start IS NOT NULL;
```
- **Resultado:** __________ registros

```sql
-- 2. ProfessionalBreaks já existentes
SELECT COUNT(*) AS professional_breaks_active
FROM professional_breaks
WHERE is_active = true;
```
- **Resultado:** __________ registros

```sql
-- 3. Distribuição por dia da semana
SELECT
    day_of_week,
    COUNT(*) as total
FROM work_schedules
WHERE break_start IS NOT NULL
GROUP BY day_of_week
ORDER BY day_of_week;
```
- **Resultado (copiar output):**
  ```



  ```

#### ✅ Verificação de Consistência

- [ ] **Todos os WorkSchedules têm professional_id válido:**
  ```sql
  -- Deve retornar 0
  SELECT COUNT(*)
  FROM work_schedules ws
  LEFT JOIN professionals p ON ws.professional_id = p.id
  WHERE ws.break_start IS NOT NULL AND p.id IS NULL;
  ```
  - Resultado: __________ (esperado: 0)

- [ ] **Todos os breaks têm horários válidos:**
  ```sql
  -- Deve retornar 0
  SELECT COUNT(*)
  FROM work_schedules
  WHERE break_start IS NOT NULL
    AND break_end <= break_start;
  ```
  - Resultado: __________ (esperado: 0)

- [ ] **Nenhum dado corrompido identificado:**
  - ☐ Todos os checks acima passaram

---

## 3. PROCEDIMENTO DE EXECUÇÃO

### 3.1 Fase 1: Dry-Run (Simulação)

**Objetivo:** Validar o que será executado SEM modificar dados

**Duração estimada:** 2-5 minutos

**Passos:**

1. **Executar dry-run:**
   ```bash
   cd /home/fabio/Repos/ominia/zelo-api

   # Dry-run com logging detalhado
   python scripts/migrate_breaks_to_professional_breaks.py --verbose
   ```

2. **Analisar output do console:**
   - ✅ Validações pré-migração passaram?
   - ✅ Total de schedules identificados correto?
   - ✅ Nenhum erro reportado?
   - ✅ Relatório ASCII exibido corretamente?

3. **Analisar relatório JSON:**
   ```bash
   # O relatório é salvo automaticamente como:
   # migration_YYYYMMDD_HHMMSS_report.json

   # Visualizar relatório
   cat migration_*_report.json | jq '.'
   ```

4. **Validar métricas do relatório:**
   ```json
   {
     "pre_migration": {
       "work_schedules_with_break": X  // Deve bater com query manual
     },
     "migration_stats": {
       "processed": X,
       "migrated": Y,   // Quantos SERIAM criados
       "skipped": Z,    // Quantos já existem
       "errors": 0      // DEVE ser 0
     },
     "post_migration": {
       "validation_passed": true  // DEVE ser true
     }
   }
   ```

5. **Verificar que NADA foi modificado:**
   ```sql
   -- Deve retornar 0 (nenhum break migrado criado)
   SELECT COUNT(*)
   FROM professional_breaks
   WHERE reason LIKE 'Migrado automaticamente%';
   ```

6. **Checklist de validação do dry-run:**
   - [ ] Total de schedules identificados: __________ (esperado: ≈ contagem manual)
   - [ ] Erros encontrados: __________ (esperado: 0)
   - [ ] Skips identificados: __________ (breaks que já existem)
   - [ ] Validações passaram: ☐ SIM ☐ NÃO
   - [ ] Nenhum dado foi modificado: ☐ CONFIRMADO

**⚠️ IMPORTANTE:** Se houver erros no dry-run, **NÃO prossiga para execução real**. Investigue e corrija os erros primeiro.

---

### 3.2 Fase 2: Execução Real

**Objetivo:** Executar migração de dados

**Duração estimada:** 5-30 minutos (dependendo do volume)

**⚠️ JANELA DE MANUTENÇÃO:**
- Recomendado: Horário de baixo tráfego (madrugada, final de semana)
- Não obrigatório, mas reduz impacto

**Passos:**

1. **Confirmar prontidão:**
   - [ ] Dry-run executado com sucesso
   - [ ] Backup confirmado
   - [ ] Equipes notificadas
   - [ ] Responsável identificado

2. **Executar migração:**
   ```bash
   cd /home/fabio/Repos/ominia/zelo-api

   # Executar de verdade com logging detalhado e output customizado
   python scripts/migrate_breaks_to_professional_breaks.py \
     --execute \
     --verbose \
     --output /tmp/migration_production_$(date +%Y%m%d_%H%M%S).json
   ```

3. **Monitorar execução em tempo real:**

   Durante a execução, você verá logs como:
   ```
   ======================================================================
   INICIANDO MIGRAÇÃO - ID: migration_20251118_143052
   Modo: EXECUÇÃO REAL
   ======================================================================

   🔍 Executando validações pré-migração...
     ✅ Conexão com banco: OK
     ✅ Tabela work_schedules: OK (150 registros)
     ✅ Tabela professional_breaks: OK (10 registros)
     ℹ️  Feature flag USE_CUSTOM_BREAKS: ENABLED

   ✅ Todas as validações pré-migração passaram

   📊 Encontrados 45 WorkSchedules com breaks

   🔄 Iniciando migração de 45 registros...
      Batch size: 50 registros por commit

     Progresso: 10/45 (Migrados: 8, Skipped: 2, Erros: 0)
     Progresso: 20/45 (Migrados: 17, Skipped: 3, Erros: 0)
     ...

   ✅ Migração concluída!
      Processados: 45
      ✅ Migrados: 35
      ⏭️  Skipped: 10
      ❌ Erros: 0
   ```

4. **Aguardar conclusão:**
   - ✅ Aguarde até ver "✅ Migração concluída!"
   - ⚠️ Se houver erros, o script registrará mas continuará
   - 🔴 Se houver muitos erros (> 5%), considere interromper

5. **Tempo estimado por volume:**
   - Pequeno (< 100 schedules): 1-2 minutos
   - Médio (100-1000 schedules): 5-10 minutos
   - Grande (> 1000 schedules): 15-30 minutos

---

### 3.3 Fase 3: Validação Pós-Migração

**Objetivo:** Confirmar que migração foi bem-sucedida

**Duração estimada:** 5-10 minutos

**Passos:**

1. **Analisar relatório final:**

   O script exibe um relatório ASCII ao final:
   ```
   ╔====================================================================╗
   ║          RELATÓRIO DE MIGRAÇÃO - WorkSchedule → ProfessionalBreak ║
   ╠====================================================================╣
   ║  Modo: EXECUÇÃO REAL                                               ║
   ║  ...                                                               ║
   ╠====================================================================╣
   ║  STATUS: ✅ MIGRAÇÃO CONCLUÍDA COM SUCESSO                         ║
   ╚====================================================================╝
   ```

2. **Verificações automáticas (script já faz):**
   - ✅ Contagem de registros
   - ✅ Integridade de dados
   - ✅ Detecção de duplicatas

3. **Verificações manuais:**

   **a) Verificar total de breaks migrados:**
   ```sql
   SELECT COUNT(*) AS breaks_migrados
   FROM professional_breaks
   WHERE reason LIKE 'Migrado automaticamente%'
     AND is_active = true;
   ```
   - **Esperado:** Aproximadamente igual ao número de WorkSchedules com break
   - **Resultado:** __________ registros

   **b) Verificar que todos são RECURRING:**
   ```sql
   SELECT break_type, COUNT(*)
   FROM professional_breaks
   WHERE reason LIKE 'Migrado%'
     AND is_active = true
   GROUP BY break_type;
   ```
   - **Esperado:** Todos devem ser RECURRING
   - **Resultado:**
     ```

     ```

   **c) Sample de dados migrados (verificar se horários estão corretos):**
   ```sql
   SELECT
       pb.id,
       pb.professional_id,
       pb.day_of_week,
       pb.start_time,
       pb.end_time,
       pb.reason
   FROM professional_breaks pb
   WHERE pb.reason LIKE 'Migrado%'
     AND pb.is_active = true
   LIMIT 10;
   ```
   - **Resultado:** (verificar que horários fazem sentido)
     ```


     ```

   **d) Comparar com WorkSchedule original:**
   ```sql
   SELECT
       ws.id AS ws_id,
       ws.professional_id,
       ws.day_of_week,
       ws.break_start AS ws_break_start,
       ws.break_end AS ws_break_end,
       pb.id AS pb_id,
       pb.start_time AS pb_start,
       pb.end_time AS pb_end,
       CASE
           WHEN ws.break_start = pb.start_time AND ws.break_end = pb.end_time
           THEN '✅ Match'
           ELSE '❌ Mismatch'
       END AS validation
   FROM work_schedules ws
   LEFT JOIN professional_breaks pb ON (
       pb.professional_id = ws.professional_id
       AND pb.day_of_week = ws.day_of_week
       AND pb.break_type = 'RECURRING'
       AND pb.is_active = true
       AND pb.reason LIKE 'Migrado%'
   )
   WHERE ws.break_start IS NOT NULL
   LIMIT 20;
   ```
   - **Esperado:** Todos devem ter '✅ Match'
   - **Resultado:**
     ```


     ```

4. **Checklist de validação pós-migração:**
   - [ ] Contagem de registros OK (migrados ≈ schedules com break)
   - [ ] Sample de dados OK (horários corretos)
   - [ ] Nenhum erro no relatório JSON
   - [ ] Logs estruturados confirmam sucesso
   - [ ] Nenhuma duplicata detectada
   - [ ] Comparação WorkSchedule vs ProfessionalBreak: ☐ 100% match

**✅ SE TODAS AS VALIDAÇÕES PASSARAM:** Migração bem-sucedida! Prossiga para monitoramento.

**❌ SE HOUVER FALHAS:** Veja seção [5. Rollback](#5-rollback-se-necessário).

---

## 4. MONITORAMENTO PÓS-MIGRAÇÃO

### 4.1 Primeiras 24 Horas

**Objetivo:** Garantir estabilidade do sistema após migração

**Ações:**

1. **Dashboard de status:**
   ```bash
   # Verificar status da migração
   python -m app migration-status --detailed
   ```

2. **Monitorar logs de dual-write:**
   ```bash
   # Logs de sincronização (últimas 50 linhas)
   grep "dual_write" /var/log/zelo-api/app.log | tail -50

   # Contar eventos por tipo
   grep "dual_write" /var/log/zelo-api/app.log | \
     grep -oP 'operation":\s*"\K[^"]+' | sort | uniq -c
   ```
   - **Esperado:** Maioria de eventos "success"
   - **Alertar se:** Muitos eventos "error" ou "skip"

3. **Verificar erros relacionados a breaks:**
   ```bash
   # Erros relacionados a ProfessionalBreak (últimas 20 linhas)
   grep "ERROR" /var/log/zelo-api/app.log | \
     grep "professional_break" | tail -20
   ```
   - **Esperado:** 0 ou pouquíssimos erros
   - **Alertar se:** > 10 erros em 24h

4. **Monitorar métricas-chave:**

   Execute a cada 6 horas nas primeiras 24h:

   ```bash
   # Verificar taxa de sincronização
   python -m app migration-status --json | jq '.sync_metrics'
   ```

   **Métricas esperadas:**
   - Taxa de sincronização (dual-write): > 99%
   - Erros de validação: < 1%
   - Performance de availability: degradação < 20%

5. **Checklist de monitoramento (primeiras 24h):**
   - [ ] Hora 0: Migração concluída ✅
   - [ ] Hora 1: Logs verificados - OK
   - [ ] Hora 6: Métricas verificadas - OK
   - [ ] Hora 12: Métricas verificadas - OK
   - [ ] Hora 24: Métricas verificadas - OK

### 4.2 Primeira Semana

**Objetivo:** Validar estabilidade a longo prazo

**Ações:**

1. **Validar agendamentos:**
   - [ ] Agendamentos sendo criados normalmente
   - [ ] Breaks aparecem corretamente na UI/API
   - [ ] Nenhum slot duplicado aparece
   - [ ] Cálculo de availability correto

2. **Monitorar feedback:**
   - [ ] Nenhuma reclamação de salões sobre horários incorretos
   - [ ] Nenhum agendamento em horário de break
   - [ ] Performance mantida (tempo de resposta < 500ms)

3. **Checklist semanal:**
   - [ ] Dia 1: Validação imediata ✅
   - [ ] Dia 2: Monitoramento de logs
   - [ ] Dia 3: Verificação de métricas
   - [ ] Dia 5: Feedback de usuários coletado
   - [ ] Dia 7: Validação final - sistema estável

---

## 5. ROLLBACK (Se Necessário)

### 5.1 Quando Fazer Rollback

**Critérios para rollback imediato:**

Execute rollback se:

- ❌ **Erros críticos:** > 5% dos registros com erro
- ❌ **Dados corrompidos:** Horários inválidos detectados
- ❌ **Performance degradada:** > 50% de degradação
- ❌ **Agendamentos falhando:** Clientes não conseguem agendar
- ❌ **Feedback negativo massivo:** Múltiplas reclamações em < 2h

**Decisão de rollback:**
- Responsável pela decisão: __________
- Critério: Se 2 ou mais critérios acima forem atendidos

### 5.2 Procedimento de Rollback

**Opção 1: Reverter via Script (Recomendado)**

Deleta apenas ProfessionalBreaks criados pela migração:

```bash
cd /home/fabio/Repos/ominia/zelo-api

# Dry-run do rollback (simular)
python scripts/migrate_breaks_to_professional_breaks.py --rollback

# Executar rollback de verdade
python scripts/migrate_breaks_to_professional_breaks.py --rollback --execute

# Confirmação será solicitada:
# "⚠️  ATENÇÃO: Isso deletará X ProfessionalBreaks migrados!"
# "Digite 'yes' para confirmar:"
```

**Importante:**
- Script faz **soft-delete** (`is_active = false`)
- Deleta APENAS breaks com `reason LIKE 'Migrado automaticamente%'`
- Não afeta breaks criados manualmente

**Opção 2: Reverter via SQL (Emergencial)**

Se o script não estiver disponível:

```sql
-- CUIDADO: Isso faz soft-delete de todos os breaks migrados
UPDATE professional_breaks
SET is_active = false,
    updated_at = NOW()
WHERE reason LIKE 'Migrado automaticamente%'
  AND is_active = true;

-- Verificar quantos foram desativados
SELECT COUNT(*) FROM professional_breaks
WHERE reason LIKE 'Migrado%' AND is_active = false;
```

**Opção 3: Restore de Backup (Último Recurso)**

Se houver corrupção grave de dados:

```bash
# 1. Parar aplicação
sudo systemctl stop zelo-api

# 2. Backup do estado atual (por segurança)
pg_dump -h localhost -U zelo_user -d zelo_api -F c -b -v -f \
  /backups/zelo_api_before_restore_$(date +%Y%m%d_%H%M%S).dump

# 3. Restore do backup pré-migração
pg_restore -h localhost -U zelo_user -d zelo_api \
  /backups/zelo_api_pre_migration_20251118.dump --clean

# 4. Reiniciar aplicação
sudo systemctl start zelo-api

# 5. Validar que sistema voltou ao normal
curl http://localhost:8000/health
```

### 5.3 Pós-Rollback

Após executar rollback:

1. **Validar que sistema voltou ao estado anterior:**
   ```sql
   -- Verificar que breaks migrados foram removidos
   SELECT COUNT(*) FROM professional_breaks
   WHERE reason LIKE 'Migrado%' AND is_active = true;
   -- Esperado: 0
   ```

2. **Verificar que agendamentos funcionam:**
   - Testar criação de agendamento via API
   - Verificar cálculo de availability
   - Confirmar que breaks do WorkSchedule são aplicados

3. **Documentar causa do rollback:**
   - [ ] Criar issue/ticket para investigação
   - [ ] Documentar problema encontrado
   - [ ] Coletar logs e evidências
   - [ ] Anexar relatório JSON da migração falhada

4. **Planejar correções:**
   - Analisar causa raiz
   - Implementar correções necessárias
   - Testar em staging
   - Planejar nova tentativa de migração

---

## 6. CENÁRIOS ESPECIAIS

### 6.1 Migração Parcial (Por Salão)

**Quando usar:**
- Rollout gradual (salão por salão)
- Teste em produção com 1-2 salões piloto
- Redução de risco

**Como implementar:**

O script atual não suporta filtro por salão diretamente, mas você pode modificá-lo:

**Modificação temporária no script:**

Abra `scripts/migrate_breaks_to_professional_breaks.py` e modifique o método `_collect_work_schedules_with_breaks()`:

```python
def _collect_work_schedules_with_breaks(self) -> List[WorkSchedule]:
    """
    Coleta WorkSchedules com breaks (FILTRADO POR SALÃO).
    """
    logger.debug("🔍 Buscando WorkSchedules com breaks (filtrado por salão)...")

    # IDs dos salões piloto (MODIFICAR AQUI)
    salon_ids_to_migrate = [1, 2, 3]  # ← AJUSTAR CONFORME NECESSÁRIO

    schedules = self.db.query(WorkSchedule).join(Professional).filter(
        and_(
            WorkSchedule.break_start.isnot(None),
            WorkSchedule.break_end.isnot(None),
            Professional.salon_id.in_(salon_ids_to_migrate)  # ← FILTRO ADICIONADO
        )
    ).order_by(
        WorkSchedule.professional_id,
        WorkSchedule.day_of_week
    ).all()

    logger.debug(f"  - Encontrados: {len(schedules)} schedules (salões: {salon_ids_to_migrate})")

    return schedules
```

**Executar migração parcial:**

```bash
# 1. Modificar script com IDs dos salões
# 2. Executar dry-run
python scripts/migrate_breaks_to_professional_breaks.py --verbose

# 3. Validar que apenas schedules dos salões desejados serão migrados
# 4. Executar de verdade
python scripts/migrate_breaks_to_professional_breaks.py --execute
```

**Vantagens:**
- ✅ Menor risco (afeta menos dados)
- ✅ Feedback mais rápido
- ✅ Possibilidade de ajustes antes de migrar todos

**Desvantagens:**
- ⚠️ Requer modificação do script
- ⚠️ Múltiplas execuções necessárias

### 6.2 Re-execução Segura

**Cenário:** Script foi executado, mas falhou no meio (ex: queda de conexão)

**Solução:** Script é **idempotente** - pode re-executar sem problema

O script verifica se um ProfessionalBreak já existe antes de criar:
- Se já existe → **Skip** (não duplica)
- Se não existe → **Cria**

**Como re-executar:**

```bash
# Simplesmente executar novamente
python scripts/migrate_breaks_to_professional_breaks.py --execute --verbose

# O script processará tudo novamente, mas:
# - Registros já migrados → skipped
# - Registros faltantes → migrados
# - Resultado: migração completa
```

**Exemplo de output em re-execução:**

```
📊 Encontrados 45 WorkSchedules com breaks

🔄 Iniciando migração de 45 registros...

  ⏭️  [SKIP] WS#1 - Professional 5, Dia 0 - Já existe PB#101
  ⏭️  [SKIP] WS#2 - Professional 5, Dia 1 - Já existe PB#102
  ✅ [CRIADO] WS#3 → PB#115 - Professional 5, Dia 2, 12:00-13:00
  ⏭️  [SKIP] WS#4 - Professional 6, Dia 0 - Já existe PB#103
  ...

✅ Migração concluída!
   Processados: 45
   ✅ Migrados: 3  ← Apenas os que faltavam
   ⏭️  Skipped: 42  ← Já existiam
   ❌ Erros: 0
```

---

## 7. TROUBLESHOOTING

### Problema 1: "IntegrityError: duplicate key value"

**Sintoma:**
```
❌ [ERRO] WS#123: Violação de constraint: duplicate key value violates unique constraint
```

**Causa:**
Tentou criar ProfessionalBreak duplicado (mesmo professional_id + day_of_week + horários)

**Diagnóstico:**
```sql
-- Identificar duplicata
SELECT
    professional_id,
    day_of_week,
    start_time,
    end_time,
    COUNT(*) as count
FROM professional_breaks
WHERE break_type = 'RECURRING'
  AND is_active = true
GROUP BY professional_id, day_of_week, start_time, end_time
HAVING COUNT(*) > 1;
```

**Solução:**

1. **Se duplicata foi criada ANTES da migração:**
   - Script deve ter detectado e feito skip
   - Se não detectou, há um bug no script → reportar

2. **Se duplicata foi criada DURANTE a migração:**
   - Pode ser race condition (improvável com batch commits)
   - Re-executar script → ele fará skip das duplicatas

3. **Remover duplicatas manualmente (se necessário):**
   ```sql
   -- Manter apenas o mais antigo (menor ID)
   DELETE FROM professional_breaks
   WHERE id IN (
       SELECT id
       FROM (
           SELECT
               id,
               ROW_NUMBER() OVER (
                   PARTITION BY professional_id, day_of_week, start_time, end_time
                   ORDER BY created_at ASC
               ) as rn
           FROM professional_breaks
           WHERE break_type = 'RECURRING'
             AND is_active = true
       ) t
       WHERE rn > 1
   );
   ```

---

### Problema 2: "Migração lenta (> 30 min)"

**Sintoma:**
Migração está demorando muito mais que o esperado

**Causas possíveis:**
1. Volume muito alto de dados
2. Queries lentas (falta de índices)
3. Batch size muito pequeno
4. Recursos do servidor limitados

**Soluções:**

**a) Aumentar batch_size:**
```bash
# Default é 50, tente 100 ou 200
python scripts/migrate_breaks_to_professional_breaks.py \
  --execute \
  --batch-size 200
```

**b) Verificar índices:**
```sql
-- Índices necessários devem existir (criados pela migration do Alembic)

-- Verificar índices em professional_breaks
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'professional_breaks';

-- Se algum índice estiver faltando, criar:
CREATE INDEX IF NOT EXISTS idx_professional_breaks_recurring_day
ON professional_breaks(professional_id, day_of_week)
WHERE break_type = 'RECURRING' AND is_active = true;
```

**c) Monitorar recursos do servidor:**
```bash
# CPU e memória
top -b -n 1 | head -20

# Conexões do PostgreSQL
psql -U zelo_user -d zelo_api -c "SELECT COUNT(*) FROM pg_stat_activity;"

# Queries lentas
psql -U zelo_user -d zelo_api -c "
SELECT
    pid,
    now() - pg_stat_activity.query_start AS duration,
    query
FROM pg_stat_activity
WHERE state = 'active'
  AND now() - pg_stat_activity.query_start > interval '5 seconds';
"
```

**d) Executar em horário de baixo tráfego:**
- Se possível, agendar para madrugada/final de semana
- Reduz contenção de recursos

---

### Problema 3: "Validação falhou (migrados < schedules)"

**Sintoma:**
```
⚠️  Contagem de registros: ATENÇÃO
   Esperado: >= 45
   Encontrado: 38
```

**Causa:**
Menos ProfessionalBreaks criados que WorkSchedules com break

**Diagnóstico:**

1. **Verificar erros no relatório JSON:**
   ```bash
   cat migration_*_report.json | jq '.errors'
   ```

2. **Identificar schedules que falharam:**
   ```bash
   # Listar IDs dos schedules com erro
   cat migration_*_report.json | jq '.errors[].work_schedule_id'
   ```

3. **Investigar causa dos erros:**
   ```bash
   # Ver mensagens de erro
   cat migration_*_report.json | jq '.errors[] | {ws_id, error_type, error_message}'
   ```

**Solução:**

1. **Corrigir causa raiz dos erros** (ex: constraint violation, dados inválidos)

2. **Re-executar migração:**
   ```bash
   # Script é idempotente, vai processar apenas os faltantes
   python scripts/migrate_breaks_to_professional_breaks.py --execute
   ```

3. **Se alguns schedules são realmente inválidos:**
   - Documentar quais são
   - Decidir se devem ser corrigidos manualmente ou ignorados

---

### Problema 4: "Horários não batem (WS vs PB)"

**Sintoma:**
Comparação WorkSchedule vs ProfessionalBreak mostra horários diferentes

**Diagnóstico:**
```sql
-- Identificar mismatches
SELECT
    ws.id AS ws_id,
    ws.professional_id,
    ws.day_of_week,
    ws.break_start,
    ws.break_end,
    pb.id AS pb_id,
    pb.start_time,
    pb.end_time
FROM work_schedules ws
LEFT JOIN professional_breaks pb ON (
    pb.professional_id = ws.professional_id
    AND pb.day_of_week = ws.day_of_week
    AND pb.break_type = 'RECURRING'
    AND pb.is_active = true
    AND pb.reason LIKE 'Migrado%'
)
WHERE ws.break_start IS NOT NULL
  AND (ws.break_start != pb.start_time OR ws.break_end != pb.end_time);
```

**Causas possíveis:**
1. Dual-write modificou o break APÓS a migração
2. Break foi modificado manualmente no ProfessionalBreak
3. Dados estão realmente inconsistentes

**Solução:**

1. **Se dual-write modificou:**
   - Esperado! Dual-write deve manter sincronizado
   - Validar que ambos estão corretos agora

2. **Se modificação manual:**
   - Identificar quem modificou e por quê
   - Decidir qual valor é o correto

3. **Se inconsistência real:**
   - Investigar causa
   - Corrigir dados manualmente
   - Re-executar migração (idempotente)

---

## 8. ANEXOS

### 8.1 Comandos Úteis

```bash
# ============================================
# MIGRAÇÃO
# ============================================

# Dry-run (simulação)
python scripts/migrate_breaks_to_professional_breaks.py

# Executar de verdade
python scripts/migrate_breaks_to_professional_breaks.py --execute --verbose

# Com output customizado
python scripts/migrate_breaks_to_professional_breaks.py \
  --execute \
  --verbose \
  --output /tmp/migration_$(date +%Y%m%d_%H%M%S).json

# ============================================
# ROLLBACK
# ============================================

# Rollback em dry-run
python scripts/migrate_breaks_to_professional_breaks.py --rollback

# Rollback de verdade
python scripts/migrate_breaks_to_professional_breaks.py --rollback --execute

# ============================================
# MONITORAMENTO
# ============================================

# Dashboard de status
python -m app migration-status

# Dashboard detalhado
python -m app migration-status --detailed

# Status em JSON
python -m app migration-status --json

# Verificar logs em tempo real
tail -f /var/log/zelo-api/app.log | grep -E "migration|dual_write"

# Verificar erros
grep "ERROR" /var/log/zelo-api/app.log | grep "professional_break" | tail -50
```

### 8.2 Queries de Diagnóstico

```sql
-- ============================================
-- STATUS DA MIGRAÇÃO
-- ============================================

-- Total de schedules com break vs breaks migrados
SELECT
    'WorkSchedules com break' AS tipo,
    COUNT(*) AS total
FROM work_schedules
WHERE break_start IS NOT NULL
UNION ALL
SELECT
    'ProfessionalBreaks migrados' AS tipo,
    COUNT(*) AS total
FROM professional_breaks
WHERE reason LIKE 'Migrado%'
  AND is_active = true;

-- ============================================
-- ANÁLISE POR PROFISSIONAL
-- ============================================

-- Profissionais afetados pela migração
SELECT
    p.id,
    p.name,
    s.name AS salon_name,
    COUNT(*) AS breaks_migrados
FROM professionals p
JOIN salons s ON s.id = p.salon_id
JOIN professional_breaks pb ON pb.professional_id = p.id
WHERE pb.reason LIKE 'Migrado%'
  AND pb.is_active = true
GROUP BY p.id, p.name, s.name
ORDER BY breaks_migrados DESC;

-- ============================================
-- VALIDAÇÃO DE INTEGRIDADE
-- ============================================

-- Verificar horários inválidos
SELECT *
FROM professional_breaks
WHERE reason LIKE 'Migrado%'
  AND is_active = true
  AND end_time <= start_time;
-- Esperado: 0 registros

-- Verificar day_of_week inválido
SELECT *
FROM professional_breaks
WHERE reason LIKE 'Migrado%'
  AND is_active = true
  AND break_type = 'RECURRING'
  AND (day_of_week IS NULL OR day_of_week < 0 OR day_of_week > 6);
-- Esperado: 0 registros

-- ============================================
-- DETECÇÃO DE DUPLICATAS
-- ============================================

-- Encontrar breaks duplicados
SELECT
    professional_id,
    day_of_week,
    start_time,
    end_time,
    COUNT(*) as total,
    STRING_AGG(id::text, ', ') AS ids
FROM professional_breaks
WHERE break_type = 'RECURRING'
  AND is_active = true
GROUP BY professional_id, day_of_week, start_time, end_time
HAVING COUNT(*) > 1
ORDER BY total DESC;
-- Esperado: 0 registros

-- ============================================
-- DISTRIBUIÇÃO DE DADOS
-- ============================================

-- Breaks migrados por dia da semana
SELECT
    day_of_week,
    COUNT(*) as total,
    CASE day_of_week
        WHEN 0 THEN 'Segunda'
        WHEN 1 THEN 'Terça'
        WHEN 2 THEN 'Quarta'
        WHEN 3 THEN 'Quinta'
        WHEN 4 THEN 'Sexta'
        WHEN 5 THEN 'Sábado'
        WHEN 6 THEN 'Domingo'
    END as dia_nome
FROM professional_breaks
WHERE reason LIKE 'Migrado%'
  AND is_active = true
GROUP BY day_of_week
ORDER BY day_of_week;

-- Distribuição por horário (top 10 horários mais comuns)
SELECT
    start_time,
    end_time,
    COUNT(*) as total
FROM professional_breaks
WHERE reason LIKE 'Migrado%'
  AND is_active = true
GROUP BY start_time, end_time
ORDER BY total DESC
LIMIT 10;
```

### 8.3 Template de Relatório de Migração

```markdown
# Relatório de Migração - Custom Breaks

**Data da execução:** __________
**Executado por:** __________
**Ambiente:** ☐ Produção ☐ Staging

## Resumo

- **Total de WorkSchedules com break:** __________
- **ProfessionalBreaks criados:** __________
- **Registros pulados (já existiam):** __________
- **Erros encontrados:** __________
- **Duração total:** __________ minutos

## Validações

- [ ] Contagem de registros: ☐ OK ☐ ATENÇÃO
- [ ] Integridade de dados: ☐ OK ☐ FALHOU
- [ ] Duplicatas detectadas: ☐ Nenhuma ☐ Encontradas (quantidade: __)
- [ ] Comparação WS vs PB: ☐ 100% match ☐ Divergências (quantidade: __)

## Monitoramento (24h)

- [ ] Hora 1: ☐ OK ☐ Problemas
- [ ] Hora 6: ☐ OK ☐ Problemas
- [ ] Hora 12: ☐ OK ☐ Problemas
- [ ] Hora 24: ☐ OK ☐ Problemas

## Problemas Encontrados

_Descrever problemas e soluções aplicadas:_




## Decisão Final

- [ ] ✅ Migração bem-sucedida - Sistema estável
- [ ] ⚠️ Migração parcialmente bem-sucedida - Monitorar de perto
- [ ] ❌ Rollback executado - Investigar causa

**Próximos passos:**


```

---

## 📝 Conclusão

Este documento fornece um guia completo para execução segura da migração de breaks do sistema legado para custom breaks.

**Pontos-chave para lembrar:**

1. ✅ **Sempre executar dry-run primeiro**
2. ✅ **Ter backup recente e testado**
3. ✅ **Validar resultados minuciosamente**
4. ✅ **Monitorar nas primeiras 24h**
5. ✅ **Script é idempotente - pode re-executar**
6. ✅ **Rollback disponível se necessário**

**Em caso de dúvidas:**
- Consultar: Equipe de Desenvolvimento
- Slack: #dev-team
- Documentação: `docs/fase4_*.md`

---

**Documento mantido por:** Equipe de Desenvolvimento
**Última atualização:** 2025-11-18
**Próxima revisão:** Após primeira execução em produção
**Versão:** 1.0
