# Análise de Riscos e Impactos
## Sistema de Intervalos Customizados

**Data:** 01/11/2025

---

## 📊 Resumo Executivo de Riscos

### Matriz de Riscos

| Categoria | Risco | Severidade | Probabilidade | Prioridade |
|-----------|-------|------------|---------------|------------|
| Performance | Cache invalidation durante migração | 🔴 Alta | 🟡 Média | 🔴 **CRÍTICA** |
| Funcional | Algoritmo de disponibilidade quebrar | 🔴 Alta | 🟢 Baixa | 🟡 **ALTA** |
| Dados | Perda de informações na migração | 🔴 Alta | 🟢 Baixa | 🟡 **ALTA** |
| Testes | Quebra massiva de testes (70+ casos) | 🟡 Média | 🔴 Alta | 🟡 **ALTA** |
| UX | Downtime durante deploy | 🟡 Média | 🟡 Média | 🟡 **MÉDIA** |
| Negócio | Agendamentos conflitantes pós-migration | 🔴 Alta | 🟢 Baixa | 🟡 **ALTA** |

---

## 🎯 Impactos por Área

### 1. Banco de Dados

#### 1.1 Novos Modelos Necessários

##### ProfessionalBreak (Tabela Principal)
```python
class ProfessionalBreak(Base):
    """Intervalo customizado do profissional"""
    id: int
    professional_id: int        # FK → professionals.id
    break_type: BreakType       # RECURRING | PONCTUAL
    start_time: time            # Hora de início
    end_time: time              # Hora de fim
    is_active: bool             # Ativo/Inativo
    reason: str | None          # Motivo (opcional)
    created_at: datetime
    updated_at: datetime

    # Polimorfismo para recorrente vs pontual
    # Opção 1: Joined Table Inheritance
    # Opção 2: Single Table Inheritance (escolhido)
```

##### RecurringBreak (Herança de ProfessionalBreak)
```python
class RecurringBreak(ProfessionalBreak):
    """Intervalo recorrente (padrão semanal)"""
    day_of_week: int           # 0-6 (segunda a domingo)

    # Constraint: break_type = 'RECURRING'
```

##### PonctualBreak (Herança de ProfessionalBreak)
```python
class PonctualBreak(ProfessionalBreak):
    """Intervalo pontual (data específica)"""
    break_date: date           # Data específica do bloqueio

    # Constraint: break_type = 'PONCTUAL'
```

**Alternativa de Design (a avaliar na Fase 1):**
```python
# Opção Simplificada: Tabela única sem herança
class ProfessionalBreak(Base):
    # ... campos comuns ...
    day_of_week: int | None    # NULL se pontual
    break_date: date | None    # NULL se recorrente

    # Constraint: (day_of_week NULL AND break_date NOT NULL) OR
    #             (day_of_week NOT NULL AND break_date NULL)
```

#### 1.2 Modificações em Modelos Existentes

##### Salon
```sql
-- Adicionar flag de permissão
ALTER TABLE salons
ADD COLUMN allow_custom_breaks BOOLEAN
DEFAULT FALSE
NOT NULL;

COMMENT ON COLUMN salons.allow_custom_breaks IS
'Se TRUE, profissionais podem criar intervalos customizados.
 Se FALSE, apenas admin/owner pode gerenciar horários (via WorkSchedule)';
```

**Impacto:**
- ✅ Baixo risco - apenas adiciona campo
- ⚠️ Requer migration
- ⚠️ Padrão FALSE para salões existentes

##### WorkSchedule (Deprecação Gradual)
```sql
-- Fase 4: Marcar campos como deprecated (não remover ainda)
COMMENT ON COLUMN work_schedules.break_start IS
'DEPRECATED: Usar ProfessionalBreak. Será removido em versão futura';

COMMENT ON COLUMN work_schedules.break_end IS
'DEPRECATED: Usar ProfessionalBreak. Será removido em versão futura';

-- Fase 4 (final): Remover completamente
ALTER TABLE work_schedules DROP COLUMN break_start;
ALTER TABLE work_schedules DROP COLUMN break_end;
DROP CONSTRAINT valid_break_hours;
```

