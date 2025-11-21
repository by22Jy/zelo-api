# Arquitetura do Sistema Atual - Zelo API
## Sistema de Agendamentos com Professional Breaks

**Última Atualização:** 2025-11-21 (Pós-Fase 5)
**Versão:** 2.0 - Sistema com Professional Breaks implementado

---

## 📋 Índice

1. [Visão Geral](#visão-geral)
2. [Arquitetura do Sistema](#arquitetura-do-sistema)
3. [Modelos de Banco de Dados](#modelos-de-banco-de-dados)
4. [Serviços (Business Logic)](#serviços-business-logic)
5. [Endpoints da API](#endpoints-da-api)
6. [Fluxo de Disponibilidade](#fluxo-de-disponibilidade)
7. [Sistema de Cache](#sistema-de-cache)
8. [Testes](#testes)
9. [Referências](#referências)

---

## Visão Geral

### Stack Tecnológica

| Componente | Tecnologia | Versão |
|------------|------------|--------|
| Framework | FastAPI | 0.104.1 |
| ORM | SQLAlchemy | 2.0.23 |
| Database | PostgreSQL | 15+ |
| Migrations | Alembic | 1.12.1 |
| Validação | Pydantic | 2.5.0 |
| Testes | pytest | Latest |
| Cache | Em memória (TTL) | Custom |

### Estrutura de Diretórios

```
zelo-api/
├── app/
│   ├── models/              # SQLAlchemy models
│   │   ├── salon.py
│   │   ├── professional.py
│   │   ├── work_schedule.py
│   │   ├── professional_break.py  # ✨ Novo
│   │   └── appointment.py
│   ├── schemas/             # Pydantic schemas
│   │   ├── professional_break.py  # ✨ Novo
│   │   └── work_schedule.py       # ✅ Simplificado
│   ├── services/            # Business logic
│   │   ├── professional_break_service.py  # ✨ Novo
│   │   ├── availability_service.py        # ✅ Atualizado
│   │   └── work_schedule_service.py       # ✅ Simplificado
│   ├── api/v1/endpoints/    # API routes
│   │   ├── professional_breaks.py  # ✨ Novo
│   │   └── work_schedules.py
│   └── utils/
│       └── time_slots.py    # ✅ Atualizado
├── alembic/versions/
│   └── 9e54d6763d01_remove_break_start_break_end.py  # ✨ Novo
├── tests/
│   ├── unit/
│   │   ├── test_professional_break_model.py    # ✨ Novo
│   │   ├── test_professional_break_schemas.py  # ✨ Novo
│   │   └── test_professional_break_service.py  # ✨ Novo
│   ├── integration/
│   │   ├── test_professional_breaks.py         # ✨ Novo
│   │   ├── test_professional_break_service.py  # ✨ Novo
│   │   ├── test_availability.py                # ✅ Atualizado
│   │   └── test_appointments.py                # ✅ Atualizado
│   └── e2e/
│       └── test_professional_breaks_e2e.py     # ✨ Novo
└── docs/
    ├── professional_breaks_guide.md            # ✨ Novo
    └── api_examples/professional_breaks.md     # ✨ Novo
```

---

## Modelos de Banco de Dados

### 1. Salon (salons)

**Arquivo:** `app/models/salon.py`

```python
class Salon(Base):
    __tablename__ = "salons"

    id: int                                     # PK
    name: str                                   # Nome do salão
    slug: str                                   # URL pública (unique)
    address: str | None
    phone: str
    is_active: bool
    allow_professional_selection: bool          # Cliente escolhe profissional
    allow_custom_breaks: bool = True            # ✨ Novo - Permite breaks customizados
    min_booking_minutes: int = 60               # Antecedência mínima
    max_booking_days: int = 60                  # Dias futuros permitidos
    created_at: datetime
    updated_at: datetime
```

**Relacionamentos:**
- `professionals: List[Professional]` (1:N)
- `services: List[Service]` (1:N)
- `appointments: List[Appointment]` (1:N)

**Novo Campo:**
- ✨ `allow_custom_breaks` - Controla se profissionais podem criar intervalos customizados

---

### 2. Professional (professionals)

**Arquivo:** `app/models/professional.py`

```python
class Professional(Base):
    __tablename__ = "professionals"

    id: int                     # PK
    salon_id: int              # FK → salons.id
    email: str                 # Email (unique por salão)
    name: str
    password_hash: str
    role: ProfessionalRole     # OWNER | MANAGER | PROFESSIONAL
    is_active: bool
    created_at: datetime
    updated_at: datetime
```

**Relacionamentos:**
- `salon: Salon` (N:1)
- `work_schedules: List[WorkSchedule]` (1:N)
- `professional_breaks: List[ProfessionalBreak]` (1:N) # ✨ Novo
- `appointments: List[Appointment]` (1:N)

---

### 3. WorkSchedule (work_schedules) - ✅ Simplificado

**Arquivo:** `app/models/work_schedule.py`
**Migration:** `9e54d6763d01_remove_break_start_break_end.py`

```python
class WorkSchedule(Base):
    __tablename__ = "work_schedules"

    id: int                     # PK
    professional_id: int        # FK → professionals.id (CASCADE)
    day_of_week: int           # 0-6 (segunda a domingo)
    start_time: time           # Início do expediente
    end_time: time             # Fim do expediente
    is_available: bool         # Se trabalha neste dia
    created_at: datetime
    updated_at: datetime

    # ❌ REMOVIDO: break_start (Fase 5.8)
    # ❌ REMOVIDO: break_end (Fase 5.8)
```

**Relacionamentos:**
- `professional: Professional` (N:1)

**Constraints:**
- `unique_schedule_per_day` (professional_id + day_of_week)
- `valid_day_of_week` (0 ≤ day_of_week ≤ 6)
- `valid_work_hours` (end_time > start_time)
- ❌ **REMOVIDO:** `valid_break_hours` (Fase 5.8)

**Mudanças:**
- ✅ **Simplificação:** Apenas horários de trabalho (start/end)
- ✅ **Responsabilidade única:** Expediente do profissional
- ✅ **Intervalos:** Gerenciados pelo modelo `ProfessionalBreak`

---

### 4. ProfessionalBreak (professional_breaks) - ✨ Novo

**Arquivo:** `app/models/professional_break.py`
**Migration:** `9c8f4e3a2b15_create_professional_breaks.py`

```python
class ProfessionalBreak(Base):
    __tablename__ = "professional_breaks"

    id: int                          # PK
    professional_id: int             # FK → professionals.id (CASCADE)
    break_type: BreakType            # RECURRING | PONCTUAL

    # Campos para RECURRING
    day_of_week: int | None          # 0-6 (NULL se PONCTUAL)

    # Campos para PONCTUAL
    break_date: date | None          # Data específica (NULL se RECURRING)

    # Campos comuns
    start_time: time                 # Horário início
    end_time: time                   # Horário fim
    reason: str | None               # Motivo (opcional)
    is_active: bool = True           # Status

    created_at: datetime
    updated_at: datetime
```

**Enum:**
```python
class BreakType(str, Enum):
    RECURRING = "RECURRING"  # Repete semanalmente
    PONCTUAL = "PONCTUAL"    # Data específica única
```

**Relacionamentos:**
- `professional: Professional` (N:1)

**Constraints:**
- `valid_break_type` - Validação de tipo
- `valid_recurring_data` - day_of_week obrigatório para RECURRING
- `valid_ponctual_data` - break_date obrigatório para PONCTUAL
- `valid_break_hours` - end_time > start_time

**Índices:**
- `ix_professional_breaks_professional_id` - Queries por profissional
- `ix_professional_breaks_break_date` - Queries por data (pontuais)
- Composite: `(professional_id, day_of_week, is_active)` - Recorrentes ativos

**Características:**
- ✅ **Múltiplos breaks:** Profissional pode ter vários por dia
- ✅ **Flexibilidade:** Recorrentes (semanais) ou pontuais (data única)
- ✅ **Soft delete:** is_active=false ao invés de deletar
- ✅ **Auditoria:** Mantém histórico completo

---

### 5. Appointment (appointments)

**Arquivo:** `app/models/appointment.py`

```python
class Appointment(Base):
    __tablename__ = "appointments"

    id: int
    salon_id: int
    customer_id: int
    service_id: int
    professional_id: int | None
    appointment_date: date
    appointment_time: time
    end_time: time
    duration_minutes: int
    price: Decimal
    status: AppointmentStatus    # CONFIRMED | CANCELLED | COMPLETED | NO_SHOW
    notes: str | None

    # Campos de controle
    cancellation_reason: str | None
    cancelled_at: datetime | None
    checked_in_at: datetime | None
    no_show_registered_at: datetime | None

    created_at: datetime
    updated_at: datetime
```

**Índices Compostos:**
- `ix_appointments_date_time` (appointment_date, appointment_time)
- `ix_appointments_professional_date` (professional_id, appointment_date)
- `ix_appointments_salon_date` (salon_id, appointment_date)

---

## Serviços (Business Logic)

### 1. ProfessionalBreakService - ✨ Novo

**Arquivo:** `app/services/professional_break_service.py` (819 linhas)

**Métodos Principais:**

```python
# CRUD
create_recurring_break(db, professional_id, data) → ProfessionalBreak
create_ponctual_break(db, professional_id, data) → ProfessionalBreak
list_breaks(db, professional_id, include_inactive) → List[ProfessionalBreak]
get_break_by_id(db, break_id) → ProfessionalBreak | None
update_break(db, break_id, professional_id, data) → ProfessionalBreak
delete_break(db, break_id, professional_id) → None  # Soft delete

# Validações
validate_salon_permission(db, professional_id) → None  # Raises 403
validate_no_overlapping_breaks(db, professional_id, ...) → None  # Raises 409
validate_no_conflicting_appointments(db, professional_id, ...) → None  # Raises 409

# Utilitários
get_active_breaks_for_date(db, professional_id, date) → List[ProfessionalBreak]
get_recurring_breaks_for_day(db, professional_id, day_of_week) → List[ProfessionalBreak]
get_affected_dates(break: ProfessionalBreak, days_ahead) → List[date]
```

**Lógica de Permissões:**

| Papel | Pode Criar? | Condição |
|-------|-------------|----------|
| OWNER | ✅ Sempre | Independente de `allow_custom_breaks` |
| MANAGER | ✅ Sempre | Independente de `allow_custom_breaks` |
| PROFESSIONAL | 🔐 Condicional | Apenas se `allow_custom_breaks=true` |

**Validações Críticas:**

1. **Permissão do salão:**
   ```python
   if salon.allow_custom_breaks == False and role == PROFESSIONAL:
       raise PermissionDeniedException()
   ```

2. **Overlapping breaks:**
   ```python
   # Verifica conflito com outros breaks do mesmo profissional
   if time_range_overlaps(new_break, existing_break):
       raise ConflictException("Já existe intervalo nesse horário")
   ```

3. **Conflito com agendamentos:**
   ```python
   # Verifica agendamentos confirmados
   if appointment_conflicts_with_break(appointment, new_break):
       raise ConflictException("Já existe agendamento nesse horário")
   ```

**Cache:**
- TTL: 300s (5 minutos)
- Invalidação: Ao criar/atualizar/deletar breaks
- Key prefix: `professional_breaks:{professional_id}`

**Cobertura de Testes:** 98%

---

### 2. AvailabilityService - ✅ Atualizado

**Arquivo:** `app/services/availability_service.py` (880 linhas)

**Método Principal:**

```python
@cached(ttl_seconds=300, key_prefix="availability")
def get_available_slots(
    db: Session,
    salon_id: int,
    service_id: int,
    target_date: date,
    professional_id: Optional[int] = None,
    interval_minutes: int = 15
) -> AvailabilityResponse
```

**Algoritmo Atualizado (7 Camadas):**

```
1. Determinar profissionais elegíveis
   ├─→ Profissional específico (se fornecido)
   └─→ Todos que prestam o serviço

2. Para cada profissional:
   ├─→ Buscar WorkSchedule do dia
   │
   ├─→ Buscar ProfessionalBreaks ativos  ✨ NOVO
   │   ├─→ Recorrentes: day_of_week = target_date.weekday()
   │   └─→ Pontuais: break_date = target_date
   │
   ├─→ Gerar slots candidatos (intervalo de 15min)
   │
   ├─→ Buscar agendamentos existentes (CONFIRMED/COMPLETED)
   │
   ├─→ Filtrar slots disponíveis
   │   ├─→ Não conflita com breaks ✅ Atualizado
   │   ├─→ Não conflita com agendamentos
   │   └─→ Cabe serviço completo
   │
   └─→ Validar antecedência mínima (se hoje)
```

**Mudanças Principais:**

```python
# ANTES (Fase 4)
break_start = work_schedule.break_start
break_end = work_schedule.break_end

# DEPOIS (Fase 5)
professional_breaks = ProfessionalBreakService.get_active_breaks_for_date(
    db, professional_id, target_date
)

# Aplicar todos os breaks
for pb_break in professional_breaks:
    if slot_conflicts_with_break(slot, pb_break):
        continue  # Pula slot
```

**Integração com ProfessionalBreak:**
- ✅ Busca breaks recorrentes (day_of_week)
- ✅ Busca breaks pontuais (break_date)
- ✅ Considera apenas breaks ativos (is_active=true)
- ✅ Cache invalidado ao modificar breaks

**Performance:**
- Tempo médio: ~2ms
- Cache hit rate: ~90%
- Queries: 1-2 por request

---

### 3. WorkScheduleService - ✅ Simplificado

**Arquivo:** `app/services/work_schedule_service.py` (511 linhas)

**Redução:** 1139 → 511 linhas (**-55%**)

**Métodos Mantidos:**

```python
# CRUD básico
create_schedule(db, professional_id, data) → WorkSchedule
create_bulk_schedules(db, professional_id, data) → List[WorkSchedule]
get_schedule_by_id(db, schedule_id) → WorkSchedule | None
get_schedules_by_professional(db, professional_id) → List[WorkSchedule]
update_schedule(db, schedule_id, data) → WorkSchedule
delete_schedule(db, schedule_id) → bool

# Utilitários (simplificados)
get_total_work_minutes(schedule) → int
format_schedule_summary(schedule) → str
```

**Métodos Removidos:**
- ❌ `has_break()` - Não mais necessário
- ❌ Validações de break_start/break_end
- ❌ Lógica de dual-write (Fase 4, deprecada)

**Responsabilidade Atual:**
- ✅ Gerenciar apenas horários de trabalho (start/end)
- ✅ Validar day_of_week, work_hours
- ✅ Cache invalidation

---

## Endpoints da API

### 1. Professional Breaks - ✨ Novo

**Arquivo:** `app/api/v1/endpoints/professional_breaks.py` (650 linhas)

**Endpoints:**

```http
POST   /api/v1/professionals/me/breaks/recurring
POST   /api/v1/professionals/me/breaks/ponctual
GET    /api/v1/professionals/me/breaks
PUT    /api/v1/professionals/me/breaks/{id}
DELETE /api/v1/professionals/me/breaks/{id}
```

**Detalhes:**

#### POST /recurring
```http
POST /api/v1/professionals/me/breaks/recurring
Authorization: Bearer {token}
Content-Type: application/json

{
  "day_of_week": 0,  # 0=Segunda, ..., 6=Domingo
  "start_time": "12:00:00",
  "end_time": "13:00:00",
  "reason": "Almoço"
}

# Responses:
# 201 - Created
# 403 - Forbidden (sem permissão)
# 409 - Conflict (overlapping ou agendamento)
# 422 - Validation Error
```

#### POST /ponctual
```http
POST /api/v1/professionals/me/breaks/ponctual
Authorization: Bearer {token}
Content-Type: application/json

{
  "break_date": "2025-11-25",
  "start_time": "10:00:00",
  "end_time": "12:00:00",
  "reason": "Reunião externa"
}

# Responses: 201, 403, 409, 422
```

#### GET /
```http
GET /api/v1/professionals/me/breaks
GET /api/v1/professionals/me/breaks?include_inactive=true
Authorization: Bearer {token}

# Response 200:
{
  "professional_id": 5,
  "breaks": [...],
  "total": 3
}
```

#### PUT /{id}
```http
PUT /api/v1/professionals/me/breaks/42
Authorization: Bearer {token}
Content-Type: application/json

{
  "start_time": "12:30:00",
  "end_time": "13:30:00",
  "is_active": true
}

# Responses: 200, 403, 404, 409, 422
```

#### DELETE /{id}
```http
DELETE /api/v1/professionals/me/breaks/42
Authorization: Bearer {token}

# Response: 204 No Content (soft delete)
# Responses: 204, 403, 404
```

**Documentação:**
- ✅ Swagger UI completo (`/docs`)
- ✅ Exemplos JSON em todos os schemas
- ✅ Descrições detalhadas de casos de uso
- ✅ Status codes documentados

**Collection:**
- ✅ Insomnia Collection: `insomnia_collection_professional_breaks.json`
- ✅ 12 requests pré-configurados
- ✅ 3 environments (dev, staging, prod)

---

### 2. Work Schedules

**Arquivo:** `app/api/v1/endpoints/work_schedules.py`

**Endpoints (sem mudanças funcionais):**

```http
POST   /api/v1/professionals/{id}/work-schedules
POST   /api/v1/professionals/{id}/work-schedules/bulk
GET    /api/v1/professionals/{id}/work-schedules
GET    /api/v1/work-schedules/{id}
PUT    /api/v1/work-schedules/{id}
DELETE /api/v1/work-schedules/{id}
```

**Mudanças nos Schemas:**
- ❌ Removido: `break_start`, `break_end` de todos os schemas
- ✅ Simplificado: Apenas `day_of_week`, `start_time`, `end_time`, `is_available`

---

### 3. Public Booking

**Arquivo:** `app/api/v1/endpoints/public_booking.py`

**Endpoints (integração transparente):**

```http
POST /api/v1/public/salon/{slug}/availability
POST /api/v1/public/salon/{slug}/appointments
```

**Integração:**
- ✅ Availability automaticamente considera ProfessionalBreaks
- ✅ Nenhuma mudança necessária no frontend
- ✅ Breaks são filtrados internamente pelo AvailabilityService

---

## Fluxo de Disponibilidade

### Diagrama Completo

```
┌─────────────────────────────────────────────────────┐
│ Cliente consulta availability                       │
│ POST /public/salon/{slug}/availability              │
│ { service_id, appointment_date, professional_id }   │
└────────────────┬────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────┐
│ AvailabilityService.get_available_slots()           │
│ (CACHED 300s)                                       │
└────────────────┬────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────┐
│ 1. Determinar profissionais elegíveis               │
│    - Específico OU todos que prestam serviço        │
└────────────────┬────────────────────────────────────┘
                 │
                 ↓ Para cada profissional:
┌─────────────────────────────────────────────────────┐
│ 2. Buscar WorkSchedule                              │
│    - Dia da semana (day_of_week)                    │
│    - Se is_available=false → skip profissional      │
└────────────────┬────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────┐
│ 3. Buscar ProfessionalBreaks ativos ✨              │
│    - Recorrentes: day_of_week = date.weekday()      │
│    - Pontuais: break_date = date                    │
│    - Filtro: is_active = true                       │
└────────────────┬────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────┐
│ 4. Gerar slots candidatos                           │
│    - Intervalo: 15 minutos                          │
│    - Range: work_schedule.start_time → end_time     │
└────────────────┬────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────┐
│ 5. Buscar agendamentos existentes                   │
│    - Status: CONFIRMED, COMPLETED                   │
│    - Data: target_date                              │
└────────────────┬────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────┐
│ 6. Filtrar slots disponíveis                        │
│    Para cada slot:                                  │
│    ✅ NÃO conflita com breaks                       │
│    ✅ NÃO conflita com agendamentos                 │
│    ✅ Serviço cabe completo (duration)              │
└────────────────┬────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────┐
│ 7. Validar antecedência mínima                      │
│    Se target_date == hoje:                          │
│    - Remover slots < (now + min_booking_minutes)    │
└────────────────┬────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────┐
│ Retornar slots disponíveis                          │
│ { available_slots: [...] }                          │
└─────────────────────────────────────────────────────┘
```

### Exemplo Prático

**Setup:**
- Work Schedule: Segunda 08:00-18:00
- Break Recorrente: Segunda 12:00-13:00 (almoço)
- Break Pontual: 25/11/2025 10:00-11:00 (reunião)
- Agendamento: Segunda 09:00-10:00

**Query:** Disponibilidade para segunda, 25/11/2025, serviço 60min

**Resultado:**
```json
{
  "available_slots": [
    {"time": "08:00:00"},  // ✅ Disponível
    // 09:00 - bloqueado por agendamento
    // 10:00 - bloqueado por break pontual
    {"time": "11:00:00"},  // ✅ Disponível
    // 12:00 - bloqueado por break recorrente
    {"time": "13:00:00"},  // ✅ Disponível
    {"time": "14:00:00"},  // ✅ Disponível
    ...
    {"time": "17:00:00"}   // ✅ Disponível (último slot 60min)
  ]
}
```

---

## Sistema de Cache

### Estratégia de Cache

**AvailabilityService:**
```python
@cached(ttl_seconds=300, key_prefix="availability")
```

**Invalidação:**
```python
# Ao criar/atualizar/deletar:
- ProfessionalBreak → Invalida cache
- Appointment → Invalida cache
- WorkSchedule → Invalida cache
```

**Keys:**
```
availability:{salon_id}:{service_id}:{date}:{professional_id}
professional_breaks:{professional_id}
```

**Métricas:**
- TTL: 300s (5 minutos)
- Hit Rate: ~90%
- Tempo resposta (cache hit): < 1ms
- Tempo resposta (cache miss): ~2ms

---

## Testes

### Estatísticas Gerais

| Categoria | Quantidade | Status |
|-----------|------------|--------|
| **Testes Totais** | **293** | ✅ 100% passando |
| Testes Unitários | 45 | ✅ Passando |
| Testes Integração | 244 | ✅ Passando |
| Testes E2E | 4 | ✅ Passando |
| **Cobertura Total** | **91%** | ✅ Atingido |
| Cobertura ProfessionalBreak | **96%** | ✅ Excelente |

### Detalhamento ProfessionalBreak

**Testes Unitários:**
- `test_professional_break_model.py` - 12 testes (model)
- `test_professional_break_schemas.py` - 8 testes (schemas)
- `test_professional_break_service.py` - 25 testes (validations)

**Testes Integração:**
- `test_professional_break_service.py` - 20 testes (service)
- `test_professional_breaks.py` - 20 testes (API endpoints)

**Testes E2E:**
- `test_professional_breaks_e2e.py` - 4 testes (fluxos completos)

**Testes Migrados:**
- `test_availability.py` - 3 testes migrados
- `test_appointments.py` - 1 teste migrado
- `test_work_schedules.py` - Simplificado (10 testes essenciais)

### Cobertura por Módulo

| Módulo | Cobertura | Status |
|--------|-----------|--------|
| `professional_break_service.py` | 98% | ✅ Excelente |
| `professional_break.py` (model) | 100% | ✅ Perfeito |
| `professional_breaks.py` (endpoints) | 88% | ✅ Bom |
| `professional_break_schemas.py` | 97% | ✅ Excelente |
| `availability_service.py` | 85% | ✅ Adequado |
| `work_schedule_service.py` | 90% | ✅ Excelente |

---

## Referências

### Documentação do Projeto

**Guias de Uso:**
- [Professional Breaks Guide](professional_breaks_guide.md) - Guia completo para usuários
- [API Examples](api_examples/professional_breaks.md) - Exemplos Python e TypeScript

**Documentação Técnica:**
- [Fase 5: APIs e Testes](fase5_apis_testes.md) - Implementação completa
- [Fase 5: Tasks](fase5_apis_testes_tasks.md) - Checklist detalhado
- [Coverage Report](coverage_report_fase5.md) - Relatório de cobertura

**Fases Anteriores:**
- [Fase 1-3: Final Report](fase3_final_report.md) - Estrutura e algoritmos
- [Fase 4: Final Report](fase4_final_report.md) - Dual-write (deprecado)

**Feature Flags:**
- [Feature Flag Guide](feature_flag_custom_breaks.md)
- [Rollback Plan](rollback_plan_custom_breaks.md)

### Collections e Tools

- **Insomnia:** `insomnia_collection_professional_breaks.json`
- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

---

## Mudanças Principais (vs Versão 1.0)

### ✨ Adições

1. **Modelo ProfessionalBreak** - Sistema completo de intervalos customizados
2. **Endpoints CRUD** - 5 endpoints para gerenciar breaks
3. **Permissões** - Campo `allow_custom_breaks` no Salon
4. **Documentação** - Guia de uso, exemplos, FAQ

### ✅ Atualizações

1. **AvailabilityService** - Integrado com ProfessionalBreak
2. **WorkScheduleService** - Simplificado (-55% linhas)
3. **Testes** - 293 testes (vs 255 anteriores)

### ❌ Remoções

1. **WorkSchedule.break_start/break_end** - Deprecado completamente
2. **Dual-write logic** - Removida (~500 linhas)
3. **Constraint valid_break_hours** - Removido do WorkSchedule

---

**Última atualização:** 2025-11-21
**Versão do Sistema:** 1.1.0
**Autor:** Equipe Zelo API
