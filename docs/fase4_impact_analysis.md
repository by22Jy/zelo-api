# Fase 4: Análise de Impactos - Migração Custom Breaks

**Data:** 2025-11-16
**Branch:** feature/permite-config-customizada-intervalos
**Status:** ✅ Análise Completa

---

## 📋 Sumário Executivo

Esta análise mapeia todos os pontos do sistema afetados pela transição de `WorkSchedule.break_start/break_end` para `ProfessionalBreak`, identificando riscos críticos e propondo mitigações.

**Principais Descobertas:**
- 🔴 **CRÍTICO:** Cache de availability não é invalidado ao modificar breaks
- ⚠️ **11 arquivos principais** afetados (models, services, endpoints)
- ⚠️ **20+ endpoints** manipulam ou dependem de breaks
- ⚠️ **116 ocorrências** em arquivos de teste
- ✅ **Sistema de fallback** já implementado e funcional

---

## 🗺️ 1. Mapeamento Completo de break_start/break_end

### 1.1 Models (Definição de Dados)

**Arquivo:** `app/models/work_schedule.py`

| Linha | Tipo | Descrição |
|-------|------|-----------|
| 47-48 | SCHEMA | Definição de colunas SQLAlchemy |
| 84-86 | CONSTRAINT | Validação de consistência no banco |

```python
# Definição das colunas
break_start: Mapped[time | None] = mapped_column(nullable=True)
break_end: Mapped[time | None] = mapped_column(nullable=True)

# Constraints de validação
CheckConstraint(
    "(break_start IS NULL AND break_end IS NULL) OR "
    "(break_start IS NOT NULL AND break_end IS NOT NULL)",
    name="break_times_both_or_neither"
)
CheckConstraint(
    "break_end > break_start",
    name="break_end_after_start"
)
```

**Tipo de uso:** Schema/Read/Write (definição do banco de dados)

---

### 1.2 Schemas (Validação Pydantic)

**Arquivo:** `app/schemas/work_schedule.py`

| Linha | Schema | Tipo | Descrição |
|-------|--------|------|-----------|
| 23-24 | WorkScheduleBase | SCHEMA | Campos base |
| 36-60 | WorkScheduleBase | VALIDAÇÃO | Field validator para break_end |
| 82-83 | WorkScheduleUpdate | WRITE | Campos opcionais para update |
| 139-140 | WorkScheduleSimple | READ | Schema simplificado |
| 118-119, 190-191, 202-203 | * | DOC | Exemplos para documentação |

**Validações Implementadas:**
1. Ambos os campos existem ou ambos são None
2. `break_end > break_start`
3. Break está dentro do horário de expediente (`start_time` a `end_time`)

```python
@field_validator("break_end")
def validate_break_end(cls, v, info: ValidationInfo):
    """Valida consistência de break times."""
    break_start = info.data.get("break_start")
    start_time = info.data.get("start_time")
    end_time = info.data.get("end_time")

    # Ambos ou nenhum
    if (v is None) != (break_start is None):
        raise ValueError("break_start e break_end devem ser fornecidos juntos")

    # break_end > break_start
    if v and break_start and v <= break_start:
        raise ValueError("break_end deve ser posterior a break_start")

    # Break dentro do expediente
    if v and start_time and end_time:
        if not (start_time <= break_start < break_end <= end_time):
            raise ValueError("Intervalo deve estar dentro do horário de trabalho")

    return v
```

**Tipo de uso:** Validação (input/output da API)

---

### 1.3 Services (Lógica de Negócio)

#### WorkScheduleService

**Arquivo:** `app/services/work_schedule_service.py`

