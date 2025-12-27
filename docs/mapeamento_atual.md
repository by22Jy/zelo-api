# Mapeamento Completo do Sistema Atual
## Sistema de Agendamentos - Zelo API

**Data:** 01/11/2025

---

## 🏗️ Arquitetura do Sistema

### Tecnologias Utilizadas
- **Framework:** FastAPI 0.104.1
- **ORM:** SQLAlchemy 2.0.23
- **Database:** PostgreSQL (via psycopg2-binary)
- **Migrations:** Alembic 1.12.1
- **Validação:** Pydantic 2.5.0
- **Testes:** pytest

### Estrutura de Diretórios
```
zelo-api/
├── app/
│   ├── models/          # SQLAlchemy models
│   ├── schemas/         # Pydantic schemas
│   ├── services/        # Business logic
│   ├── api/v1/endpoints/ # API routes
│   ├── utils/           # Utilities
│   └── core/            # Core config, exceptions
├── alembic/versions/    # Database migrations
└── tests/
    ├── integration/     # Integration tests
    └── unit/            # Unit tests
```

---

## 💾 Banco de Dados Atual

### Modelo: `Salon` (salons)
**Arquivo:** `app/models/salon.py`

```python
class Salon(Base):
    id: int                          # PK
    name: str                        # Nome do salão
    slug: str                        # URL pública (unique)
    address: str | None              # Endereço
    phone: str                       # Telefone
    is_active: bool                  # Status
    allow_professional_selection: bool  # Cliente pode escolher profissional
    min_booking_minutes: int         # Antecedência mínima (padrão: 60min)
    max_booking_days: int            # Máximo de dias futuro (padrão: 60)
    created_at: datetime
    updated_at: datetime
```

**Relacionamentos:**
- `professionals: List[Professional]` (1:N)
- `services: List[Service]` (1:N)
- `customers: List[Customer]` (1:N)
- `appointments: List[Appointment]` (1:N)

**Observação Importante:**
⚠️ **NÃO há campo para permitir intervalos customizados** - será adicionado na Fase 1

---

### Modelo: `Professional` (professionals)
**Arquivo:** `app/models/professional.py`

```python
class Professional(Base):
    id: int                     # PK
    salon_id: int              # FK → salons.id
    email: str                 # Email (unique por salão)
    name: str                  # Nome completo
    password_hash: str         # Senha bcrypt
    role: ProfessionalRole     # OWNER | ADMIN | PROFESSIONAL
    is_active: bool
    created_at: datetime
    updated_at: datetime
```

**Relacionamentos:**
- `salon: Salon` (N:1)
- `work_schedules: List[WorkSchedule]` (1:N, cascade delete)
- `professional_services: List[ProfessionalService]` (1:N, cascade delete)
- `appointments: List[Appointment]` (1:N)

**Constraints:**
- `unique_email_per_salon` (email + salon_id)

---

### Modelo: `WorkSchedule` (work_schedules) ⚠️ CRÍTICO
**Arquivo:** `app/models/work_schedule.py`
**Migration:** `7cea083edd71_add_work_schedule_table.py`

```python
class WorkSchedule(Base):
    id: int                     # PK
    professional_id: int        # FK → professionals.id (CASCADE)
    day_of_week: int           # 0-6 (segunda a domingo)
    start_time: time           # Início do expediente
    end_time: time             # Fim do expediente
    break_start: time | None   # ⚠️ INTERVALO FIXO - será substituído
    break_end: time | None     # ⚠️ INTERVALO FIXO - será substituído
    is_available: bool         # Se trabalha neste dia
    created_at: datetime
    updated_at: datetime
```

**Relacionamentos:**
- `professional: Professional` (N:1)

**Constraints:**
- `unique_schedule_per_day` (professional_id + day_of_week)
- `valid_day_of_week` (0 ≤ day_of_week ≤ 6)
- `valid_work_hours` (end_time > start_time)
- `valid_break_hours` (ambos NULL OU ambos NOT NULL E break_end > break_start)

**⚠️ SISTEMA ATUAL DE INTERVALOS:**
- **Limitação:** Apenas 1 intervalo por dia
- **Tipo:** Fixo (sempre no mesmo horário)
- **Recorrência:** Semanal (repete toda semana no mesmo dia)

---

### Modelo: `Appointment` (appointments)
**Arquivo:** `app/models/appointment.py`

