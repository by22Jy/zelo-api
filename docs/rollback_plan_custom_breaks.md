# Rollback Plan: Custom Professional Breaks System

**Funcionalidade:** Sistema de Intervalos Customizados para Profissionais
**Versão:** 1.0.0
**Data de criação:** 2025-11-16
**Última atualização:** 2025-11-16

---

## 📋 Sumário Executivo

Este documento descreve o procedimento completo de rollback (reversão) do sistema de **intervalos customizados** (custom breaks) em caso de:
- Bugs críticos em produção
- Performance degradada
- Comportamento inesperado
- Solicitação de negócio

**Tempo estimado de rollback:** 2-5 minutos (sem redeploy)

---

## 🚨 Cenários de Ativação do Rollback

### Cenário 1: Bug Crítico (Severidade Alta)
**Exemplos:**
- Profissionais não aparecem como disponíveis quando deveriam
- Horários bloqueados incorretamente
- Conflitos de agendamento não detectados
- Erros 500 em endpoints de availability

**Ação:** Rollback **imediato**

### Cenário 2: Performance Degradada (Severidade Média)
**Indicadores:**
- Tempo de resposta de `/availability` > 2 segundos
- Queries ao banco > 5 por requisição
- Cache hit rate < 50%
- Timeout em requisições

**Ação:** Rollback **em 15 minutos** se não houver solução rápida

### Cenário 3: Comportamento Inesperado (Severidade Baixa)
**Exemplos:**
- Custom breaks não aplicados corretamente
- Fallback não funciona como esperado
- Inconsistência entre breaks customizados e legados

**Ação:** Investigar primeiro, rollback se necessário

---

## 🔄 Tipos de Rollback

### Tipo A: Rollback Global (Kill-Switch)
Desabilita custom breaks para **todos os salões**

**Quando usar:** Bug crítico afetando múltiplos salões

### Tipo B: Rollback Parcial (Por Salão)
Desabilita custom breaks para **salões específicos**

**Quando usar:** Problema isolado em alguns salões

### Tipo C: Rollback Completo (Com Redeploy)
Reverte código para versão anterior

**Quando usar:** Última opção, se feature flag não resolver

---

## 📝 Procedimento de Rollback - Tipo A (Global)

### ⏱️ Tempo Total: 2-5 minutos

### Passo 1: Validar Necessidade (30 segundos)

**Checklist de validação:**
- [ ] Confirmar que o problema é causado por custom breaks
- [ ] Verificar logs de erro
- [ ] Confirmar que afeta múltiplos usuários/salões
- [ ] Notificar time de desenvolvimento

**Responsável:** On-call engineer ou DevOps

---

### Passo 2: Desabilitar Feature Flag (1 minuto)

#### Opção 2.1: Via Variável de Ambiente (Recomendado)

**Servidor de produção:**
```bash
# SSH no servidor
ssh user@production-server

# Editar .env
nano /path/to/zelo-api/.env

# Alterar linha
USE_CUSTOM_BREAKS=False  # ← Mudar de True para False

# Salvar (Ctrl+O, Enter, Ctrl+X)
```

#### Opção 2.2: Via Variável de Ambiente do Sistema (Mais rápido)

```bash
# Definir variável de ambiente
export USE_CUSTOM_BREAKS=False

# Ou adicionar ao systemd/docker-compose
```

---

### Passo 3: Reiniciar Aplicação (1-2 minutos)

#### Opção 3.1: Usando systemd

```bash
sudo systemctl restart zelo-api
```

#### Opção 3.2: Usando Docker

```bash
docker-compose restart api
```

#### Opção 3.3: Usando Gunicorn/Uvicorn

```bash
# Encontrar PID do processo
ps aux | grep uvicorn

# Matar processo (Gunicorn recarrega automaticamente)
kill -HUP <PID>
```

---

### Passo 4: Validar Rollback (1 minuto)

**Testes de smoke:**

```bash
# Teste 1: Verificar que app está rodando
curl -I https://api.example.com/health
# Esperado: HTTP 200 OK

# Teste 2: Verificar availability funciona
curl -X GET "https://api.example.com/api/v1/availability?salon_slug=test&service_id=1&date=2025-11-17"
# Esperado: JSON com slots disponíveis

# Teste 3: Criar agendamento
curl -X POST "https://api.example.com/api/v1/appointments/public" \
  -H "Content-Type: application/json" \
  -d '{"salon_slug":"test", "service_id":1, "appointment_date":"2025-11-17", "appointment_time":"10:00"}'
# Esperado: HTTP 201 Created
```