**Impacto:**
- 🔴 **ALTO RISCO** - campos muito usados
- ⚠️ Requer período de transição (dual-write)
- ⚠️ Migration de dados obrigatória

#### 1.3 Constraints e Validações

```sql
-- ProfessionalBreak: end_time > start_time
ALTER TABLE professional_breaks
ADD CONSTRAINT valid_break_hours
CHECK (end_time > start_time);

-- RecurringBreak: day_of_week válido
ALTER TABLE professional_breaks
ADD CONSTRAINT valid_day_of_week
CHECK (
    (break_type != 'RECURRING') OR
    (day_of_week >= 0 AND day_of_week <= 6)
);

-- PonctualBreak: break_date no futuro ou presente
ALTER TABLE professional_breaks
ADD CONSTRAINT valid_break_date
CHECK (
    (break_type != 'PONCTUAL') OR
    (break_date >= CURRENT_DATE)
);

-- Não permitir sobreposição de intervalos
-- Implementar em nível de aplicação (complexo no SQL)
```

#### 1.4 Índices para Performance

```sql
-- Busca rápida de intervalos por profissional e data
CREATE INDEX idx_professional_breaks_lookup
ON professional_breaks(professional_id, is_active, break_type);

-- Busca de intervalos recorrentes por dia da semana
CREATE INDEX idx_recurring_breaks_day
ON professional_breaks(professional_id, day_of_week)
WHERE break_type = 'RECURRING' AND is_active = TRUE;

-- Busca de intervalos pontuais por data
CREATE INDEX idx_ponctual_breaks_date
ON professional_breaks(professional_id, break_date)
WHERE break_type = 'PONCTUAL' AND is_active = TRUE;
```

**Impacto Performance:**
- ✅ Queries eficientes para algoritmo de disponibilidade
- ⚠️ Espaço adicional em disco (~minimal)

---

### 2. Algoritmos de Agendamento

#### 2.1 AvailabilityService (CRÍTICO)

**Arquivo:** `app/services/availability_service.py`

##### Modificação na Camada 5 do Algoritmo

**ANTES (break fixo):**
```python
def _calculate_slots_for_professional(...):
    # ...
    for slot_start, slot_end in candidate_slots:
        if is_slot_available(
            slot_start, slot_end,
            break_start=work_schedule.break_start,  # ⚠️ Fixo
            break_end=work_schedule.break_end,      # ⚠️ Fixo
            occupied_ranges=occupied_ranges
        ):
            available_slots.append(...)
```

**DEPOIS (breaks customizados):**
```python
def _calculate_slots_for_professional(...):
    # NOVA: Buscar breaks do profissional para a data
    professional_breaks = get_active_breaks_for_date(
        db, professional.id, target_date
    )

    # Converter breaks para ranges
    break_ranges = [
        (b.start_time, b.end_time)
        for b in professional_breaks
    ]

    for slot_start, slot_end in candidate_slots:
        if is_slot_available_v2(              # ⚠️ Nova versão
            slot_start, slot_end,
            break_ranges=break_ranges,        # ✨ Lista de breaks
            occupied_ranges=occupied_ranges
        ):
            available_slots.append(...)
```

##### Nova Função Helper
```python
def get_active_breaks_for_date(
    db: Session,
    professional_id: int,
    target_date: date
) → List[ProfessionalBreak]:
    """
    Busca intervalos ativos para uma data específica.

    Considera:
    1. Intervalos recorrentes do dia da semana
    2. Intervalos pontuais da data exata
    """
    day_of_week = target_date.weekday()

    # Recorrentes do dia
    recurring = db.query(ProfessionalBreak).filter(
        ProfessionalBreak.professional_id == professional_id,
        ProfessionalBreak.break_type == BreakType.RECURRING,
        ProfessionalBreak.day_of_week == day_of_week,
        ProfessionalBreak.is_active == True
    ).all()

    # Pontuais da data
    ponctual = db.query(ProfessionalBreak).filter(
        ProfessionalBreak.professional_id == professional_id,
        ProfessionalBreak.break_type == BreakType.PONCTUAL,
        ProfessionalBreak.break_date == target_date,
        ProfessionalBreak.is_active == True
    ).all()

    return recurring + ponctual
```

