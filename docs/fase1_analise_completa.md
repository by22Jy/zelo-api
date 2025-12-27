# Fase 1: Análise Completa do Código - Algoritmo de Disponibilidade

**Data:** 2025-11-16
**Branch:** feature/permite-config-customizada-intervalos
**Status:** ✅ COMPLETA

---

## 1. Implementação Atual de `is_slot_available()`

### Localização
- **Arquivo:** `app/utils/time_slots.py`
- **Linhas:** 333-391

### Assinatura Atual
```python
def is_slot_available(
    slot_start: time,
    slot_end: time,
    break_start: Optional[time],
    break_end: Optional[time],
    occupied_ranges: List[Tuple[time, time]]
) -> bool:
```

### Lógica Atual

**Parâmetros:**
- `slot_start`: Horário de início do slot
- `slot_end`: Horário de fim do slot
- `break_start`: Início do intervalo (ÚNICO intervalo)
- `break_end`: Fim do intervalo (ÚNICO intervalo)
- `occupied_ranges`: Lista de horários ocupados por agendamentos

**Algoritmo:**
1. **Verificação de Break** (linhas 381-383):
   - ⚠️ **LIMITAÇÃO:** Verifica apenas UM intervalo
   - Se `break_start` e `break_end` existem, verifica sobreposição
   - Usa função helper `time_range_overlaps()`

2. **Verificação de Agendamentos** (linhas 386-388):
   - Itera sobre `occupied_ranges`
   - Verifica sobreposição com cada agendamento
   - Retorna `False` se houver conflito

3. **Retorno:**
   - `True`: Slot disponível (sem conflitos)
   - `False`: Slot indisponível (conflito com break ou agendamento)

### Limitação Crítica
**Suporta apenas 1 intervalo por dia** (do WorkSchedule). Não pode processar múltiplos intervalos customizados.

---

## 2. Implementação Atual de `_calculate_slots_for_professional()`

### Localização
- **Arquivo:** `app/services/availability_service.py`
- **Linhas:** 246-342

### Assinatura
```python
@staticmethod
def _calculate_slots_for_professional(
    db: Session,
    professional: Professional,
    service: Service,
    target_date: date,
    interval_minutes: int,
    salon: Salon
) -> List[Dict]:
```

### Arquitetura de 6 Camadas

**Camada 1: Busca de Horário de Trabalho** (linhas 265-275)
```python
day_of_week = target_date.weekday()
work_schedule = db.query(WorkSchedule).filter(
    WorkSchedule.professional_id == professional.id,
    WorkSchedule.day_of_week == day_of_week,
    WorkSchedule.is_available
).first()
```

**Camada 2: Geração de Slots Base** (linhas 281-286)
```python
candidate_slots = get_time_slots_between(
    start_time=work_schedule.start_time,
    end_time=work_schedule.end_time,
    slot_duration_minutes=service.duration_minutes,
    interval_minutes=interval_minutes
)
```

**Camada 3: Busca de Agendamentos Existentes** (linhas 292-305)
```python
existing_appointments = db.query(Appointment).filter(
    Appointment.professional_id == professional.id,
    Appointment.appointment_date == target_date,
    Appointment.status.in_([
        AppointmentStatus.CONFIRMED,
        AppointmentStatus.COMPLETED
    ])
).all()
```

**Camada 4: Filtragem de Disponibilidade** (linhas 311-329)
```python
for slot_start, slot_end in candidate_slots:
    if is_slot_available(
        slot_start=slot_start,
        slot_end=slot_end,
        break_start=work_schedule.break_start,  # ⚠️ INTERVALO ÚNICO
        break_end=work_schedule.break_end,      # ⚠️ INTERVALO ÚNICO
        occupied_ranges=occupied_ranges
    ):
        available_slots.append({...})
```

**Camada 5: Validação de Antecedência Mínima** (linhas 335-340)
```python
if target_date == date.today():
    available_slots = AvailabilityService._filter_by_min_advance(
        slots=available_slots,
        min_booking_minutes=salon.min_booking_minutes,
        target_date=target_date
    )
```

### Como Breaks São Obtidos Atualmente

**Fonte:** Campos do modelo `WorkSchedule`
- `work_schedule.break_start`: Time único do banco
- `work_schedule.break_end`: Time único do banco
- Passados diretamente para `is_slot_available()`

