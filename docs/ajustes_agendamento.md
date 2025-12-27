# Ajustes no Sistema de Agendamentos
## Implementação de Intervalos Customizados por Profissional

**Data:** 01/11/2025
**Analista:** Claude Code
**Status:** Em Análise

---

## 📋 Sumário Executivo

### Objetivo
Permitir que profissionais tenham autonomia para customizar seus intervalos de descanso/bloqueios de horário, quando permitido pelo salão, substituindo o sistema atual de intervalo fixo.

### Escopo da Mudança
- **Sistema Atual:** Intervalo fixo único por dia (break_start/break_end no WorkSchedule)
- **Sistema Proposto:** Múltiplos intervalos customizados (recorrentes e pontuais)
- **Tipo de Implementação:** Substituição completa do sistema antigo

### Requisitos Funcionais Validados
✅ Salão pode permitir/bloquear intervalos customizados por profissional
✅ Profissionais podem criar intervalos **recorrentes** (padrão semanal)
✅ Profissionais podem criar intervalos **pontuais** (datas específicas)
✅ Profissional NÃO pode alterar intervalo se houver agendamentos conflitantes
✅ Cliente não vê horários bloqueados como disponíveis
✅ Algoritmo de disponibilidade deve considerar intervalos ao calcular slots

### Prioridade de Implementação
🎯 **Backend First** - Implementar toda lógica backend antes de interfaces

---

## 📚 Documentação Detalhada

### 1. Análise do Sistema Atual
📄 **[Mapeamento Completo do Sistema Atual](./mapeamento_atual.md)**
- Estrutura do banco de dados atual
- Modelos e relacionamentos
- Services e algoritmos existentes
- APIs e endpoints
- Testes e cobertura

### 2. Avaliação de Impactos e Riscos
📄 **[Análise de Riscos e Impactos](./analise_riscos.md)**
- Impactos no banco de dados
- Impactos nos algoritmos de agendamento
- Impactos nas regras de negócio
- Impactos nos testes existentes
- Matriz de riscos e mitigações

---

## 🚀 Plano de Implementação

A implementação será dividida em **5 fases testáveis e incrementais**, cada uma mantendo 100% dos testes passando.

### Fase 1: Estrutura de Dados
📄 **[Detalhes da Fase 1](./fase1_estrutura_dados.md)**
- Criação do modelo `ProfessionalBreak`
- Criação do modelo `RecurringBreak`
- Adicionar flag `allow_custom_breaks` no Salon
- Migrations do banco de dados
- Schemas Pydantic
- **Duração Estimada:** 2-3 dias
- **Critério de Sucesso:** Modelos criados, migrations aplicadas, testes unitários passando

### Fase 2: Lógica de Negócio
📄 **[Detalhes da Fase 2](./fase2_logica_negocio.md)**
- Service para gerenciar ProfessionalBreak
- Validações de conflito com agendamentos
- Regras de recorrência vs pontual
- Validações de permissão do salão
- **Duração Estimada:** 3-4 dias
- **Critério de Sucesso:** CRUD completo, validações funcionando, testes de integração passando

### Fase 3: Algoritmos de Disponibilidade
📄 **[Detalhes da Fase 3](./fase3_algoritmos.md)**
- Modificar `is_slot_available()` para considerar ProfessionalBreak
- Atualizar `AvailabilityService._calculate_slots_for_professional()`
- Otimizações de performance (cache)
- **Duração Estimada:** 2-3 dias
- **Critério de Sucesso:** Algoritmo funcionando com intervalos customizados, testes de disponibilidade passando

### Fase 4: Migration de Dados
📄 **[Detalhes da Fase 4](./fase4_migration.md)**
- Script de migração de break_start/break_end → ProfessionalBreak
- Período de coexistência (dual-write)
- Deprecação gradual do sistema antigo
- Remoção de campos antigos
- **Duração Estimada:** 2-3 dias
- **Critério de Sucesso:** Dados migrados sem perda, sistema funcionando com novo modelo

### Fase 5: APIs e Testes Completos
📄 **[Detalhes da Fase 5](./fase5_apis_testes.md)**
- Endpoints para gerenciar intervalos customizados
- Ajustes em endpoints existentes
- Atualização de todos os testes (70+ ocorrências)
- Testes E2E completos
- **Duração Estimada:** 3-4 dias
- **Critério de Sucesso:** 100% dos testes passando, APIs documentadas

---

## 📊 Métricas e KPIs

### Complexidade Estimada
- **Arquivos a modificar:** ~25
- **Novos arquivos:** ~10
- **Testes a ajustar:** ~70 casos de teste
- **Linhas de código:** ~2.000-3.000 LOC

### Tempo Total Estimado
- **Desenvolvimento:** 12-17 dias úteis
- **Testes e QA:** 3-5 dias úteis
- **Revisão e ajustes:** 2-3 dias úteis
- **TOTAL:** 17-25 dias úteis (3.5-5 semanas)

### Dependências Críticas
⚠️ `AvailabilityService` - Sistema crítico com cache (5min TTL)
⚠️ `is_slot_available()` - Função core do algoritmo de disponibilidade
⚠️ Testes de integração - 6182 linhas dependem do sistema atual

---

## 🔍 Próximos Passos

1. ✅ **Revisar documentação completa** (este índice + 7 documentos detalhados)
2. ⏸️ **Validar com stakeholders** (Product Owner, Tech Lead)
3. ⏸️ **Aprovação para início** da implementação
4. ⏸️ **Executar Fase 1** - Estrutura de Dados
5. ⏸️ **Ciclos de revisão** ao final de cada fase

---

## 📝 Notas Importantes

- **Backward Compatibility:** Sistema antigo será deprecado gradualmente (Fase 4)
- **Rollback Plan:** Cada fase pode ser revertida independentemente
- **Performance:** Cache do AvailabilityService será invalidado durante transição
- **Testes:** Manter 100% de cobertura em todas as fases

---

## 📞 Contatos

**Dúvidas técnicas:** Consultar documentos detalhados em `/docs`
**Revisão de código:** Seguir processo padrão de PR
**Issues:** Criar tickets no sistema de tracking

---

**Última atualização:** 01/11/2025
**Versão do documento:** 1.0