| Método | Linhas | Tipo | Descrição |
|--------|--------|------|-----------|
| `has_break()` | 86 | READ | Verifica se schedule tem break |
| `is_time_available()` | 118 | READ | Verifica se horário está durante break |
| `get_total_work_minutes()` | 145-147 | READ | Calcula duração do break para descontar |
| `get_available_time_slots()` | 190 | READ | Filtra slots fora do break |
| `format_schedule_summary()` | 220 | READ | Formata break para exibição |
| `create_schedule()` | 287-288 | **WRITE** | Atribui break_start/end ao criar |
| `create_bulk_schedules()` | 324-325 | **WRITE** | Atribui break_start/end em bulk |
| `update_schedule()` | 407-441 | **WRITE** | Pode atualizar break_start/end |
| `delete_schedule()` | 444-471 | DELETE | Deleta schedule (não modifica breaks) |

**Métodos que precisam de Dual-Write:**
1. ✅ `create_schedule()` - Criar WorkSchedule + ProfessionalBreak
2. ✅ `update_schedule()` - Atualizar ambos
3. ✅ `delete_schedule()` - Deletar ambos
4. ✅ `create_bulk_schedules()` - Criar ambos em lote

---

#### AvailabilityService

**Arquivo:** `app/services/availability_service.py`

| Método | Linhas | Tipo | Descrição |
|--------|--------|------|-----------|
| `_calculate_slots_for_professional()` | 331-332 | READ (FALLBACK) | Usa break do WorkSchedule se não houver custom breaks |
| `check_slot_availability()` | 548-549 | READ (FALLBACK) | Mesmo padrão de fallback |
| `_is_professional_available()` | 689-690 | READ (FALLBACK) | Mesmo padrão de fallback |

**Pattern de Fallback Implementado:**
```python
# Prioriza custom breaks, fallback para WorkSchedule
if settings.USE_CUSTOM_BREAKS and salon.allow_custom_breaks:
    # Usa ProfessionalBreak (novo sistema)
    professional_breaks = ProfessionalBreakService.get_active_breaks_for_date(...)
    break_ranges = [(b.start_time, b.end_time) for b in professional_breaks]
else:
    # Fallback para WorkSchedule.break_start/end (sistema antigo)
    if work_schedule.break_start and work_schedule.break_end:
        break_ranges = [(work_schedule.break_start, work_schedule.break_end)]
```

**Observação:** ✅ Sistema de fallback já está implementado e funcional!

---

#### AppointmentService

**Arquivo:** `app/services/appointment_service.py`

| Método | Linhas | Tipo | Descrição |
|--------|--------|------|-----------|
| `create_public_appointment()` | 180-192 | READ | Valida se agendamento conflita com break |

```python
# Verifica conflito com break
if work_schedule.break_start and work_schedule.break_end:
    if time_range_overlaps(
        appointment_start, appointment_end,
        work_schedule.break_start, work_schedule.break_end
    ):
        raise ConflictException(
            "Horário conflita com intervalo do profissional"
        )
```

**Tipo de uso:** Validação de conflito

---

### 1.4 Validators

**Arquivo:** `app/core/validators.py`

| Função | Linhas | Descrição |
|--------|--------|-----------|
| `validate_work_schedule_breaks()` | 250-294 | Valida consistência de break_start/end |

**Validações:**
- ✅ `break_end > break_start`
- ✅ Break dentro do expediente
- ✅ Duração mínima do break (configurable)

---

### 1.5 Utilities

**Arquivo:** `app/utils/time_slots.py`

| Função | Linhas | Status | Descrição |
|--------|--------|--------|-----------|
| `generate_available_slots()` | 336-337, 414-422 | DEPRECATED | Aceita break_start/end como parâmetros |

```python
# Parâmetros deprecados (linhas 336-337)
break_start: Optional[time] = None,
break_end: Optional[time] = None,

# Conversão para novo formato (linhas 414-422)
if break_start is not None and break_end is not None:
    warnings.warn(
        "break_start e break_end estão deprecados. Use break_ranges.",
        DeprecationWarning,
        stacklevel=2
    )
    break_ranges = [(break_start, break_end)]
```