**Limitação:**
- Apenas 1 intervalo por dia por profissional
- Dados estáticos na tabela WorkSchedule
- Sem suporte para intervalos customizados

---

## 3. Pontos de Chamada (Call Sites)

### `is_slot_available()` - 3 Chamadas

**Arquivo:** `app/services/availability_service.py`

#### Chamada 1: Cálculo Principal de Disponibilidade (Linha 317)
```python
# Em _calculate_slots_for_professional()
if is_slot_available(
    slot_start=slot_start,
    slot_end=slot_end,
    break_start=work_schedule.break_start,
    break_end=work_schedule.break_end,
    occupied_ranges=occupied_ranges
):
```
**Impacto:** ALTO - Fluxo principal de cálculo de disponibilidade

#### Chamada 2: Validação de Slot (Linha 500)
```python
# Em check_slot_availability()
if is_slot_available(
    slot_start=appointment_time,
    slot_end=slot_end,
    break_start=work_schedule.break_start,
    break_end=work_schedule.break_end,
    occupied_ranges=occupied_ranges
):
    return True, None
```
**Impacto:** ALTO - Validação antes de criar agendamento

#### Chamada 3: Helper de Disponibilidade (Linha 615)
```python
# Em _is_professional_available()
if is_slot_available(
    slot_start=slot_start,
    slot_end=slot_end,
    break_start=work_schedule.break_start,
    break_end=work_schedule.break_end,
    occupied_ranges=occupied_ranges
):
    return True, None
```
**Impacto:** MÉDIO - Usado ao buscar qualquer profissional disponível

### Análise de Impacto

**Todas as chamadas:**
- Usam intervalo único do WorkSchedule
- Precisarão ser atualizadas para `break_ranges`
- Estão no mesmo arquivo (facilita refatoração)
- Seguem mesmo padrão (atualização sistemática)

---

## 4. Cobertura de Testes Existente

### Testes para `is_slot_available()`

**Status:** ❌ SEM TESTES UNITÁRIOS DIRETOS

A função é testada indiretamente via:
- `tests/integration/test_availability.py`
- `tests/integration/test_appointments.py`

### Testes para AvailabilityService

**Arquivo:** `tests/integration/test_availability.py`
**Total:** 22 testes de integração abrangentes

#### Grupo 1: Disponibilidade Básica (3 testes)
- `test_get_availability_without_specific_professional`
- `test_get_availability_with_specific_professional`
- `test_availability_slots_format_and_ordering`

#### Grupo 2: Tratamento de Breaks (3 testes)
- `test_availability_excludes_break_time` ⚠️ Testa intervalo ÚNICO
- `test_availability_professional_without_break_has_more_slots`
- `test_availability_break_divides_workday_correctly`

**OBSERVAÇÃO:** Estes testes validam comportamento de intervalo único que precisará ser expandido.

#### Grupo 3: Conflitos com Agendamentos (4 testes)
- `test_availability_excludes_confirmed_appointment_slot`
- `test_availability_excludes_completed_appointment_slot`
- `test_availability_includes_cancelled_appointment_slot`
- `test_availability_multiple_appointments_block_multiple_slots`

#### Grupo 4: Múltiplos Profissionais (3 testes)
- `test_availability_deduplicates_slots_with_multiple_professionals`
- `test_availability_shows_slot_when_one_professional_available`
- `test_availability_hides_slot_when_no_professional_available`

#### Grupo 5: Validações e Erros (4 testes)
- `test_availability_rejects_past_date`
- `test_availability_rejects_nonexistent_service`
- `test_availability_rejects_professional_not_providing_service`
- `test_availability_returns_empty_when_no_work_schedule`

#### Grupo 6: Tempo Mínimo de Antecedência (2 testes)
- `test_availability_respects_minimum_booking_time_for_today`
- `test_availability_shows_all_slots_for_future_dates`

#### Grupo 7: Casos Edge (3 testes)
- `test_availability_long_service_duration_vs_short_workday`
- `test_availability_last_slot_does_not_exceed_end_time`
- `test_availability_first_slot_starts_at_start_time`

### Testes de ProfessionalBreak (Fases 1-2)

**Arquivos Novos:**
- `tests/unit/test_professional_break_model.py` (10.591 bytes)
- `tests/unit/test_professional_break_schemas.py` (5.617 bytes)
- `tests/unit/test_professional_break_service_validations.py` (10.802 bytes)
- `tests/integration/test_professional_break_service.py`