```python
class Appointment(Base):
    id: int                          # PK
    salon_id: int                   # FK → salons.id
    customer_id: int                # FK → customers.id
    service_id: int                 # FK → services.id
    professional_id: int | None     # FK → professionals.id (NULL = auto)
    appointment_date: date          # Data do agendamento
    appointment_time: time          # Horário início
    end_time: time                  # Horário fim (calculado)
    duration_minutes: int           # Duração (snapshot)
    price: Decimal                  # Preço (snapshot)
    status: AppointmentStatus       # CONFIRMED | CANCELLED | COMPLETED | NO_SHOW
    notes: str | None

    # Campos de cancelamento
    cancellation_reason: str | None
    cancelled_at: datetime | None
    cancelled_by_professional_id: int | None

    # Campos de check-in
    checked_in_at: datetime | None
    checked_in_by_professional_id: int | None

    # Campos de no-show
    no_show_registered_at: datetime | None
    no_show_registered_by_professional_id: int | None

    created_at: datetime
    updated_at: datetime
```

**Índices Compostos:**
- `ix_appointments_date_time` (appointment_date, appointment_time)
- `ix_appointments_professional_date` (professional_id, appointment_date)
- `ix_appointments_salon_date` (salon_id, appointment_date)

---

## 🔧 Services (Lógica de Negócio)

### 1. `WorkScheduleService` ⚠️ SERÁ MODIFICADO
**Arquivo:** `app/services/work_schedule_service.py` (493 linhas)

**Métodos Principais:**
```python
# CRUD básico
create_schedule(db, professional_id, data) → WorkSchedule
create_bulk_schedules(db, professional_id, data) → List[WorkSchedule]
get_schedule_by_id(db, schedule_id) → WorkSchedule | None
get_schedules_by_professional(db, professional_id) → List[WorkSchedule]
get_schedule_by_day(db, professional_id, day_of_week) → WorkSchedule | None
update_schedule(db, schedule_id, data, professional_id) → WorkSchedule
delete_schedule(db, schedule_id, professional_id) → bool
delete_all_schedules(db, professional_id) → int

# Utilitários
has_break(schedule) → bool                        # ⚠️ Verifica intervalo fixo
is_time_available(schedule, check_time) → bool   # ⚠️ Considera break fixo
get_total_work_minutes(schedule) → int
get_available_time_slots(schedule, slot_duration) → List[time]
format_schedule_summary(schedule) → str
```

**⚠️ Impacto:**
- Métodos que checam `break_start/break_end` precisarão consultar `ProfessionalBreak`
- Lógica de `is_time_available()` será modificada

---

### 2. `AvailabilityService` ⚠️ CRÍTICO - SERÁ MODIFICADO
**Arquivo:** `app/services/availability_service.py` (624 linhas)

**Algoritmo em 6 Camadas:**

#### Método Principal (CACHED 5min):
```python
@cached(ttl_seconds=300, key_prefix="availability")
def get_available_slots(
    db: Session,
    salon_id: int,
    service_id: int,
    target_date: date,
    professional_id: Optional[int] = None,
    interval_minutes: int = 15
) → AvailabilityResponse
```

**Fluxo Completo:**
1. **Camada 1:** Determinar profissionais elegíveis
   - `_get_specific_professional()` - Profissional escolhido
   - `_get_professionals_for_service()` - Todos que prestam o serviço

2. **Camada 2-6:** Para cada profissional:
   - `_calculate_slots_for_professional()`

**Subcamadas do cálculo:**
```python
def _calculate_slots_for_professional(...) → List[Dict]:
    # Camada 2: Buscar WorkSchedule do dia
    work_schedule = db.query(WorkSchedule).filter(
        day_of_week == target_date.weekday()
    ).first()

    # Camada 3: Gerar slots base
    candidate_slots = get_time_slots_between(
        start_time, end_time, duration, interval
    )

    # Camada 4: Buscar agendamentos existentes
    existing_appointments = db.query(Appointment).filter(
        professional_id, appointment_date, status=CONFIRMED/COMPLETED
    ).all()
    occupied_ranges = [(appt.time, appt.end_time) ...]

    # Camada 5: Filtrar slots disponíveis
    for slot_start, slot_end in candidate_slots:
        if is_slot_available(                    # ⚠️ FUNÇÃO CRÍTICA
            slot_start, slot_end,
            break_start,                          # ⚠️ Intervalo fixo
            break_end,                            # ⚠️ Intervalo fixo
            occupied_ranges
        ):
            available_slots.append(...)

    # Camada 6: Validar antecedência mínima
    if target_date == today:
        filter_by_min_advance(slots, min_booking_minutes)
```

**Outros Métodos:**
```python
check_slot_availability(...) → Tuple[bool, str]      # Valida slot específico
find_available_professional(...) → Professional | None
_is_professional_available(...) → Tuple[bool, str]
_filter_by_min_advance(...) → List[Dict]
_deduplicate_slots(...) → List[Dict]
```