**Impactos:**
- 🔴 **Mudança de assinatura** de função crítica
- 🔴 **Cache invalidation** - get_available_slots() tem cache de 5min
- 🟡 **+2 queries SQL** por chamada (recorrente + pontual)
- 🟢 Performance OK se bem indexado

**Mitigação:**
```python
# Adicionar cache nos breaks também
@cached(ttl_seconds=300, key_prefix="prof_breaks")
def get_active_breaks_for_date(...):
    # ...
```

#### 2.2 time_slots.py Utilities

**Arquivo:** `app/utils/time_slots.py`

##### Modificar is_slot_available()

**ANTES:**
```python
def is_slot_available(
    slot_start: time,
    slot_end: time,
    break_start: Optional[time],        # ⚠️ Único break
    break_end: Optional[time],          # ⚠️ Único break
    occupied_ranges: List[Tuple[time, time]]
) → bool:
    # Verificar conflito com break
    if break_start and break_end:
        if time_range_overlaps(slot_start, slot_end, break_start, break_end):
            return False
    # ...
```

**DEPOIS:**
```python
def is_slot_available(
    slot_start: time,
    slot_end: time,
    break_ranges: List[Tuple[time, time]],  # ✨ Lista de breaks
    occupied_ranges: List[Tuple[time, time]]
) → bool:
    # Verificar conflito com QUALQUER break
    for break_start, break_end in break_ranges:
        if time_range_overlaps(slot_start, slot_end, break_start, break_end):
            return False
    # ...
```

**Compatibilidade Backward (Fase 4):**
```python
# Manter assinatura antiga com deprecation warning
def is_slot_available(
    slot_start: time,
    slot_end: time,
    break_start: Optional[time] = None,    # DEPRECATED
    break_end: Optional[time] = None,      # DEPRECATED
    break_ranges: Optional[List[Tuple[time, time]]] = None,
    occupied_ranges: List[Tuple[time, time]] = []
) → bool:
    import warnings

    # Converter break antigo para novo formato
    if break_start and break_end:
        warnings.warn(
            "break_start/break_end deprecated. Use break_ranges",
            DeprecationWarning
        )
        if break_ranges is None:
            break_ranges = []
        break_ranges.append((break_start, break_end))

    # Nova lógica
    for b_start, b_end in (break_ranges or []):
        if time_range_overlaps(slot_start, slot_end, b_start, b_end):
            return False
    # ...
```

**Impactos:**
- 🟡 **Breaking change** na assinatura
- 🟡 Requer atualização em todos os pontos de chamada
- 🟢 Lógica interna similar (apenas itera lista)

---

### 3. Regras de Negócio

#### 3.1 Validação de Conflitos com Agendamentos

**Nova Regra:** Profissional não pode criar/alterar intervalo se houver agendamentos conflitantes.

```python
# Novo método em ProfessionalBreakService
def validate_no_appointment_conflicts(
    db: Session,
    professional_id: int,
    break_start: time,
    break_end: time,
    target_dates: List[date]  # Datas afetadas pelo break
) → Tuple[bool, List[Appointment]]:
    """
    Valida se não há agendamentos conflitantes.

    Returns:
        (is_valid, conflicting_appointments)
    """
    conflicts = []

    for target_date in target_dates:
        # Buscar agendamentos do profissional na data
        appointments = db.query(Appointment).filter(
            Appointment.professional_id == professional_id,
            Appointment.appointment_date == target_date,
            Appointment.status.in_([
                AppointmentStatus.CONFIRMED
            ])
        ).all()

        # Verificar sobreposição
        for appt in appointments:
            if time_range_overlaps(
                break_start, break_end,
                appt.appointment_time, appt.end_time
            ):
                conflicts.append(appt)

    return (len(conflicts) == 0, conflicts)
```

**Casos de Uso:**

##### Intervalo Recorrente
```python
# Profissional quer criar break todas segundas 12-13h
# Validar próximas 4 semanas (configurável)
next_mondays = get_next_occurrences(day_of_week=0, weeks=4)
is_valid, conflicts = validate_no_appointment_conflicts(
    db, prof_id, time(12,0), time(13,0), next_mondays
)

if not is_valid:
    raise ConflictException(
        f"Há {len(conflicts)} agendamentos conflitantes nas próximas 4 semanas"
    )
```