**Observação:** Sistema já emite DeprecationWarning quando parâmetros antigos são usados.

---

### 1.6 Testes

**Arquivos com Testes:**
- `tests/integration/test_work_schedules.py` - 60+ ocorrências
- `tests/integration/test_availability.py` - 30+ ocorrências
- `tests/integration/test_appointments.py` - 20+ ocorrências
- `tests/unit/test_time_slots.py` - 6+ ocorrências

**Total:** 116+ ocorrências de `break_start/break_end`

**Principais Testes:**
- ✅ `test_create_work_schedule_with_break`
- ✅ `test_create_work_schedule_validates_break_times`
- ✅ `test_update_work_schedule`
- ✅ `test_create_work_schedule_without_break`
- ✅ `test_create_bulk_work_schedules`
- ✅ Validações de erro (break_end <= break_start, etc)

**Impacto:** Testes devem continuar passando durante toda a migração.

---

## 🌐 2. APIs e Endpoints Afetados

### 2.1 WorkSchedules Endpoint (CRUD Completo)

**Arquivo:** `app/api/v1/endpoints/work_schedules.py`

| Método | Rota | Descrição | Manipula Breaks | Impacto |
|--------|------|-----------|-----------------|---------|
| POST | `/work-schedules/` | Criar horário | ✅ SIM (create) | 🔴 Alto |
| POST | `/work-schedules/bulk` | Criar múltiplos | ✅ SIM (bulk create) | 🔴 Alto |
| GET | `/work-schedules/me` | Listar meus horários | ✅ SIM (read) | 🟡 Médio |
| GET | `/work-schedules/me/week` | Semana completa | ✅ SIM (read) | 🟡 Médio |
| GET | `/work-schedules/me/day/{day}` | Buscar por dia | ✅ SIM (read) | 🟡 Médio |
| GET | `/work-schedules/me/summary` | Resumo formatado | ✅ SIM (exibe breaks) | 🟡 Médio |
| GET | `/work-schedules/me/available-slots/{day}` | Slots disponíveis | ✅ SIM (filtra por break) | 🔴 Alto |
| GET | `/work-schedules/professional/{id}` | Horários de outro prof | ✅ SIM (read) | 🟡 Médio |
| PUT | `/work-schedules/{id}` | Atualizar horário | ✅ SIM (update) | 🔴 Alto |
| PATCH | `/work-schedules/{id}/toggle-availability` | Toggle disponibilidade | ❌ NÃO | 🟢 Baixo |
| DELETE | `/work-schedules/{id}` | Deletar horário | ⚠️ INDIRETO | 🟡 Médio |
| DELETE | `/work-schedules/me/all` | Deletar todos | ⚠️ INDIRETO | 🟡 Médio |
| POST | `/work-schedules/professional/{id}` | [ADMIN] Criar para outro | ✅ SIM (create) | 🔴 Alto |
| DELETE | `/work-schedules/professional/{id}/all` | [ADMIN] Deletar todos | ⚠️ INDIRETO | 🟡 Médio |

**Total:** 14 endpoints, 9 manipulam breaks diretamente

**Endpoints Críticos (Precisam de Dual-Write):**
1. `POST /work-schedules/` - Mais usado pelos profissionais
2. `PUT /work-schedules/{id}` - Modificações frequentes
3. `POST /work-schedules/bulk` - Criação inicial de horários
4. `DELETE /work-schedules/{id}` - Precisa deletar ProfessionalBreak também

---

### 2.2 Public Booking Endpoint

**Arquivo:** `app/api/v1/endpoints/public_booking.py`

| Método | Rota | Descrição | Usa Breaks | Impacto |
|--------|------|-----------|------------|---------|
| GET | `/public/salon/{slug}` | Info do salão | ❌ NÃO | 🟢 Baixo |
| POST | `/public/salon/{slug}/availability` | Calcular disponibilidade | ✅ SIM (via AvailabilityService) | 🔴 Alto |
| POST | `/public/salon/{slug}/appointments` | Criar agendamento | ✅ SIM (valida conflito) | 🔴 Alto |
| POST | `/public/salon/{slug}/check-customer` | Verificar cliente | ❌ NÃO | 🟢 Baixo |

