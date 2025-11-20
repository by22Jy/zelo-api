# Fase 3: Resumo de Mudanças - Algoritmo de Disponibilidade

**Data:** 2025-11-16
**Branch:** feature/permite-config-customizada-intervalos
**Versão:** 1.0.0

---

## 📋 Sumário Executivo

A Fase 3 implementou suporte a **múltiplos intervalos customizados** por profissional, permitindo que profissionais configurem breaks flexíveis por dia da semana ou data específica.

**Mudanças Principais:**
- ✅ Algoritmo de disponibilidade atualizado para suportar múltiplos breaks
- ✅ Sistema de cache implementado para otimização
- ✅ Feature flag para rollback seguro
- ✅ **ZERO mudanças na API pública** (backward compatible)

---

## 🔄 Mudanças na API

### API Pública (Endpoints)

**Status:** ✅ **ZERO MUDANÇAS**

Todos os endpoints públicos mantêm exatamente a mesma assinatura:

```http
POST /api/v1/public/salon/{slug}/availability
```

**Request (inalterado):**
```json
{
  "service_id": 1,
  "appointment_date": "2025-11-20",
  "professional_id": 2  // opcional
}
```

**Response (inalterado):**
```json
{
  "date": "2025-11-20",
  "service_name": "Corte de Cabelo",
  "available_slots": [
    {
      "time": "09:00",
      "end_time": "09:30",
      "professional_id": 1
    }
  ]
}
```

**Conclusão:** Clientes consumindo a API não precisam fazer nenhuma mudança.

---

## 🔧 Mudanças Internas

### 1. Algoritmo de Disponibilidade (`AvailabilityService`)

**Arquivo:** `app/services/availability_service.py`

**Mudanças:**

#### Nova Camada 4.5: Busca de Breaks Customizados

```python
# ANTES (sistema antigo)
# Usava apenas WorkSchedule.break_start/break_end

# DEPOIS (sistema novo)
if settings.USE_CUSTOM_BREAKS and salon.allow_custom_breaks:
    professional_breaks = ProfessionalBreakService.get_active_breaks_for_date(
        db=db,
        professional_id=professional.id,
        target_date=target_date
    )
    break_ranges = [(brk.start_time, brk.end_time) for brk in professional_breaks]
else:
    break_ranges = []

# Fallback para sistema antigo
if not break_ranges and work_schedule.break_start and work_schedule.break_end:
    break_ranges = [(work_schedule.break_start, work_schedule.break_end)]
```

**Métodos Modificados:**
1. `_calculate_slots_for_professional()` - Linhas 314-332
2. `check_slot_availability()` - Linhas 531-549
3. `_is_professional_available()` - Linhas 672-690

### 2. Função `is_slot_available()`

**Arquivo:** `app/utils/time_slots.py`

**Mudanças:**

#### Nova Assinatura com Múltiplos Breaks

```python
# ANTES
def is_slot_available(
    slot_start: time,
    slot_end: time,
    break_start: Optional[time] = None,  # Deprecated
    break_end: Optional[time] = None,    # Deprecated
    occupied_ranges: List[Tuple[time, time]] = None
) -> bool:

# DEPOIS
def is_slot_available(
    slot_start: time,
    slot_end: time,
    break_start: Optional[time] = None,  # Deprecated (mantido para compatibilidade)
    break_end: Optional[time] = None,    # Deprecated (mantido para compatibilidade)
    occupied_ranges: List[Tuple[time, time]] = None,
    break_ranges: Optional[List[Tuple[time, time]]] = None  # NOVO
) -> bool:
```

**Comportamento:**
- Aceita lista de múltiplos breaks via `break_ranges`
- Mantém backward compatibility com `break_start`/`break_end`
- Emite `DeprecationWarning` ao usar parâmetros antigos

### 3. Novo Service: `ProfessionalBreakService`

**Arquivo:** `app/services/professional_break_service.py` (novo)