**Verificações no banco de dados:**
```sql
-- Verificar que WorkSchedule.break está sendo usado
SELECT * FROM work_schedules WHERE break_start IS NOT NULL LIMIT 5;
```

**Verificações nos logs:**
```bash
# Procurar por warnings de feature desabilitada
tail -f /var/log/zelo-api/app.log | grep "USE_CUSTOM_BREAKS"
```

---

### Passo 5: Monitoramento Pós-Rollback (15 minutos)

**Métricas a observar:**

1. **Tempo de resposta:**
   - `/availability` deve voltar a < 500ms
   - `/appointments` deve voltar a < 200ms

2. **Taxa de erro:**
   - Erros 500 devem cair para 0%
   - Erros 400 devem permanecer estáveis

3. **Queries ao banco:**
   - Deve voltar ao baseline (1-2 queries por request)

4. **Cache hit rate:**
   - Deve permanecer > 70%

**Ferramentas:**
- New Relic / Datadog / Sentry
- Logs da aplicação
- Métricas do banco de dados

---

## 📝 Procedimento de Rollback - Tipo B (Por Salão)

### ⏱️ Tempo Total: 5 minutos

**Quando usar:** Problema afeta apenas alguns salões específicos

### Passo 1: Identificar Salões Afetados

```sql
-- Listar salões com custom breaks habilitado
SELECT id, name, allow_custom_breaks
FROM salons
WHERE allow_custom_breaks = TRUE;
```

### Passo 2: Desabilitar Custom Breaks para Salão Específico

```sql
-- Desabilitar para salão #5
UPDATE salons
SET allow_custom_breaks = FALSE
WHERE id = 5;

-- Verificar
SELECT id, name, allow_custom_breaks FROM salons WHERE id = 5;
```

**⚠️ IMPORTANTE:** Não requer reinício da aplicação!

### Passo 3: Validar

```bash
# Testar availability para o salão afetado
curl -X GET "https://api.example.com/api/v1/availability?salon_slug=salon-5&service_id=1&date=2025-11-17"
```

### Passo 4: Comunicar ao Cliente

Template de comunicação:
```
Olá [Nome do Salão],

Identificamos um comportamento inesperado no sistema de intervalos
customizados. Como medida preventiva, revertemos temporariamente para
o sistema de intervalos padrão.

Status atual:
- ✅ Sistema de agendamentos funcionando normalmente
- ✅ Horários de trabalho mantidos
- ⏸️ Intervalos customizados temporariamente desabilitados

Estamos investigando e em breve retornaremos com uma solução.

Atenciosamente,
Equipe Técnica
```

---

## 📝 Procedimento de Rollback - Tipo C (Com Redeploy)

### ⏱️ Tempo Total: 10-20 minutos

**Quando usar:** Feature flag não resolve o problema

### Passo 1: Identificar Versão Anterior

```bash
# Listar últimos deploys
git log --oneline -10

# Ou via Docker
docker images zelo-api --format "{{.Tag}}\t{{.CreatedAt}}"
```

### Passo 2: Reverter Código

```bash
# Criar branch de rollback
git checkout -b rollback/custom-breaks-$(date +%Y%m%d)

# Reverter commits relacionados a custom breaks
git revert <commit-hash-etapa-5>
git revert <commit-hash-etapa-4>
git revert <commit-hash-etapa-3>
git revert <commit-hash-etapa-2>

# Push
git push origin rollback/custom-breaks-$(date +%Y%m%d)
```

### Passo 3: Deploy da Versão Anterior

```bash
# Via Docker
docker-compose down
docker-compose up -d --build

# Via git pull
cd /path/to/zelo-api
git pull origin rollback/custom-breaks-$(date +%Y%m%d)
systemctl restart zelo-api
```

### Passo 4: Rollback de Migrações (Se Aplicável)

```bash
# Listar migrações
alembic history

# Reverter migração de custom breaks
alembic downgrade -1  # Volta 1 migração

# Verificar
alembic current
```

---

## ✅ Checklist Pós-Rollback

### Validação Técnica
- [ ] Aplicação reiniciada com sucesso
- [ ] Health check retorna 200 OK
- [ ] `/availability` retorna slots corretamente
- [ ] Agendamentos podem ser criados
- [ ] Logs não mostram erros críticos
- [ ] Métricas de performance normalizadas
- [ ] Cache funcionando corretamente