**Status:** ✅ Cobertura extensiva para CRUD e validações de ProfessionalBreak

### Lacunas de Cobertura

**Faltam:**
- ❌ Testes unitários diretos para `is_slot_available()`
- ❌ Testes unitários para funções helper em time_slots.py
- ❌ Benchmarks de performance

---

## 5. Infraestrutura de Performance

### PerformanceMiddleware (Implementado)

**Arquivo:** `app/middleware/performance.py`

**Funcionalidades:**
- Mede tempo de resposta de todas requisições HTTP
- Loga requisições lentas (> 2s = WARNING, > 1s = INFO)
- Adiciona header `X-Process-Time` em todas respostas
- Ativo e monitorando todos endpoints

### Sistema de Cache (Implementado)

**Arquivo:** `app/core/cache.py`

**Características:**
- Cache in-memory com TTL
- Decorator `@cached` para fácil uso
- Geração de chaves com MD5
- Invalidação por prefixo

**Uso Atual em AvailabilityService:**
```python
@cached(ttl_seconds=300, key_prefix="availability")
def get_available_slots(...):
    # Cache de 5 minutos
```

### Monitoramento de Queries

**Status:** ❌ Sem contador explícito de queries

SQLAlchemy pode ser configurado para logging (echo=True), mas não há métricas automáticas.

### Infraestrutura de Testes de Performance

**Status:** ❌ NÃO ENCONTRADA

**Faltam:**
- Integração com pytest-benchmark
- Scripts de load testing (locust)
- Suite dedicada de performance
- Métricas baseline documentadas

---

## 6. Infraestrutura ProfessionalBreak (Fases 1-2)

### Modelo ProfessionalBreak

**Arquivo:** `app/models/professional_break.py`

**Características:**
- Dois tipos: `RECURRING` (semanal) e `PONCTUAL` (data específica)
- Constraints e índices completos
- Soft delete (flag is_active)
- Método helper: `applies_to_date(target_date: date) -> bool`

**Schema:**
```python
class ProfessionalBreak(Base):
    id: int
    professional_id: int  # FK → professionals.id
    break_type: BreakType  # RECURRING | PONCTUAL
    start_time: time
    end_time: time
    day_of_week: int | None  # 0-6 para RECURRING
    break_date: date | None  # Data específica para PONCTUAL
    is_active: bool
    reason: str | None
    created_at: datetime
    updated_at: datetime
```

### ProfessionalBreakService

**Arquivo:** `app/services/professional_break_service.py`

**Método-Chave para Fase 3:**
```python
@staticmethod
def get_active_breaks_for_date(
    db: Session,
    professional_id: int,
    target_date: date
) -> List[ProfessionalBreak]:
    """
    Retorna:
    1. Intervalos recorrentes do dia da semana
    2. Intervalos pontuais da data exata
    """
```

**Métodos de Validação:**
- `validate_no_overlap()` - Previne conflito entre breaks
- `validate_no_appointment_conflicts()` - Previne break sobre agendamento
- `validate_salon_permission()` - Valida permissões

### Status de Integração

✅ **Pronto para usar:**
- CRUD completo
- Validações implementadas
- Testes abrangentes
- Migration preparada
- Aguardando integração com AvailabilityService

---

## 7. Análise de Complexidade

### Complexidade Atual

**Cálculo de Disponibilidade:**
- Busca de WorkSchedule: O(1) - lookup indexado
- Busca de Appointments: O(n) onde n = agendamentos do dia
- Geração de slots: O(m) onde m = intervalos de 15min no dia
- Verificação por slot: O(1) atualmente

**Complexidade Total Atual:** O(m × n)

### Complexidade Pós-Fase 3

**Cálculo de Disponibilidade:**
- Busca de WorkSchedule: O(1)
- **Busca de ProfessionalBreaks: O(1)** - com cache
- Busca de Appointments: O(n)
- Geração de slots: O(m)
- **Verificação por slot: O(k)** onde k = número de breaks

**Complexidade Total Nova:** O(m × (n + k))

**Impacto:**
- Se k pequeno (< 5 breaks): impacto mínimo
- Cache em `get_active_breaks_for_date()` será crítico
- +1 query por profissional (mitigada por cache)

---