**Métodos Principais:**
- `get_active_breaks_for_date()` - Busca breaks ativos (com cache)
- `create_recurring_break()` - Cria break recorrente
- `create_ponctual_break()` - Cria break pontual
- `update_break()` - Atualiza break
- `delete_break()` - Remove break

**Cache:** TTL de 300 segundos (5 minutos)

---

## 💾 Sistema de Cache

### Cache Implementado

**1. Cache do Endpoint de Availability**

**Localização:** `AvailabilityService.get_available_slots()`

```python
@cached(ttl_seconds=300, key_prefix="availability")
def get_available_slots(...):
```

**Configuração:**
- TTL: 300 segundos (5 minutos)
- Key prefix: `availability`
- Invalidação: Ao criar/cancelar agendamentos

**2. Cache de Professional Breaks**

**Localização:** `ProfessionalBreakService.get_active_breaks_for_date()`

```python
@cached(ttl_seconds=300, key_prefix="professional_breaks")
def get_active_breaks_for_date(...):
```

**Configuração:**
- TTL: 300 segundos (5 minutos)
- Key prefix: `professional_breaks`
- Invalidação: Ao criar/atualizar/deletar breaks

### Invalidação de Cache

**Sincronizada em 4 operações:**

1. `create_recurring_break()`:
   ```python
   cache.delete_by_prefix(f"professional_breaks:{professional_id}")
   cache.delete_by_prefix(f"availability:{salon_id}")
   ```

2. `create_ponctual_break()` (idem)
3. `update_break()` (idem)
4. `delete_break()` (idem)

**Impacto:**
- Primeira chamada: ~6 queries
- Chamadas subsequentes: ~0 queries (cache hit)
- Média medida: 1.5 queries (90% cache hit rate)

---

## 🚀 Feature Flag

### Configuração Global

**Arquivo:** `app/core/config.py`

```python
class Settings(BaseSettings):
    # ... outros campos ...

    USE_CUSTOM_BREAKS: bool = True  # Linha 58
```

**Variável de Ambiente:** `.env`

```bash
USE_CUSTOM_BREAKS=True  # Habilita sistema novo
USE_CUSTOM_BREAKS=False # Volta para sistema antigo
```

### Controle por Salão

**Modelo:** `Salon`
**Campo:** `allow_custom_breaks: bool` (default: `False`)

### Lógica Combinada

```python
if settings.USE_CUSTOM_BREAKS and salon.allow_custom_breaks:
    # Usar breaks customizados do ProfessionalBreakService
else:
    # Usar sistema legado (WorkSchedule.break_start/break_end)
```

**Rollback:**
- Tipo A: Desabilitar global (`USE_CUSTOM_BREAKS=False`) - 2-5 min
- Tipo B: Desabilitar por salão (SQL UPDATE) - 5 min
- Tipo C: Redeploy de código - 10-20 min

Ver `docs/rollback_plan_custom_breaks.md` para detalhes.

---

## 📊 Novos Modelos e Schemas

### Modelo: `ProfessionalBreak`

**Arquivo:** `app/models/professional_break.py` (novo)

**Campos:**
- `id`: Primary key
- `professional_id`: FK para Professional
- `break_type`: Enum ('RECURRING' ou 'PONCTUAL')
- `day_of_week`: 0-6 (apenas para RECURRING)
- `break_date`: Data específica (apenas para PONCTUAL)
- `start_time`: Horário início
- `end_time`: Horário fim
- `reason`: Motivo (opcional)
- `is_active`: Boolean

**Constraints:**
- RECURRING requer `day_of_week` (não pode ter `break_date`)
- PONCTUAL requer `break_date` (não pode ter `day_of_week`)
- `end_time` deve ser após `start_time`

### Schema: `ProfessionalBreakCreate`

**Arquivo:** `app/schemas/professional_break.py` (novo)

```python
class ProfessionalBreakCreate(BaseModel):
    professional_id: int
    break_type: BreakType  # 'RECURRING' ou 'PONCTUAL'
    day_of_week: Optional[int] = None  # 0-6
    break_date: Optional[date] = None
    start_time: time
    end_time: time
    reason: Optional[str] = None
```