**Total:** 4 endpoints, 2 usam breaks indiretamente

**Observação:** Endpoints públicos são os mais utilizados (clientes agendando). **Alta prioridade para estabilidade.**

---

### 2.3 Appointments Endpoint

**Arquivo:** `app/api/v1/endpoints/appointments.py`

- Usa `AppointmentService` que valida conflitos com breaks
- Endpoints de criação/atualização verificam se horário está fora do break
- **Impacto:** Médio (validação indireta)

---

## 💾 3. Dependências de Cache

### 3.1 Sistema de Cache Atual

**Arquivo:** `app/core/cache.py`

**Implementação:** In-memory cache (SimpleCache)

**Métodos Principais:**
- `set(key, value, ttl_seconds)` - Armazena com TTL
- `get(key)` - Recupera valor
- `delete(key)` - Deleta chave específica
- `delete_by_prefix(prefix)` - **Deleta por padrão** ← USADO PARA INVALIDAÇÃO
- `clear()` - Limpa todo o cache

**Decorator:** `@cached(ttl_seconds, key_prefix)`

**Observação:** Cache é in-memory (não distribuído). Pode ser migrado para Redis no futuro.

---

### 3.2 Caches Relacionados a Breaks

#### Cache de Availability

**Arquivo:** `app/services/availability_service.py:61`

```python
@cached(ttl_seconds=300, key_prefix="availability")
def get_available_slots(...):
    # Calcula slots disponíveis considerando breaks
    # TTL: 5 minutos
```

**Pattern de chave:** `availability:{salon_id}:{professional_id}:{date}`

**Invalidação Atual:**
```python
# app/services/appointment_service.py:303
# Invalidado ao criar agendamento
cache.delete_by_prefix(f"availability:{salon_id}")
```

---

#### Cache de ProfessionalBreaks

**Arquivo:** `app/services/professional_break_service.py:686`

```python
@cached(ttl_seconds=300, key_prefix="professional_breaks")
def get_active_breaks_for_date(...):
    # Busca breaks customizados
    # TTL: 5 minutos
```

**Pattern de chave:** `professional_breaks:{professional_id}:{date}`

**Invalidação Atual:**
```python
# Invalidado ao criar/atualizar/deletar ProfessionalBreak
cache.delete_by_prefix(f"professional_breaks:{professional_id}")
```

---

### 3.3 🔴 PROBLEMA CRÍTICO IDENTIFICADO

**Issue:** `WorkScheduleService` NÃO invalida cache ao modificar breaks

**Impacto:**
- Modificar `break_start/break_end` em `WorkSchedule` não reflete em availability por até **5 minutos**
- Cliente pode tentar agendar em horário que não existe mais (break foi adicionado)
- Cliente pode não ver slot que deveria estar disponível (break foi removido)

**Métodos Afetados:**
- ❌ `create_schedule()` - Não invalida cache
- ❌ `update_schedule()` - Não invalida cache

**Solução Necessária:**

```python
# Adicionar em create_schedule() e update_schedule()
from app.core.cache import cache

# Buscar salon_id do professional
professional = db.query(Professional).filter(
    Professional.id == professional_id
).first()

if not professional:
    raise NotFoundException("Profissional não encontrado")

# Invalidar cache de availability
cache.delete_by_prefix(f"availability:{professional.salon_id}")

# Log da invalidação
logger.info(
    f"Cache de availability invalidado para salão {professional.salon_id}",
    extra={"professional_id": professional_id, "salon_id": professional.salon_id}
)
```

**Prioridade:** 🔴 **ALTA** - Implementar ANTES de dual-write

---