##### Intervalo Pontual
```python
# Profissional quer bloquear 15/11/2025 10-12h
is_valid, conflicts = validate_no_appointment_conflicts(
    db, prof_id, time(10,0), time(12,0), [date(2025,11,15)]
)

if not is_valid:
    raise ConflictException(
        f"Há {len(conflicts)} agendamentos neste horário. "
        f"Cancele-os antes de criar o bloqueio."
    )
```

**Impactos:**
- ✅ Nova validação - não quebra sistema existente
- 🟡 Pode gerar UX ruim se não comunicar bem ao usuário
- 🟡 Performance: query por data (indexada)

#### 3.2 Validação de Permissão do Salão

```python
def can_create_custom_break(
    db: Session,
    professional: Professional
) → Tuple[bool, Optional[str]]:
    """
    Verifica se profissional pode criar intervalos customizados.
    """
    salon = professional.salon

    # Verificar flag do salão
    if not salon.allow_custom_breaks:
        # OWNER sempre pode
        if professional.role == ProfessionalRole.OWNER:
            return True, None

        # ADMIN talvez (configurável)
        if professional.role == ProfessionalRole.ADMIN:
            return True, None

        # PROFESSIONAL não pode
        return False, "Salão não permite intervalos customizados"

    # Salão permite
    return True, None
```

**Impactos:**
- ✅ Nova validação - não quebra sistema
- 🟢 Lógica simples

#### 3.3 Validação de Sobreposição de Intervalos

```python
def validate_no_break_overlap(
    db: Session,
    professional_id: int,
    new_break_start: time,
    new_break_end: time,
    target_date_or_day: date | int,  # Data (pontual) ou dia semana (recorrente)
    exclude_break_id: Optional[int] = None  # Para updates
) → Tuple[bool, Optional[ProfessionalBreak]]:
    """
    Valida que novo intervalo não sobrepõe com existentes.
    """
    # Buscar intervalos existentes
    if isinstance(target_date_or_day, date):
        # Pontual: buscar outros pontuais da mesma data
        existing_breaks = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.professional_id == professional_id,
            ProfessionalBreak.break_type == BreakType.PONCTUAL,
            ProfessionalBreak.break_date == target_date_or_day,
            ProfessionalBreak.is_active == True,
            ProfessionalBreak.id != exclude_break_id  # Excluir self em updates
        ).all()
    else:
        # Recorrente: buscar outros recorrentes do mesmo dia semana
        existing_breaks = db.query(ProfessionalBreak).filter(
            ProfessionalBreak.professional_id == professional_id,
            ProfessionalBreak.break_type == BreakType.RECURRING,
            ProfessionalBreak.day_of_week == target_date_or_day,
            ProfessionalBreak.is_active == True,
            ProfessionalBreak.id != exclude_break_id
        ).all()

    # Verificar sobreposições
    for existing in existing_breaks:
        if time_range_overlaps(
            new_break_start, new_break_end,
            existing.start_time, existing.end_time
        ):
            return False, existing

    return True, None
```

**Casos Edge:**
- Intervalo pontual pode sobrepor recorrente? **SIM** - pontual tem precedência
- Múltiplos intervalos recorrentes no mesmo dia? **NÃO** - validar sobreposição
- Intervalo fora do expediente? **PERMITIR** - profissional pode bloquear além do expediente

**Impactos:**
- 🟡 Complexidade média
- 🟢 Queries eficientes (indexadas)

---

### 4. Impactos nos Testes

#### 4.1 Testes de WorkSchedule

**Arquivo:** `tests/integration/test_work_schedules.py` (892 linhas)

**Ocorrências de break_start/break_end:** 45

**Estratégia:**
1. **Fase 1-3:** Manter testes existentes funcionando (break_start/break_end ainda existe)
2. **Fase 4:** Dual-write - criar ProfessionalBreak automaticamente quando break_start/break_end setado
3. **Fase 4 (final):** Migrar testes para usar ProfessionalBreak

**Exemplo de Migração de Teste:**