---

## 🗄️ Migração de Banco de Dados

**Arquivo:** `alembic/versions/55923f5c2cf4_add_professional_breaks_table.py`

**Tabela Criada:** `professional_breaks`

**SQL Executado:**
```sql
CREATE TABLE professional_breaks (
    id SERIAL PRIMARY KEY,
    professional_id INTEGER NOT NULL REFERENCES professionals(id),
    break_type VARCHAR(20) NOT NULL,
    day_of_week INTEGER,
    break_date DATE,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    reason VARCHAR(255),
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Constraints
ALTER TABLE professional_breaks
  ADD CONSTRAINT check_end_time_after_start
  CHECK (end_time > start_time);

ALTER TABLE professional_breaks
  ADD CONSTRAINT check_recurring_has_day_of_week
  CHECK (
    (break_type = 'RECURRING' AND day_of_week IS NOT NULL AND break_date IS NULL)
    OR
    (break_type = 'PONCTUAL' AND break_date IS NOT NULL AND day_of_week IS NULL)
  );

-- Índices
CREATE INDEX idx_professional_breaks_professional
  ON professional_breaks(professional_id);

CREATE INDEX idx_professional_breaks_date
  ON professional_breaks(break_date)
  WHERE break_date IS NOT NULL;
```

**Migração Reversível:** ✅ Sim (`downgrade()` implementado)

---

## ✅ Backward Compatibility

### 100% Compatível com Sistema Anterior

**1. API Pública:**
- Zero mudanças em endpoints
- Zero mudanças em request/response

**2. Algoritmo:**
- Fallback automático para `WorkSchedule.break_start/break_end`
- Funciona mesmo com `USE_CUSTOM_BREAKS=False`

**3. Parâmetros Deprecados:**
- `break_start` e `break_end` ainda funcionam
- Emitem `DeprecationWarning` para migração gradual

**4. Testes:**
- 255 testes passando (133 unitários + 122 integração)
- Zero breaking changes detectados

---

## 📈 Performance

### Benchmarks (Pós-Fase 3)

| Métrica | Baseline | Pós-Fase 3 | Diferença |
|---------|----------|------------|-----------|
| **Tempo médio** | 1.88ms | 2.08ms | +0.20ms (+10.5%) |
| **Queries médias** | 1.5 | 1.5 | 0 (mantido) |
| **Slots disponíveis** | Variável | Idêntico | 0 (mantido) |

**Conclusão:** ✅ Performance mantida (degradação de 0.20ms é imperceptível)

Ver `docs/performance_post_phase3.md` para análise completa.

---

## 📚 Documentação Criada

### Documentos Técnicos

1. **`docs/performance_baseline.md`** - Baseline de performance (pré-Fase 3)
2. **`docs/performance_post_phase3.md`** - Análise de performance (pós-Fase 3)
3. **`docs/feature_flag_custom_breaks.md`** - Como usar feature flag
4. **`docs/rollback_plan_custom_breaks.md`** - Procedimentos de rollback
5. **`docs/fase3_algoritmos_tasks.md`** - Lista de tarefas executadas
6. **`docs/fase3_changes_summary.md`** - Este documento

### Testes

1. **`tests/unit/test_time_slots.py`** - 8 novos testes para múltiplos breaks
2. **`tests/unit/test_professional_break_model.py`** - Testes do modelo
3. **`tests/unit/test_professional_break_schemas.py`** - Testes dos schemas
4. **`tests/unit/test_professional_break_service_validations.py`** - Validações
5. **`tests/integration/test_professional_break_service.py`** - Testes integração
6. **`tests/performance/benchmark_availability.py`** - Benchmarks

---

## 🎯 Impacto nos Componentes

### Componentes Modificados