## 🗄️ 4. Queries ao Banco de Dados

### 4.1 Queries com Filtro em break_start/break_end

**Query 1: Buscar schedules COM break**
```python
# Usado em scripts de migração
db.query(WorkSchedule).filter(
    WorkSchedule.break_start.isnot(None),
    WorkSchedule.break_end.isnot(None)
).all()
```

**Query 2: Buscar schedule por professional + dia**
```python
# Usado em availability, appointment validation
db.query(WorkSchedule).filter(
    WorkSchedule.professional_id == prof_id,
    WorkSchedule.day_of_week == day,
    WorkSchedule.is_available == True
).first()
```

**Índices Existentes:**
- ✅ `professional_id` (Foreign Key - indexed)
- ✅ `day_of_week` (parte de unique constraint)

**Performance:** Queries são rápidas (campos indexados)

---

### 4.2 Joins Envolvendo WorkSchedule

**Relationships:**
- `Professional.work_schedules` - One-to-Many
- `WorkSchedule.professional` - Many-to-One

**Uso Principal:**
```python
# Buscar professional com schedules
professional = db.query(Professional).options(
    joinedload(Professional.work_schedules)
).filter(Professional.id == prof_id).first()
```

**Impacto de Dual-Write:**
- Adicionar queries INSERT/UPDATE/DELETE para `ProfessionalBreak`
- Estimativa: +1-2 queries extras por operação
- Performance: Aceitável (operações não são de alta frequência)

---

## 🚦 5. Feature Flags e Configuração

### 5.1 Feature Flag Global

**Arquivo:** `app/core/config.py:58`

```python
USE_CUSTOM_BREAKS: bool = True
```

**Arquivo:** `.env.example:13`

```bash
USE_CUSTOM_BREAKS=True
```

**Estado Atual:** ✅ HABILITADO

---

### 5.2 Feature Flag por Salão

**Modelo:** `app/models/salon.py:74-80`

```python
allow_custom_breaks: Mapped[bool] = mapped_column(
    Boolean,
    default=False,  # ← Default é FALSE
    nullable=False,
    comment="Se profissionais podem criar intervalos customizados. "
            "Se FALSE, apenas admin/owner pode gerenciar via WorkSchedule."
)
```

**Estado Atual em Produção:**
- TODOS os salões existentes têm `allow_custom_breaks = False`
- Apenas novos salões criados após Fase 1 podem ter `True`

---

### 5.3 Lógica de Ativação (Duplo Flag)

| USE_CUSTOM_BREAKS (global) | salon.allow_custom_breaks | Sistema Usado |
|----------------------------|---------------------------|---------------|
| ✅ True | ✅ True | ProfessionalBreak (novo) |
| ✅ True | ❌ False | WorkSchedule breaks (antigo) |
| ❌ False | ✅ True | WorkSchedule breaks (antigo) |
| ❌ False | ❌ False | WorkSchedule breaks (antigo) |

**Pattern usado no código:**
```python
if settings.USE_CUSTOM_BREAKS and salon.allow_custom_breaks:
    # Novo sistema (ProfessionalBreak)
    professional_breaks = ProfessionalBreakService.get_active_breaks_for_date(...)
else:
    # Sistema antigo (WorkSchedule.break_start/end)
    if work_schedule.break_start and work_schedule.break_end:
        break_ranges = [(work_schedule.break_start, work_schedule.break_end)]
```

**Arquivos que implementam:**
- `app/services/availability_service.py` (3 locais)
- `app/services/professional_break_service.py` (validação de permissão)

---

## ⚠️ 6. Riscos Identificados e Mitigações

### RISCO 1: Cache Invalidation 🔴 CRÍTICO

**Descrição:**
- `WorkScheduleService.update_schedule()` não invalida cache de availability
- `WorkScheduleService.create_schedule()` não invalida cache de availability