**⚠️ IMPACTO CRÍTICO:**
- `break_start/break_end` hardcoded em múltiplos lugares
- Cache de 5 minutos precisa ser invalidado durante migração
- Função `is_slot_available()` é core do algoritmo

---

### 3. `AppointmentService`
**Arquivo:** `app/services/appointment_service.py` (1063 linhas)

**Métodos que interagem com disponibilidade:**
```python
create_appointment(db, data) → Appointment
    ↓ chama
    AvailabilityService.check_slot_availability()  # ⚠️ Usa break fixo

validate_appointment_time(...)
    ↓ chama
    AvailabilityService.find_available_professional()  # ⚠️ Usa break fixo
```

**⚠️ Impacto:** Indireto - depende do AvailabilityService

---

## 🛠️ Utilities

### `time_slots.py` ⚠️ SERÁ MODIFICADO
**Arquivo:** `app/utils/time_slots.py` (429 linhas)

**Função Crítica:**
```python
def is_slot_available(
    slot_start: time,
    slot_end: time,
    break_start: Optional[time],        # ⚠️ Intervalo fixo
    break_end: Optional[time],          # ⚠️ Intervalo fixo
    occupied_ranges: List[Tuple[time, time]]
) → bool:
    # Verificar conflito com break
    if break_start and break_end:
        if time_range_overlaps(slot_start, slot_end, break_start, break_end):
            return False  # ⚠️ Lógica a ser modificada

    # Verificar conflitos com agendamentos
    for occupied_start, occupied_end in occupied_ranges:
        if time_range_overlaps(slot_start, slot_end, occupied_start, occupied_end):
            return False

    return True
```

**Outras Funções Úteis:**
```python
time_range_overlaps(start1, end1, start2, end2) → bool
get_time_slots_between(...) → List[Tuple[time, time]]
add_minutes_to_time(base_time, minutes) → time
calculate_duration_minutes(start_time, end_time) → int
is_time_in_range(check_time, start, end) → bool
```

**⚠️ Modificação Necessária:**
- `is_slot_available()` precisa aceitar `List[ProfessionalBreak]` ao invés de break_start/end

---

## 📡 APIs e Endpoints

### 1. Work Schedules
**Arquivo:** `app/api/v1/endpoints/work_schedules.py` (14691 linhas)

**Endpoints:**
```python
POST   /api/v1/professionals/{id}/work-schedules       # Criar horário
POST   /api/v1/professionals/{id}/work-schedules/bulk  # Criar múltiplos
GET    /api/v1/professionals/{id}/work-schedules       # Listar todos
GET    /api/v1/work-schedules/{id}                     # Buscar por ID
PUT    /api/v1/work-schedules/{id}                     # Atualizar
DELETE /api/v1/work-schedules/{id}                     # Deletar
DELETE /api/v1/professionals/{id}/work-schedules       # Deletar todos
```

**⚠️ Impacto:** Nenhum direto - endpoints continuam funcionando

---

### 2. Appointments
**Arquivo:** `app/api/v1/endpoints/appointments.py`

**Endpoints que usam disponibilidade:**
```python
POST   /api/v1/appointments          # ⚠️ Valida com AvailabilityService
PUT    /api/v1/appointments/{id}     # ⚠️ Pode validar disponibilidade
```

---

### 3. Public Booking
**Arquivo:** `app/api/v1/endpoints/public_booking.py`

**Endpoints públicos (cliente):**
```python
GET    /api/v1/public/{slug}/availability  # ⚠️ Usa AvailabilityService.get_available_slots()
POST   /api/v1/public/{slug}/book          # ⚠️ Valida disponibilidade
```

**⚠️ IMPACTO CRÍTICO:** Endpoint mais usado por clientes finais

---

## 🧪 Testes Existentes

### Resumo Quantitativo
```
tests/integration/test_work_schedules.py    →  892 linhas
tests/integration/test_availability.py      → 1622 linhas
tests/integration/test_appointments.py      → 3668 linhas
                                        TOTAL: 6182 linhas
```

### Ocorrências de `break_start` / `break_end`
**Total:** ~70 ocorrências nos testes

**Distribuição:**
- `test_work_schedules.py`: 45 ocorrências
- `test_availability.py`: 15 ocorrências
- `test_appointments.py`: 10 ocorrências

### Cenários Testados (break-related)

#### test_work_schedules.py
```python
# Testes de criação com intervalo
test_create_work_schedule_success()
test_create_work_schedule_without_break()
test_create_bulk_schedules()

# Testes de validação
test_work_schedule_break_validation()        # break_end > break_start
test_work_schedule_break_boundaries()        # break dentro do expediente
test_work_schedule_partial_break()           # ambos ou nenhum

# Testes de atualização
test_update_work_schedule_break()
```