## 8. Arquivos Impactados na Fase 3

### Arquivos Core (Obrigatório Modificar)

1. **`app/utils/time_slots.py`**
   - Atualizar `is_slot_available()` signature
   - Adicionar suporte a `break_ranges: List[Tuple[time, time]]`
   - Manter backward compatibility

2. **`app/services/availability_service.py`**
   - Atualizar `_calculate_slots_for_professional()` (linha 317)
   - Atualizar `check_slot_availability()` (linha 500)
   - Atualizar `_is_professional_available()` (linha 615)
   - Importar ProfessionalBreakService

3. **`app/services/professional_break_service.py`**
   - Adicionar decorator de cache a `get_active_breaks_for_date()`
   - Implementar invalidação de cache

### Arquivos de Teste (Atualizar/Criar)

4. **`tests/unit/test_time_slots.py`** (CRIAR)
   - Testes unitários para `is_slot_available()` com múltiplos breaks

5. **`tests/integration/test_availability.py`** (ATUALIZAR)
   - Atualizar testes de break (Grupo 2)
   - Adicionar testes para múltiplos intervalos customizados

6. **`tests/performance/`** (CRIAR DIRETÓRIO)
   - Scripts de benchmark para performance

---

## 9. Riscos Identificados

### Risco 1: Performance Degradada
**Impacto:** ALTO
**Probabilidade:** MÉDIA
**Mitigação:**
- Estabelecer baseline antes de mudanças
- Cache agressivo em `get_active_breaks_for_date()`
- Monitoramento contínuo durante implementação

### Risco 2: Breaking Changes
**Impacto:** ALTO
**Probabilidade:** BAIXA
**Mitigação:**
- Backward compatibility na função modificada
- Feature flag para rollout gradual
- Testes extensivos de regressão

### Risco 3: Cache Stale
**Impacto:** MÉDIO
**Probabilidade:** MÉDIA
**Mitigação:**
- TTL curto (5 minutos)
- Invalidação agressiva em create/update/delete
- Monitoramento de cache hit rate

### Risco 4: Bugs em Produção
**Impacto:** ALTO
**Probabilidade:** BAIXA
**Mitigação:**
- Suite de testes abrangente
- Ambiente de staging para validação
- Plano de rollback documentado
- Feature flag para disable rápido

---

## 10. Recomendações para Próximas Fases

### Antes de Modificar Código (Fase 3)

**CRÍTICO:**
1. ✅ Criar testes unitários para `is_slot_available()` (safety net)
2. ✅ Estabelecer baseline de performance
3. ✅ Documentar métricas atuais

**IMPORTANTE:**
4. Preparar fixtures de teste com múltiplos breaks
5. Revisar plano de rollback
6. Configurar monitoramento adicional

### Durante Implementação (Fase 3)

1. Implementar backward compatibility PRIMEIRO
2. Adicionar cache incrementalmente
3. Validar performance a cada mudança
4. Executar testes de regressão frequentemente

### Após Implementação (Fase 3)

1. Comparar métricas com baseline
2. Validar cache hit rate > 70%
3. Executar smoke tests em staging
4. Documentar decisões técnicas

---

## 11. Conclusão

### Pontos Fortes da Base de Código

✅ **Arquitetura limpa** com separação clara de responsabilidades
✅ **Cobertura de testes** de integração abrangente (22 testes)
✅ **Infraestrutura de performance** operacional (middleware + cache)
✅ **ProfessionalBreak** completo e testado (Fases 1-2)

### Lacunas a Endereçar

❌ **Falta baseline de performance**
❌ **Falta testes unitários** para função core
❌ **Falta suite de performance tests**

### Prontidão para Fase 3

**STATUS:** ✅ PRONTO APÓS PREPARAÇÃO

**Tempo Estimado de Preparação:** 3 horas
- Performance baseline: 1h
- Testes unitários: 1h
- Preparação de dados de teste: 1h

**Tempo Estimado Fase 3:** 6-8 horas (conforme documento de tasks)

### Próximos Passos

1. ✅ Completar Tarefa 1.2 (setup de testes de performance)
2. ➡️ Proceder para Fase 3 (implementação)
3. ➡️ Fase 4 (migration de dados)
4. ➡️ Fase 5 (APIs e testes finais)

---

**Documento gerado automaticamente pela análise do código em 2025-11-16**