**Impacto:**
- 🔴 **Alto** - Dados incorretos exibidos aos clientes por até 5 minutos
- Cliente pode tentar agendar em slot que não existe
- Cliente pode não ver slot que deveria estar disponível

**Probabilidade:** 🔴 Alta (ocorre sempre que breaks são modificados)

**Mitigação:**
1. ✅ Adicionar `cache.delete_by_prefix(f"availability:{salon_id}")` em:
   - `create_schedule()`
   - `update_schedule()`
   - `delete_schedule()` (opcional, mas recomendado)

2. ✅ Adicionar logging de invalidação:
   ```python
   logger.info(
       "Cache invalidated after schedule modification",
       extra={
           "professional_id": professional_id,
           "salon_id": salon_id,
           "operation": "update_schedule"
       }
   )
   ```

3. ✅ Adicionar teste de integração:
   ```python
   def test_update_schedule_invalidates_cache():
       # Criar schedule com cache populado
       # Modificar break
       # Verificar que cache foi invalidado
   ```

**Prioridade:** 🔴 **IMPLEMENTAR ANTES DE DUAL-WRITE**

---

### RISCO 2: Dual-Write Durante Migração 🟡 MÉDIO

**Descrição:**
- Durante Fase 4, precisamos manter `WorkSchedule.break_start/end` sincronizado com `ProfessionalBreak`
- Falha na sincronização pode causar inconsistência de dados

**Impacto:**
- 🟡 **Médio** - Dados inconsistentes entre sistemas antigo e novo
- Rollback mais difícil se houver divergências

**Probabilidade:** 🟡 Média (depende de implementação correta)

**Mitigação:**
1. ✅ Implementar dual-write em 4 métodos:
   - `create_schedule()` → Criar WorkSchedule E ProfessionalBreak
   - `update_schedule()` → Atualizar ambos (ou criar/deletar conforme necessário)
   - `delete_schedule()` → Deletar ambos
   - `create_bulk_schedules()` → Criar ambos em lote

2. ✅ Tratamento de erros robusto:
   ```python
   try:
       # Criar/atualizar ProfessionalBreak
       ProfessionalBreakService.create_recurring_break(...)
   except Exception as e:
       logger.warning(
           f"Dual-write failed, continuing with WorkSchedule only: {e}",
           extra={"professional_id": professional_id, "error": str(e)}
       )
       # NÃO propagar erro - dual-write é best-effort
   ```

3. ✅ Logging extensivo:
   - Log quando dual-write é executado
   - Log quando dual-write falha
   - Log quando dual-write é pulado (já existe)

4. ✅ Script de validação de consistência:
   ```python
   # scripts/validate_dual_write_consistency.py
   # Compara WorkSchedule.break_* com ProfessionalBreak
   # Relata inconsistências
   ```

**Prioridade:** 🟡 Implementar durante Categoria B

---

### RISCO 3: Testes Afetados 🟡 MÉDIO

**Descrição:**
- 116 ocorrências de `break_start/break_end` em testes
- Testes devem continuar passando durante toda a migração

**Impacto:**
- 🟡 **Médio** - Regressão em funcionalidade se testes quebrarem
- Dificulta validação de mudanças

**Probabilidade:** 🟡 Média (testes bem escritos devem continuar funcionando)

**Mitigação:**
1. ✅ Manter compatibilidade total durante transição
   - WorkSchedule.break_start/end continua funcionando
   - Dual-write mantém sincronização

2. ✅ Executar suite completa de testes após cada mudança:
   ```bash
   pytest tests/ -v --cov
   ```

3. ✅ Adicionar testes específicos de dual-write:
   - `tests/integration/test_dual_write_integration.py`
   - Testes para cada cenário (create, update, delete)

4. ✅ Manter cobertura > 85%:
   - Target atual: 77% (255 testes)
   - Target pós-Fase 4: > 85%

**Prioridade:** 🟡 Validar continuamente durante implementação

---