#### test_availability.py
```python
# Testes de disponibilidade com break
test_availability_excludes_break_time()      # ⚠️ CRÍTICO
test_availability_multiple_professionals_with_breaks()
test_availability_before_and_after_break()
```

#### test_appointments.py
```python
# Testes de agendamento considerando break
test_cannot_book_during_break()              # ⚠️ CRÍTICO
test_service_duration_conflicts_with_break()
```

**⚠️ IMPACTO NOS TESTES:**
- Todos os testes que criam `work_schedule_data` com break_start/break_end
- Fixtures que criam WorkSchedule com intervalos
- Assertions que verificam exclusão de horários durante break

---

## 📊 Schemas Pydantic

### WorkScheduleBase
**Arquivo:** `app/schemas/work_schedule.py`

```python
class WorkScheduleBase(BaseModel):
    day_of_week: int                    # 0-6
    start_time: time
    end_time: time
    break_start: Optional[time] = None  # ⚠️ Será removido/deprecado
    break_end: Optional[time] = None    # ⚠️ Será removido/deprecado
    is_available: bool = True

    @field_validator('break_end')
    def validate_break_times(...):      # ⚠️ Validação será modificada
        # Ambos ou nenhum
        # break_end > break_start
        # Break dentro do expediente
```

**Schemas derivados:**
- `WorkScheduleCreate` - Criação
- `WorkScheduleUpdate` - Atualização
- `WorkScheduleResponse` - Resposta API
- `WorkScheduleSimple` - Versão simplificada
- `WorkScheduleBulkCreate` - Criação em lote

**⚠️ Impacto:**
- Manter schemas antigos para compatibilidade durante Fase 4
- Criar novos schemas para ProfessionalBreak

---

## 🗄️ Migrations Relevantes

### Migration: work_schedules
**Arquivo:** `alembic/versions/7cea083edd71_add_work_schedule_table.py`

```python
def upgrade():
    op.create_table('work_schedules',
        sa.Column('break_start', sa.Time(), nullable=True),  # ⚠️ Será migrado
        sa.Column('break_end', sa.Time(), nullable=True),    # ⚠️ Será migrado

        # Constraint que será removida
        sa.CheckConstraint(
            '(break_start IS NULL AND break_end IS NULL) OR '
            '(break_start IS NOT NULL AND break_end IS NOT NULL '
            'AND break_end > break_start)',
            name='valid_break_hours'
        ),
    )
```

**⚠️ Impacto na Fase 4:**
- Criar migration para adicionar ProfessionalBreak
- Criar migration de dados (break → ProfessionalBreak)
- Criar migration para remover break_start/break_end (após período de transição)

---

## 🔑 Pontos Críticos Identificados

### 🔴 Alta Criticidade
1. **AvailabilityService.get_available_slots()**
   - Cached por 5 minutos
   - Endpoint público mais usado
   - Algoritmo complexo em 6 camadas

2. **is_slot_available() em time_slots.py**
   - Função core do sistema
   - Usada em múltiplos lugares
   - Lógica de conflito hardcoded

3. **Testes de integração**
   - 6182 linhas dependem do sistema atual
   - 70+ ocorrências de break_start/break_end
   - Fixtures compartilhadas

### 🟡 Média Criticidade
1. **WorkScheduleService**
   - Métodos que checam break
   - Lógica de validação

2. **Schemas Pydantic**
   - Validações de break
   - Compatibilidade backward

3. **Migration de dados**
   - Converter break_start/break_end existentes
   - Manter integridade

### 🟢 Baixa Criticidade
1. **Endpoints de work_schedules**
   - Bem isolados
   - Fácil adicionar novos endpoints

2. **Modelos SQLAlchemy**
   - Adicionar novos modelos é seguro

---

## 📈 Dependências Entre Componentes

```
┌─────────────┐
│   Salon     │
│ (add flag)  │
└──────┬──────┘
       │
       ↓
┌─────────────────┐
│  Professional   │
└──────┬──────────┘
       │
       ├──→ WorkSchedule (break_start/break_end) ⚠️ DEPRECATED
       │
       └──→ ProfessionalBreak (new) ✨
              ├─→ RecurringBreak (pattern)
              └─→ PontuallBreak (specific dates)
                     ↓
              ┌──────────────────┐
              │ AvailabilityService │
              │  (usa breaks)      │
              └────────┬───────────┘
                       ↓
              ┌─────────────────┐
              │ AppointmentService│
              └─────────────────┘
```

---

**Última atualização:** 01/11/2025
**Próximo documento:** [Análise de Riscos e Impactos](./analise_riscos.md)