| Componente | Mudança | Impacto |
|------------|---------|---------|
| `AvailabilityService` | Integração com ProfessionalBreakService | Interno - API inalterada |
| `is_slot_available()` | Suporte a múltiplos breaks | Backward compatible |
| `Salon` model | Campo `allow_custom_breaks` | Novo campo (default: False) |
| `config.py` | Feature flag `USE_CUSTOM_BREAKS` | Novo campo (default: True) |
| `.env.example` | Documentação da flag | Informativo |

### Componentes Novos

| Componente | Tipo | Propósito |
|------------|------|-----------|
| `ProfessionalBreak` | Model | Armazenar breaks customizados |
| `ProfessionalBreakService` | Service | Lógica de negócio de breaks |
| `ProfessionalBreakCreate/Update` | Schemas | Validação de input |
| Migration `55923f5c2cf4` | DB | Criar tabela `professional_breaks` |

### Componentes Inalterados

**API Pública:**
- ✅ `/public/salon/{slug}/availability` - Sem mudanças
- ✅ `/public/salon/{slug}/appointments` - Sem mudanças
- ✅ Todos os outros endpoints públicos - Sem mudanças

**Frontends/Clientes:**
- ✅ Nenhum cliente precisa atualizar código
- ✅ Comportamento mantido 100%

---

## 🔄 Fluxo de Migração Recomendado

### Fase 1: Deploy em Staging

1. Fazer deploy do código novo
2. Executar migration: `alembic upgrade head`
3. Validar com `USE_CUSTOM_BREAKS=True`
4. Testar rollback: `USE_CUSTOM_BREAKS=False`
5. Smoke tests completos

### Fase 2: Rollout Gradual em Produção

1. Deploy em produção com `USE_CUSTOM_BREAKS=True`
2. **Semana 1:** Ativar para 1-2 salões piloto
   ```sql
   UPDATE salons SET allow_custom_breaks = true WHERE id IN (1, 2);
   ```
3. **Semana 2-3:** Expandir para 10-20% dos salões
4. **Semana 4+:** Rollout completo (salões decidem individualmente)

### Fase 3: Deprecação do Sistema Antigo (Futuro)

1. Após 3-6 meses de uso
2. Remover parâmetros `break_start`/`break_end` deprecados
3. Simplificar código (remover fallbacks)

---

## 🚨 Pontos de Atenção

### Durante o Deploy

1. **Migration é irreversível de dados:**
   - Criar tabela é OK
   - Mas dados de breaks criados não voltam no rollback
   - Solução: Manter migration + desabilitar feature flag

2. **Cache precisa ser limpo:**
   - Após deploy, considerar flush do cache
   - Ou esperar TTL de 5 minutos expirar

3. **Monitorar métricas:**
   - Tempo de resposta `/availability`
   - Cache hit rate
   - Número de queries por request

### Em Produção

1. **Feature flag deve ser configurável:**
   - Via variável de ambiente (não hardcoded)
   - Permitir rollback rápido

2. **Salões devem optar-in:**
   - `allow_custom_breaks` deve começar `False`
   - Ativar gradualmente após validação

3. **Logs e alertas:**
   - Monitorar erros em `ProfessionalBreakService`
   - Alertar se tempo de resposta > 10ms

---

## 📞 Suporte e Troubleshooting

### Problemas Comuns

**1. Performance degradada:**
- Verificar cache hit rate
- Validar índices no banco
- Ver `docs/performance_post_phase3.md`

**2. Breaks não aparecendo:**
- Verificar `USE_CUSTOM_BREAKS=True`
- Verificar `salon.allow_custom_breaks=True`
- Verificar `is_active=True` no break

**3. Erro ao criar break:**
- Validar constraints (end_time > start_time)
- Validar tipo (RECURRING precisa day_of_week)
- Ver logs do `ProfessionalBreakService`

### Contatos de Emergência

Ver `docs/rollback_plan_custom_breaks.md` seção "Contatos de Emergência"

---

**Última Atualização:** 2025-11-16
**Versão do Documento:** 1.0.0
**Autor:** Equipe de Desenvolvimento