### Validação de Negócio
- [ ] Clientes conseguem visualizar horários disponíveis
- [ ] Profissionais aparecem corretamente
- [ ] Intervalos (breaks) do WorkSchedule sendo respeitados
- [ ] Agendamentos existentes não foram afetados
- [ ] Sem reclamações de usuários

### Comunicação
- [ ] Time de desenvolvimento notificado
- [ ] Product Owner informado
- [ ] Salões afetados notificados (se aplicável)
- [ ] Postmortem agendado
- [ ] Incidente documentado

### Documentação
- [ ] Incidente registrado no sistema de tickets
- [ ] Causa raiz investigada
- [ ] Logs salvos para análise
- [ ] Métricas antes/depois capturadas
- [ ] Aprendizados documentados

---

## 🔍 Investigação Pós-Rollback

### Etapa 1: Coleta de Evidências (Imediato)

**Salvar logs:**
```bash
# Logs da aplicação
tail -1000 /var/log/zelo-api/app.log > /tmp/incident-$(date +%Y%m%d-%H%M).log

# Logs de erro
grep "ERROR\|CRITICAL" /var/log/zelo-api/app.log > /tmp/errors-$(date +%Y%m%d-%H%M).log
```

**Capturar métricas:**
- Screenshot de dashboards de monitoramento
- Queries lentas do banco de dados
- Taxa de erro antes/durante/depois

### Etapa 2: Análise de Causa Raiz (24-48h)

**Perguntas-chave:**
1. O que causou o problema?
2. Por que não foi detectado em testes?
3. Como podemos prevenir no futuro?
4. Quais testes adicionais são necessários?

**Ferramentas:**
- 5 Whys
- Fishbone Diagram
- Timeline do incidente

### Etapa 3: Plano de Ação (1 semana)

**Itens obrigatórios:**
- [ ] Corrigir bug identificado
- [ ] Adicionar testes que detectariam o problema
- [ ] Atualizar documentação
- [ ] Implementar monitoring adicional
- [ ] Re-testar em staging
- [ ] Validar rollout plan

---

## 📊 Métricas de Sucesso do Rollback

### Tempo de Recuperação (RTO - Recovery Time Objective)
**Meta:** < 5 minutos
**Medição:** Desde detecção até sistema estável

### Perda de Dados (RPO - Recovery Point Objective)
**Meta:** 0 agendamentos perdidos
**Medição:** Verificar integridade de appointments table

### Impacto ao Usuário
**Meta:** < 1% de usuários afetados
**Medição:** Número de requisições com erro / total de requisições

---

## 🛡️ Prevenção de Problemas Futuros

### Testes Adicionais Antes de Deploy
- [ ] Testes de carga (> 100 req/s)
- [ ] Testes de integração completos (255 testes)
- [ ] Testes de regressão
- [ ] Smoke tests em staging por 24h
- [ ] Validação manual com dados de produção (anonimizados)

### Monitoring Proativo
- [ ] Alertas de performance (latência > 1s)
- [ ] Alertas de erro (taxa > 0.1%)
- [ ] Alertas de cache (hit rate < 70%)
- [ ] Dashboard dedicado para custom breaks

### Rollout Gradual
1. **Fase 1:** 1-2 salões piloto (1 semana)
2. **Fase 2:** 10% dos salões (1 semana)
3. **Fase 3:** 50% dos salões (1 semana)
4. **Fase 4:** 100% dos salões

### Feature Flag Permanente
- Manter `USE_CUSTOM_BREAKS` mesmo após rollout completo
- Permite rollback rápido no futuro
- Facilita A/B testing

---

## 📞 Contatos de Emergência

### Time de Desenvolvimento
- **On-call:** [Inserir contato]
- **Tech Lead:** [Inserir contato]
- **DevOps:** [Inserir contato]

### Escalação
1. **Nível 1:** On-call engineer (0-5 min)
2. **Nível 2:** Tech Lead (5-15 min)
3. **Nível 3:** CTO / VP Engineering (15-30 min)

### Canais de Comunicação
- **Slack:** #incidents
- **PagerDuty:** [Configurar]
- **Email:** incidents@example.com

---

## 📚 Referências

- **Feature Flag Documentation:** `docs/feature_flag_custom_breaks.md`
- **Código fonte:** `app/services/availability_service.py`
- **Configuração:** `app/core/config.py`
- **Testes:** `tests/integration/test_availability.py`
- **Fase 3 Tasks:** `docs/fase3_algoritmos_tasks.md`

---

## 🔄 Histórico de Rollbacks

| Data | Tipo | Motivo | Duração | Impacto |
|------|------|--------|---------|---------|
| - | - | - | - | - |

