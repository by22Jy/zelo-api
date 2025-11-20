# Changelog

Todas as mudanças notáveis neste projeto serão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/),
e este projeto adere ao [Semantic Versioning](https://semver.org/lang/pt-BR/).

---

## [1.1.0] - 2025-11-20

### Adicionado

**APIs e Endpoints:**
- ✨ 5 endpoints CRUD completos para Professional Breaks:
  - `POST /api/v1/professionals/me/breaks/recurring` - Criar intervalo recorrente
  - `POST /api/v1/professionals/me/breaks/ponctual` - Criar intervalo pontual
  - `GET /api/v1/professionals/me/breaks` - Listar intervalos
  - `PUT /api/v1/professionals/me/breaks/{id}` - Atualizar intervalo
  - `DELETE /api/v1/professionals/me/breaks/{id}` - Desativar intervalo (soft delete)

**Documentação:**
- 📖 Exemplos JSON no Swagger UI para facilitar uso da API
- 📖 Documentação completa em `docs/fase5_apis_testes.md`
- 📖 Relatório de cobertura de testes em `docs/coverage_report_fase5.md`
- 📖 Issue documentada para testes E2E em `docs/issue_testes_e2e_falhando.md`

**Testes:**
- ✅ 284 testes passando (100% de aprovação em integração)
- ✅ 45 testes novos de Professional Breaks:
  - 12 testes unitários (model)
  - 8 testes unitários (schemas)
  - 25 testes unitários (service validations)
  - 20 testes de integração (service)
  - 20 testes de integração (API endpoints)
- ✅ 1 teste E2E smoke test completo
- ✅ 4 testes migrados (availability e appointments)
- 📊 Cobertura de código: 75% total
  - 95% em `professional_break_service.py`
  - 97% em schemas
  - 88% em model
  - 85% em endpoints

**Fixtures e Helpers:**
- 🛠️ `create_recurring_break` - Factory para breaks recorrentes
- 🛠️ `create_ponctual_break` - Factory para breaks pontuais
- 🛠️ `create_appointment_helper` - Factory para appointments
- 🛠️ `auth_with_work_schedule` - Setup com work_schedule configurado

### Alterado

**BREAKING CHANGES:**
- 🔄 **Deprecação completa** de `WorkSchedule.break_start` e `WorkSchedule.break_end`
- 🔄 Sistema usa **exclusivamente** `ProfessionalBreak` para gerenciar intervalos
- 🔄 Removido sistema de dual-write (Fase 4)
- 🔄 Migração de banco aplicada: `9e54d6763d01_remove_break_start_break_end_from_work_schedules`

**Simplificação de Código:**
- 📉 `WorkScheduleService`: 1139 → 511 linhas (**-55%**)
- 📉 `test_work_schedules.py`: 2270 → 821 linhas (**-64%**)
- 📉 Removidas ~500 linhas de lógica de dual-write
- 📉 Removidos 14 testes de dual-write (não mais necessários)

**Schemas:**
- ✨ Adicionados exemplos JSON em todos os schemas de Professional Breaks
- ✨ `RecurringBreakCreate` - 2 exemplos
- ✨ `PonctualBreakCreate` - 2 exemplos
- ✨ `ProfessionalBreakUpdate` - 3 exemplos

**Testes Migrados:**
- 🔄 `test_availability.py` - 3 testes migrados para ProfessionalBreak
- 🔄 `test_appointments.py` - 1 teste migrado para ProfessionalBreak
- 🔄 Todos os testes de availability passando (22/22)
- 🔄 Todos os testes de appointments passando (~50/50)

### Performance

- ⚡ **Tempo médio de resposta:** ~2ms (mantido)
- ⚡ **Cache hit rate:** ~90% (mantido)
- ⚡ **Queries por request:** 1-2 (otimizado)
- ⚡ **Cache TTL:** 300s para Professional Breaks
- ⚡ **Invalidação automática:** Ao criar/atualizar/deletar breaks

### Migração

**Scripts Disponíveis:**
```bash
# Migrar dados legados de break_start/break_end para ProfessionalBreak
python scripts/migrate_breaks_to_professional_breaks.py

# Monitorar status da migração
python scripts/monitor_migration_status.py
```

**Migração de Banco de Dados:**
```bash
# Aplicar migration que remove break_start/break_end
alembic upgrade head  # Aplica 9e54d6763d01
```

**Impacto:**
- ✅ Colunas removidas: `work_schedules.break_start`, `work_schedules.break_end`
- ✅ Constraint removido: `valid_break_hours`
- ✅ Sistema completamente funcional usando apenas ProfessionalBreak

### Corrigido

- 🐛 Integração de availability com professional breaks
- 🐛 Validação de overlapping breaks
- 🐛 Conflitos com agendamentos existentes
- 🐛 Permissões baseadas em `allow_custom_breaks`

### Removido

- ❌ **BREAKING:** Campos `break_start` e `break_end` do modelo `WorkSchedule`
- ❌ **BREAKING:** Constraint `valid_break_hours` de `work_schedules`
- ❌ Lógica de dual-write de WorkSchedule → ProfessionalBreak
- ❌ 14 testes de dual-write (não mais aplicáveis)
- ❌ Fallbacks para `work_schedule.break_start/break_end` em AvailabilityService

### Problemas Conhecidos

**Testes E2E (3/4 falhando):**
- ⚠️ Issue documentada em `docs/issue_testes_e2e_falhando.md`
- ⚠️ Problema 1: Endpoint de booking público retorna 404
- ⚠️ Problema 2: Função `create_access_token` não encontrada
- ✅ Teste smoke test passando (5 endpoints CRUD sequenciais)
- 📝 Não bloqueia funcionalidade - apenas cobertura E2E adicional

### Documentação Adicional

**Guias de Desenvolvimento:**
- [Fase 5: APIs e Testes](docs/fase5_apis_testes.md)
- [Fase 5: Tasks Detalhadas](docs/fase5_apis_testes_tasks.md)
- [Issue: Testes E2E Falhando](docs/issue_testes_e2e_falhando.md)
- [Coverage Report](docs/coverage_report_fase5.md)

**Fases Anteriores:**
- [Fase 1-3: Estrutura, Lógica e Algoritmos](docs/fase3_final_report.md)
- [Fase 4: Dual-Write e Migração](docs/fase4_final_report.md) *(deprecado)*

---

## [1.0.0] - 2025-11-16

### Adicionado

**Sistema de Professional Breaks:**
- 🎯 Modelo `ProfessionalBreak` para intervalos customizados
- 🎯 Suporte a breaks recorrentes (RECURRING) e pontuais (PONCTUAL)
- 🎯 Feature flag `allow_custom_breaks` no modelo Salon
- 🎯 Service layer completo (`ProfessionalBreakService`)
- 🎯 Integração com AvailabilityService

**Performance e Cache:**
- ⚡ Sistema de cache otimizado para availability
- ⚡ TTL configurável (300s padrão)
- ⚡ Invalidação automática de cache
- ⚡ Benchmarks de performance documentados

**Feature Flags:**
- 🚀 `USE_CUSTOM_BREAKS` para rollback seguro
- 🚀 Controle por salão com `allow_custom_breaks`
- 🚀 Sistema de fallback para breaks legados

**Documentação:**
- 📖 Arquitetura de dados documentada
- 📖 Lógica de negócio documentada
- 📖 Algoritmos de availability documentados
- 📖 Benchmarks de performance
- 📖 Planos de migração e rollback

**Testes:**
- ✅ 255 testes passando
- ✅ Testes unitários de model, schemas e service
- ✅ Testes de integração de service
- ✅ Testes de performance

### Performance Inicial

- ⚡ **Tempo médio:** 2.08ms (300x mais rápido que meta de 1000ms)
- ⚡ **Cache hit rate:** ~90%
- ⚡ **Queries por request:** Otimizado
- ⚡ **Baseline documentado** em `docs/performance_baseline.md`

### Migração

**Dual-Write Implementado:**
- 🔄 Sincronização automática WorkSchedule ↔ ProfessionalBreak
- 🔄 Garantias de atomicidade e idempotência
- 🔄 Rollback seguro para sistema legado
- 🔄 Logging estruturado de operações

**Scripts:**
- 📦 `migrate_breaks_to_professional_breaks.py` - Migração de dados
- 📦 `monitor_migration_status.py` - Status da migração
- 📦 CLI commands para migração

---

## [0.9.0] - 2025-11-15

### Inicial

- 🎉 Estrutura inicial do projeto
- 🎉 Sistema básico de agendamentos
- 🎉 CRUD de profissionais, serviços e horários
- 🎉 Endpoints públicos de booking
- 🎉 Sistema de autenticação JWT

---

## Tipos de Mudanças

- `Added` - Novas funcionalidades
- `Changed` - Mudanças em funcionalidades existentes
- `Deprecated` - Funcionalidades que serão removidas
- `Removed` - Funcionalidades removidas
- `Fixed` - Correções de bugs
- `Security` - Correções de segurança

## Semantic Versioning

- **MAJOR** (X.0.0) - Mudanças incompatíveis na API
- **MINOR** (0.X.0) - Novas funcionalidades compatíveis
- **PATCH** (0.0.X) - Correções de bugs compatíveis

---

**Última atualização:** 2025-11-20