### RISCO 4: Performance Degradada com Dual-Write 🟢 BAIXO

**Descrição:**
- Dual-write adiciona 1-2 queries extras por operação
- Pode impactar tempo de resposta

**Impacto:**
- 🟢 **Baixo** - Operações de schedule não são de alta frequência
- Estimativa: +50-100ms por operação

**Probabilidade:** 🟢 Baixa (operações são síncronas, banco local)

**Mitigação:**
1. ✅ Benchmark antes/depois:
   ```python
   # tests/performance/test_dual_write_performance.py
   # Medir tempo de create_schedule() com/sem dual-write
   ```

2. ✅ Dual-write não bloqueia operação principal:
   - Falha em ProfessionalBreak não impede criar WorkSchedule
   - Try/except garante que erro não propaga

3. ✅ Monitorar métricas:
   - Tempo médio de resposta
   - 95th percentile
   - Taxa de sucesso de dual-write

**Critério de Aceitação:** Degradação < 20% em tempo de resposta

**Prioridade:** 🟢 Validar em Categoria E (Testes e Validação)

---

### RISCO 5: Validações Duplicadas 🟢 BAIXO

**Descrição:**
- Validações existem em 3 camadas:
  - Schema Pydantic (`app/schemas/work_schedule.py`)
  - Validators (`app/core/validators.py`)
  - Database Constraints (`app/models/work_schedule.py`)

**Impacto:**
- 🟢 **Baixo** - Validações redundantes são positivas (defense in depth)
- Pode confundir durante debugging

**Probabilidade:** 🟢 Baixa (validações são consistentes)

**Mitigação:**
1. ✅ Manter validações durante transição
   - Garantem compatibilidade com sistema antigo
   - Protegem contra dados inválidos

2. ✅ Documentar onde cada validação ocorre (este documento)

3. ✅ Após migração completa, avaliar se alguma pode ser removida

**Prioridade:** 🟢 Monitorar, não requer ação imediata

---

### RISCO 6: Complexidade de Rollback Aumenta 🟡 MÉDIO

**Descrição:**
- Com dual-write, rollback se torna mais complexo
- Dados em `ProfessionalBreak` podem precisar ser removidos

**Impacto:**
- 🟡 **Médio** - Rollback não é instantâneo
- Requer script de cleanup

**Probabilidade:** 🟢 Baixa (planejamento cuidadoso)

**Mitigação:**
1. ✅ Documentar procedimento de rollback atualizado:
   - `docs/rollback_plan_custom_breaks.md`

2. ✅ Feature flags permitem desabilitar dual-write:
   ```python
   # Adicionar flag específico para dual-write
   ENABLE_DUAL_WRITE: bool = True
   ```

3. ✅ Script de cleanup se necessário:
   ```python
   # scripts/cleanup_professional_breaks.py
   # Remove ProfessionalBreaks criados via dual-write
   # Mantém apenas os criados manualmente
   ```

**Prioridade:** 🟡 Documentar em Categoria F

---

## 📊 7. Estatísticas Finais

### Arquivos Afetados por Categoria

| Categoria | Arquivos | Criticidade |
|-----------|----------|-------------|
| **Models** | 1 (work_schedule.py) | 🟡 Médio |
| **Schemas** | 1 (work_schedule.py) | 🟡 Médio |
| **Services** | 3 (work_schedule, availability, appointment) | 🔴 Alto |
| **Endpoints** | 3 (work_schedules, public_booking, appointments) | 🔴 Alto |
| **Utils** | 1 (time_slots.py) | 🟢 Baixo (deprecated) |
| **Validators** | 1 (validators.py) | 🟡 Médio |
| **Testes** | 3+ arquivos (116 ocorrências) | 🔴 Alto |
| **Cache** | 1 (cache.py) | 🔴 Alto (invalidação) |

**Total:** ~14 arquivos principais

---

### Operações por Tipo