**ANTES:**
```python
def test_create_work_schedule_with_break(db, professional):
    data = {
        "day_of_week": 0,
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "break_start": "12:00:00",  # ⚠️ Sistema antigo
        "break_end": "13:00:00",    # ⚠️ Sistema antigo
        "is_available": True
    }

    response = client.post(
        f"/api/v1/professionals/{professional.id}/work-schedules",
        json=data
    )

    assert response.status_code == 201
    assert response.json()["break_start"] == "12:00:00"
```

**DEPOIS:**
```python
def test_create_recurring_break(db, professional):
    # Criar work schedule SEM break
    work_schedule = create_work_schedule(professional, day=0, no_break=True)

    # Criar intervalo customizado recorrente
    data = {
        "break_type": "RECURRING",
        "day_of_week": 0,
        "start_time": "12:00:00",
        "end_time": "13:00:00",
        "is_active": True
    }

    response = client.post(
        f"/api/v1/professionals/{professional.id}/breaks",
        json=data
    )

    assert response.status_code == 201
    assert response.json()["break_type"] == "RECURRING"
    assert response.json()["start_time"] == "12:00:00"
```

**Quantidade de Testes a Migrar:**
- Testes de criação: ~10
- Testes de atualização: ~5
- Testes de validação: ~15
- Testes de bulk: ~5
- **TOTAL:** ~35 testes

#### 4.2 Testes de Availability

**Arquivo:** `tests/integration/test_availability.py` (1622 linhas)

**Ocorrências de break_start/break_end:** 15

**Casos Críticos:**
```python
def test_availability_excludes_break_time():
    """
    ANTES: Usa break_start/break_end do WorkSchedule
    DEPOIS: Cria ProfessionalBreak recorrente
    """
    # Setup
    create_recurring_break(professional, day=0, start=time(12,0), end=time(13,0))

    # Act
    response = get_availability(date=next_monday, service=service)

    # Assert
    slots = response.json()["available_slots"]
    noon_slots = [s for s in slots if time(12,0) <= parse_time(s["time"]) < time(13,0)]
    assert len(noon_slots) == 0, "Não deve ter slots durante break"
```

**Quantidade de Testes a Migrar:** ~8-10 testes

#### 4.3 Testes de Appointments

**Arquivo:** `tests/integration/test_appointments.py` (3668 linhas)

**Ocorrências de break_start/break_end:** 10

**Casos Críticos:**
```python
def test_cannot_book_during_break():
    """
    Valida que não é possível agendar durante intervalo.
    """
    # Setup: criar intervalo 12-13h
    create_recurring_break(professional, day=0, start=time(12,0), end=time(13,0))

    # Act: tentar agendar às 12h
    response = create_appointment(
        professional=professional,
        service=service,
        date=next_monday,
        time="12:00:00"
    )

    # Assert
    assert response.status_code == 400
    assert "horário não disponível" in response.json()["detail"]
```

**Quantidade de Testes a Migrar:** ~6-8 testes

#### 4.4 Novos Testes Necessários

##### test_professional_breaks.py (NOVO)
```python
# CRUD de intervalos
test_create_recurring_break()
test_create_ponctual_break()
test_update_break()
test_delete_break()
test_list_breaks()

# Validações
test_cannot_create_overlapping_breaks()
test_cannot_create_break_without_salon_permission()
test_cannot_modify_break_with_appointments()
test_ponctual_overrides_recurring()

# Edge cases
test_break_outside_work_schedule()  # Permitido
test_multiple_breaks_same_day()
test_break_on_unavailable_day()
```

**Estimativa:** ~30-40 novos testes

##### test_break_appointment_conflicts.py (NOVO)
```python
test_validate_break_conflicts_with_existing_appointment()
test_validate_recurring_break_future_weeks()
test_cancel_appointments_before_creating_break()
```

**Estimativa:** ~10-15 novos testes

**Resumo de Impacto em Testes:**
- Testes a migrar: ~50-60 (break_start/break_end → ProfessionalBreak)
- Testes novos: ~40-55
- Fixtures a criar: ~10-15 helpers
- **TOTAL de esforço:** ~100-130 alterações em testes

---

### 5. Performance e Otimização

#### 5.1 Consultas SQL Adicionais

**Query Atual (break fixo):**
```sql
-- 1 query: buscar WorkSchedule
SELECT * FROM work_schedules
WHERE professional_id = ? AND day_of_week = ?;
-- Break está embutido no resultado (break_start, break_end)
```