*(Registrar aqui quando houver rollbacks)*

---

## ✅ Aprovações

- [ ] **Aprovado por:** Tech Lead
- [ ] **Revisado por:** DevOps
- [ ] **Validado em:** Staging
- [ ] **Data de aprovação:** ___________

---

**Última atualização:** 2025-11-16
**Versão do documento:** 1.0.0
**Próxima revisão:** Após primeiro rollback ou 3 meses

---

## 🔄 Rollback com Dual-Write (Fase 4 - Atualização)

**Data:** 2025-11-18
**Status:** ✅ Implementado

### Mudanças com Dual-Write

A implementação de dual-write na Fase 4 torna o rollback **ainda mais seguro**:

#### Antes (Fase 3):
- Desabilitar flag → **Perda potencial de dados** em ProfessionalBreak não sincronizados
- Necessário **re-migrar dados** ao voltar

#### Agora (Fase 4 com Dual-Write):
- Desabilitar flag → **Zero perda de dados** (WorkSchedule sempre atualizado)
- **Rollback instantâneo** sem necessidade de migração reversa
- **Dados sincronizados** em ambas direções

### Novo Procedimento de Rollback

#### Rollback Simples (Flag Global)

```bash
# 1. Desabilitar feature flag
# Em .env
USE_CUSTOM_BREAKS=False

# 2. Reiniciar aplicação
sudo systemctl restart zelo-api

# ✅ PRONTO! Sistema volta para WorkSchedule
# ✅ Nenhum dado perdido (dual-write manteve sincronizado)
```

**Tempo de rollback:** < 1 minuto  
**Perda de dados:** Zero  
**Downtime:** Apenas restart da aplicação (~5 segundos)

#### Rollback Gradual (Por Salão)

```sql
-- Desabilitar para salão específico
UPDATE salons 
SET allow_custom_breaks = false 
WHERE id = 123;

-- ✅ Salão volta imediatamente para WorkSchedule
-- ✅ Outros salões continuam com custom breaks
```

**Tempo de rollback:** Imediato  
**Perda de dados:** Zero  
**Downtime:** Zero

### Validação Pós-Rollback

```bash
# Verificar sincronização
python -m app migration-status

# Deve mostrar:
# - WorkSchedules with break: X
# - ProfessionalBreaks created: X (mesmo número)
# - Sync rate: 100%
```

### Vantagens do Dual-Write

| Aspecto | Fase 3 (Sem Dual-Write) | Fase 4 (Com Dual-Write) |
|---------|------------------------|-------------------------|
| Perda de dados | ⚠️ Possível | ✅ Zero |
| Tempo de rollback | ~30min (migração) | ~1min (flag) |
| Risco | 🟡 Médio | 🟢 Baixo |
| Reversibilidade | ⚠️ Complexa | ✅ Simples |
| Downtime | ~5min | ~5seg |

### Monitoramento Durante Rollback

```bash
# Antes do rollback - verificar estado
python -m app migration-status --detailed

# Depois do rollback - confirmar funcionamento
curl http://localhost:8000/api/v1/public/salon/seu-salao/availability

# Verificar logs
tail -f /var/log/zelo-api/app.log | grep "custom_breaks_disabled"
```

### Logs Esperados

```
[INFO] Custom breaks feature is DISABLED globally
[INFO] Falling back to WorkSchedule.break_start/break_end
[INFO] Availability calculated using legacy system
```

### Troubleshooting

**Q: Rollback executado mas ainda vejo ProfessionalBreaks sendo usados?**  
A: Verificar se `salon.allow_custom_breaks` ainda está `true`. Deve ser `false`.

**Q: Dados diferentes entre WorkSchedule e ProfessionalBreak?**  
A: Impossível com dual-write. Se ocorrer, executar script de validação:
```bash
python scripts/validate_sync.py
```

**Q: Performance degradou após rollback?**  
A: Normal. Sistema legado não tem cache de breaks. Ver `performance_baseline.md`.

### Comandos Úteis

```bash
# Forçar re-sync (se necessário)
python scripts/migrate_breaks_to_professional_breaks.py --force-sync

# Validar consistência
python scripts/validate_sync.py --fix-inconsistencies

# Rollback de emergência (sem downtime)
# Apenas desabilita flag sem restart
curl -X POST http://localhost:8000/api/v1/admin/feature-flags \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -d '{"USE_CUSTOM_BREAKS": false}'
```

---

**Última Atualização:** 2025-11-18  
**Versão:** 2.0.0 (Fase 4 - Com Dual-Write)