| Tipo | Quantidade | Arquivos |
|------|------------|----------|
| **READ (leitura)** | ~25 locais | Services, endpoints, utils |
| **WRITE (escrita)** | 4 locais | WorkScheduleService (create, update, bulk) |
| **DELETE (deleção)** | 2 locais | WorkScheduleService (delete, delete_all) |
| **VALIDAÇÃO** | 6 locais | Schemas, validators, models |
| **DEPRECATED** | 1 local | time_slots.py |

**Total:** ~38 pontos de uso

---

### Endpoints por Impacto

| Impacto | Quantidade | Endpoints |
|---------|------------|-----------|
| 🔴 **Alto** | 7 | create, update, bulk create, availability, appointments |
| 🟡 **Médio** | 10 | read, list, summary, delete |
| 🟢 **Baixo** | 3 | toggle, admin endpoints |

**Total:** ~20 endpoints afetados

---

## 🎯 8. Recomendações para Fase 4

### Prioridade 1: ANTES de iniciar Dual-Write

1. ✅ **Implementar invalidação de cache** (RISCO 1)
   - Adicionar em `create_schedule()`
   - Adicionar em `update_schedule()`
   - Adicionar em `delete_schedule()`
   - Testar invalidação funciona

2. ✅ **Criar testes de invalidação de cache**
   - Verificar cache é limpo após modificar breaks
   - Verificar availability reflete mudanças imediatamente

---

### Prioridade 2: Durante Dual-Write (Categoria B)

1. ✅ **Implementar dual-write robusto** (RISCO 2)
   - Try/except para não quebrar operação principal
   - Logging extensivo
   - Tratamento de casos edge (break já existe, etc)

2. ✅ **Adicionar testes de integração**
   - Cenário: criar schedule com break
   - Cenário: atualizar break existente
   - Cenário: remover break
   - Cenário: deletar schedule deleta break
   - Cenário: erro em dual-write não quebra operação

---

### Prioridade 3: Validação (Categoria E)

1. ✅ **Executar suite completa de testes** (RISCO 3)
   - Garantir 255+ testes passando
   - Manter cobertura > 85%

2. ✅ **Benchmark de performance** (RISCO 4)
   - Medir tempo de create_schedule() antes/depois
   - Validar degradação < 20%

3. ✅ **Script de validação de consistência**
   - Verificar WorkSchedule ↔ ProfessionalBreak sincronizados
   - Relatar divergências

---

### Prioridade 4: Pós-Migração

1. ✅ **Monitorar métricas** (Categoria C)
   - Taxa de sucesso de dual-write
   - Tempo de resposta de endpoints
   - Uso de sistema antigo vs novo

2. ✅ **Documentar procedimentos** (Categoria F)
   - Rollback plan atualizado
   - Troubleshooting comum
   - FAQ

---

## 📚 9. Referências

- **Fase 3 - Relatório Final:** `docs/fase3_final_report.md`
- **Feature Flag:** `docs/feature_flag_custom_breaks.md`
- **Rollback Plan:** `docs/rollback_plan_custom_breaks.md`
- **Cache Documentation:** `docs/cache_documentation.md`
- **Fase 4 - Tarefas:** `docs/fase4_migration_tasks.md`

---

## ✅ Conclusão

**Análise completa. Sistema está pronto para Fase 4.**

**Próximos Passos:**
1. ✅ Implementar invalidação de cache (CRÍTICO)
2. ✅ Criar documento de estratégia de rollout (Tarefa A.2)
3. ✅ Iniciar implementação de dual-write (Categoria B)

**Riscos Críticos Identificados:** 1 (cache invalidation)
**Riscos Médios:** 3 (dual-write, testes, rollback)
**Riscos Baixos:** 2 (performance, validações)

**Status:** ✅ Pronto para implementação

---

**Documento criado em:** 2025-11-16
**Responsável:** Equipe de Desenvolvimento
**Última revisão:** 2025-11-16