**Query Nova (breaks customizados):**
```sql
-- 1 query: buscar WorkSchedule
SELECT * FROM work_schedules
WHERE professional_id = ? AND day_of_week = ?;

-- 2 queries adicionais: buscar breaks
-- Query 1: Breaks recorrentes
SELECT * FROM professional_breaks
WHERE professional_id = ?
  AND break_type = 'RECURRING'
  AND day_of_week = ?
  AND is_active = TRUE;

-- Query 2: Breaks pontuais
SELECT * FROM professional_breaks
WHERE professional_id = ?
  AND break_type = 'PONCTUAL'
  AND break_date = ?
  AND is_active = TRUE;
```

**Impacto:**
- 🟡 **+2 queries** por cálculo de disponibilidade
- 🟡 **+2 queries** × N profissionais (se múltiplos)
- 🟢 Mitigado por índices e cache

**Otimização Possível:**
```sql
-- Query única com UNION
SELECT * FROM professional_breaks
WHERE professional_id = ?
  AND is_active = TRUE
  AND (
    (break_type = 'RECURRING' AND day_of_week = ?) OR
    (break_type = 'PONCTUAL' AND break_date = ?)
  );
```

#### 5.2 Cache Strategy

**Cache Atual:**
```python
@cached(ttl_seconds=300, key_prefix="availability")
def get_available_slots(...):
    # Cached por 5 minutos
```

**Problema:** Cache não considera mudanças em ProfessionalBreak

**Solução 1: Cache Invalidation**
```python
# Ao criar/atualizar/deletar ProfessionalBreak
def create_break(db, data):
    break_obj = ProfessionalBreak(...)
    db.add(break_obj)
    db.commit()

    # Invalidar cache de disponibilidade do profissional
    invalidate_availability_cache(
        professional_id=break_obj.professional_id
    )
```

**Solução 2: Cache Key mais específica**
```python
# Incluir hash dos breaks na cache key
def get_cache_key(...):
    breaks_hash = hash_professional_breaks(professional_id, target_date)
    return f"availability:{salon_id}:{service_id}:{date}:{breaks_hash}"
```

**Recomendação:** Solução 1 (invalidation) - mais simples

#### 5.3 Índices de Banco

**Índices Necessários (já mencionados):**
```sql
-- Performance crítica
CREATE INDEX idx_professional_breaks_lookup
ON professional_breaks(professional_id, is_active, break_type);

CREATE INDEX idx_recurring_breaks_day
ON professional_breaks(professional_id, day_of_week)
WHERE break_type = 'RECURRING' AND is_active = TRUE;

CREATE INDEX idx_ponctual_breaks_date
ON professional_breaks(professional_id, break_date)
WHERE break_type = 'PONCTUAL' AND is_active = TRUE;
```

**Impacto:**
- ✅ Queries O(log n) ao invés de O(n)
- ✅ Espaço: ~5-10MB para 10k breaks (estimado)

---

## 🎯 Plano de Mitigação de Riscos

### Risco 1: Cache Invalidation Durante Migração
**Severidade:** 🔴 Alta | **Probabilidade:** 🟡 Média

**Mitigação:**
1. Deploy em horário de baixo tráfego
2. Implementar circuit breaker:
   ```python
   def get_available_slots(...):
       try:
           return _get_available_slots_v2(...)  # Nova versão
       except Exception as e:
           logger.error(f"Fallback to v1: {e}")
           return _get_available_slots_v1(...)  # Versão antiga
   ```
3. Monitorar latência e error rate

### Risco 2: Algoritmo de Disponibilidade Quebrar
**Severidade:** 🔴 Alta | **Probabilidade:** 🟢 Baixa

**Mitigação:**
1. **Testes abrangentes** antes de deploy
2. **Feature flag** para rollback rápido:
   ```python
   if feature_flags.use_custom_breaks:
       breaks = get_professional_breaks(...)
   else:
       breaks = [(ws.break_start, ws.break_end)]  # Fallback
   ```
3. **Smoke tests** pós-deploy
4. **Rollback plan** documentado

### Risco 3: Perda de Dados na Migração
**Severidade:** 🔴 Alta | **Probabilidade:** 🟢 Baixa

**Mitigação:**
1. **Backup completo** antes da migration
2. **Migration reversível**:
   ```python
   def upgrade():
       # Migrar break_start/break_end → ProfessionalBreak
       # MAS NÃO DELETAR break_start/break_end ainda

   def downgrade():
       # Copiar ProfessionalBreak → break_start/break_end
       # Deletar ProfessionalBreak
   ```
3. **Dry-run** em ambiente de staging
4. **Validação pós-migração**:
   ```sql
   -- Verificar que todos breaks foram migrados
   SELECT COUNT(*) FROM work_schedules
   WHERE break_start IS NOT NULL
     AND NOT EXISTS (
       SELECT 1 FROM professional_breaks pb
       WHERE pb.professional_id = work_schedules.professional_id
         AND pb.break_type = 'RECURRING'
         AND pb.day_of_week = work_schedules.day_of_week
     );
   -- Resultado esperado: 0
   ```

### Risco 4: Quebra Massiva de Testes
**Severidade:** 🟡 Média | **Probabilidade:** 🔴 Alta

**Mitigação:**
1. **Não quebrar testes existentes** durante Fases 1-3
2. **Dual-write temporário**: WorkSchedule.break_start → ProfessionalBreak automático
3. **Migrar testes gradualmente** na Fase 4
4. **Manter 100% cobertura** em todas as fases

### Risco 5: Agendamentos Conflitantes Pós-Migration
**Severidade:** 🔴 Alta | **Probabilidade:** 🟢 Baixa

**Mitigação:**
1. **Validar inconsistências** antes da migration:
   ```sql
   -- Encontrar agendamentos durante break
   SELECT a.* FROM appointments a
   JOIN work_schedules ws ON ws.professional_id = a.professional_id
   WHERE a.appointment_date::time >= ws.break_start
     AND a.appointment_date::time < ws.break_end
     AND ws.day_of_week = EXTRACT(DOW FROM a.appointment_date);
   ```
2. **Corrigir antes de migrar** (cancelar ou mover)
3. **Adicionar constraint** no banco:
   ```sql
   -- Trigger para impedir agendamento durante break
   CREATE TRIGGER prevent_appointment_during_break ...
   ```

---

## 📈 Cronograma de Riscos por Fase

| Fase | Riscos Principais | Severidade |
|------|-------------------|------------|
| **Fase 1** | Modelagem incorreta de dados | 🟡 Média |
| **Fase 2** | Validações incompletas | 🟡 Média |
| **Fase 3** | Algoritmo quebrar, Performance | 🔴 Alta |
| **Fase 4** | Perda de dados, Downtime | 🔴 **CRÍTICA** |
| **Fase 5** | Testes falhando, APIs inconsistentes | 🟡 Média |

---

## ✅ Checklist de Go/No-Go para Cada Fase

### Fase 1: Estrutura de Dados
- [ ] Modelos SQLAlchemy criados e testados
- [ ] Migrations geradas e testadas em staging
- [ ] Schemas Pydantic validando corretamente
- [ ] Testes unitários de modelos 100% passando

### Fase 2: Lógica de Negócio
- [ ] CRUD de ProfessionalBreak funcionando
- [ ] Validações de conflito implementadas
- [ ] Validações de permissão implementadas
- [ ] Testes de integração 100% passando

### Fase 3: Algoritmos
- [ ] is_slot_available() modificado e testado
- [ ] AvailabilityService usando breaks customizados
- [ ] Performance igual ou melhor que sistema antigo
- [ ] Cache strategy validada

### Fase 4: Migration (GATE CRÍTICO)
- [ ] Backup de produção realizado
- [ ] Dry-run em staging SEM erros
- [ ] Migration reversível testada
- [ ] Validação de dados pós-migration OK
- [ ] Rollback plan documentado e testado

### Fase 5: APIs e Testes
- [ ] Endpoints de breaks funcionando
- [ ] 100% dos testes passando
- [ ] Documentação API atualizada
- [ ] E2E tests completos

---

**Última atualização:** 01/11/2025
**Próximo documento:** [Fase 1 - Estrutura de Dados](./fase1_estrutura_dados.md)
