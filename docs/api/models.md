# Models & Data Structures

Referência completa de schemas, DTOs e enums da API.

---

## Enums

### ProfessionalRole

Níveis de acesso dos profissionais no sistema.

```python
class ProfessionalRole(str, Enum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    PROFESSIONAL = "PROFESSIONAL"
```

#### Valores

| Valor | Descrição | Permissões |
|-------|-----------|------------|
| OWNER | Dono do salão | Todas as permissões, incluindo desativar salão |
| ADMIN | Administrador | Gerenciar profissionais, serviços, ver todos agendamentos |
| PROFESSIONAL | Profissional | Ver próprios agendamentos, criar clientes |

---

### AppointmentStatus

Estados possíveis de um agendamento.

```python
class AppointmentStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    COMPLETED = "COMPLETED"
    NO_SHOW = "NO_SHOW"
    CANCELLED = "CANCELLED"
```

#### Valores

| Valor | Descrição | Quando Usar |
|-------|-----------|-------------|
| CONFIRMED | Agendamento confirmado | Estado inicial ao criar agendamento |
| COMPLETED | Serviço concluído | Cliente compareceu e serviço foi realizado |
| NO_SHOW | Cliente faltou | Cliente não compareceu ao agendamento |
| CANCELLED | Cancelado | Agendamento cancelado pelo salão ou cliente |

#### Transições

```
CONFIRMED → COMPLETED  (check-in)
CONFIRMED → NO_SHOW    (falta do cliente)
CONFIRMED → CANCELLED  (cancelamento)
```

---

### BreakType

Tipos de intervalos de profissionais.

```python
class BreakType(str, Enum):
    RECURRING = "RECURRING"
    PONCTUAL = "PONCTUAL"
```

#### Valores

| Valor | Descrição | Exemplo |
|-------|-----------|---------|
| RECURRING | Recorrente semanal | Almoço toda segunda, 12:00-13:00 |
| PONCTUAL | Data específica | Dentista dia 28/12, 14:00-16:00 |

---

## Request/Response Schemas

### Authentication

#### RegisterRequest

```json
{
  "salon_name": "string",
  "professional_name": "string",
  "email": "string",
  "password": "string",
  "address": "string",
  "phone": "string"
}
```

#### RegisterResponse

```json
{
  "professional_id": 1,
  "salon_id": 1,
  "access_token": "string",
  "token_type": "bearer"
}
```

#### LoginRequest

```json
{
  "email": "string",
  "password": "string"
}
```

#### LoginResponse

```json
{
  "access_token": "string",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "string",
    "name": "string",
    "role": "OWNER",
    "salon_id": 1,
    "salon_name": "string"
  }
}
```

#### MultipleSalonsResponse

```json
{
  "message": "Profissional vinculado a múltiplos salões. Selecione um.",
  "salons": [
    {
      "professional_id": 1,
      "salon_id": 1,
      "salon_name": "string",
      "role": "OWNER"
    }
  ]
}
```

---

### Salons

#### SalonResponse

```json
{
  "id": 1,
  "name": "string",
  "address": "string",
  "phone": "string",
  "slug": "string",
  "is_active": true,
  "allow_professional_selection": true,
  "allow_custom_breaks": true
}
```

#### SalonUpdate

```json
{
  "address": "string",
  "phone": "string",
  "is_active": true,
  "allow_professional_selection": true,
  "allow_custom_breaks": true
}
```

Todos os campos são opcionais.

#### SalonWithProfessionals

```json
{
  "id": 1,
  "name": "string",
  "address": "string",
  "phone": "string",
  "slug": "string",
  "is_active": true,
  "allow_professional_selection": true,
  "allow_custom_breaks": true,
  "professionals": [
    {
      "id": 1,
      "email": "string",
      "name": "string",
      "role": "OWNER",
      "is_active": true,
      "created_at": "2025-01-01T00:00:00Z",
      "updated_at": "2025-01-01T00:00:00Z"
    }
  ]
}
```

---

### Professionals

#### ProfessionalResponse

```json
{
  "id": 1,
  "email": "string",
  "name": "string",
  "role": "OWNER",
  "is_active": true,
  "salon_id": 1,
  "created_at": "2025-01-01T00:00:00Z",
  "updated_at": "2025-01-01T00:00:00Z"
}
```

#### ProfessionalCreate

```json
{
  "name": "string",
  "email": "string",
  "password": "string",
  "role": "PROFESSIONAL"
}
```

#### ProfessionalUpdate

```json
{
  "name": "string",
  "email": "string",
  "password": "string",
  "role": "PROFESSIONAL"
}
```

Todos os campos são opcionais.

#### ProfessionalSimple

```json
{
  "id": 1,
  "name": "string",
  "email": "string",
  "role": "PROFESSIONAL",
  "is_active": true
}
```

---

### Services

#### ServiceResponse

```json
{
  "id": 1,
  "name": "string",
  "description": "string",
  "price": "50.00",
  "duration_minutes": 60,
  "is_active": true,
  "salon_id": 1
}
```

#### ServiceCreate

```json
{
  "name": "string",
  "description": "string",
  "price": "50.00",
  "duration_minutes": 60
}
```

#### ServiceUpdate

```json
{
  "name": "string",
  "description": "string",
  "price": "50.00",
  "duration_minutes": 60,
  "is_active": true
}
```

Todos os campos são opcionais.

#### AssignServicesRequest

```json
{
  "service_ids": [1, 2, 3]
}
```

---

### Customers

#### CustomerResponse

```json
{
  "id": 1,
  "name": "string",
  "phone": "(11) 98765-4321",
  "email": "string",
  "birth_date": "1990-01-01",
  "is_active": true,
  "salon_id": 1,
  "created_by_id": 1,
  "created_at": "2025-01-01T00:00:00Z",
  "updated_at": "2025-01-01T00:00:00Z"
}
```

#### CustomerCreate

```json
{
  "name": "string",
  "phone": "string",
  "email": "string",
  "birth_date": "1990-01-01"
}
```

**Obrigatório:** name, phone

#### CustomerUpdate

```json
{
  "name": "string",
  "phone": "string",
  "email": "string",
  "birth_date": "1990-01-01"
}
```

Todos os campos são opcionais.

#### CustomerSimple

```json
{
  "id": 1,
  "name": "string",
  "phone": "string",
  "email": "string",
  "is_active": true
}
```

#### CustomerWithRelationships

```json
{
  "id": 1,
  "name": "string",
  "phone": "string",
  "email": "string",
  "birth_date": "1990-01-01",
  "is_active": true,
  "created_at": "2025-01-01T00:00:00Z",
  "updated_at": "2025-01-01T00:00:00Z",
  "salon": {
    "id": 1,
    "name": "string"
  },
  "created_by": {
    "id": 1,
    "name": "string"
  }
}
```

---

### Work Schedules

#### WorkScheduleResponse

```json
{
  "id": 1,
  "day_of_week": 0,
  "start_time": "08:00",
  "end_time": "18:00",
  "is_available": true,
  "professional_id": 1
}
```

#### WorkScheduleCreate

```json
{
  "day_of_week": 0,
  "start_time": "08:00",
  "end_time": "18:00",
  "is_available": true
}
```

#### WorkScheduleUpdate

```json
{
  "start_time": "08:00",
  "end_time": "18:00",
  "is_available": true
}
```

Todos os campos são opcionais.

#### WorkScheduleBulkCreate

```json
{
  "schedules": [
    {
      "day_of_week": 0,
      "start_time": "08:00",
      "end_time": "18:00",
      "is_available": true
    }
  ]
}
```

#### WorkScheduleWeekResponse

```json
{
  "0": {
    "day_of_week": 0,
    "day_name": "Monday",
    "start_time": "08:00",
    "end_time": "18:00",
    "is_available": true
  }
}
```

#### AvailableSlot

```json
{
  "time": "14:00",
  "end_time": "15:00"
}
```

---

### Professional Breaks

#### ProfessionalBreakResponse

```json
{
  "id": 1,
  "break_type": "RECURRING",
  "day_of_week": 0,
  "break_date": null,
  "start_time": "12:00",
  "end_time": "13:00",
  "reason": "Almoço",
  "is_active": true,
  "professional_id": 1
}
```

**Nota:** Se `break_type = RECURRING`, `break_date` é null e `day_of_week` é usado.
Se `break_type = PONCTUAL`, `day_of_week` é null e `break_date` é usado.

#### RecurringBreakCreate

```json
{
  "day_of_week": 0,
  "start_time": "12:00",
  "end_time": "13:00",
  "reason": "Almoço"
}
```

#### PonctualBreakCreate

```json
{
  "break_date": "2025-12-28",
  "start_time": "14:00",
  "end_time": "16:00",
  "reason": "Dentista"
}
```

#### ProfessionalBreakUpdate

```json
{
  "start_time": "12:00",
  "end_time": "13:00",
  "is_active": true,
  "reason": "string"
}
```

Todos os campos são opcionais.

#### ProfessionalBreakListResponse

```json
{
  "total": 5,
  "breaks": [
    {
      "id": 1,
      "break_type": "RECURRING",
      "day_of_week": 0,
      "break_date": null,
      "start_time": "12:00",
      "end_time": "13:00",
      "reason": "Almoço",
      "is_active": true,
      "professional_id": 1
    }
  ]
}
```

---

### Appointments

#### AppointmentResponse

```json
{
  "id": 1,
  "customer_id": 1,
  "customer_name": "string",
  "service_id": 1,
  "service_name": "string",
  "professional_id": 1,
  "professional_name": "string",
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "end_time": "15:00",
  "status": "CONFIRMED",
  "notes": "string",
  "cancellation_reason": null,
  "created_at": "2025-01-01T00:00:00Z",
  "updated_at": "2025-01-01T00:00:00Z"
}
```

#### AppointmentCreate

```json
{
  "customer_id": 1,
  "service_id": 1,
  "professional_id": 1,
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "notes": "string"
}
```

**Obrigatório:** customer_id, service_id, appointment_date, appointment_time

#### AppointmentUpdate

```json
{
  "appointment_date": "2025-12-29",
  "appointment_time": "15:00",
  "professional_id": 2,
  "notes": "string"
}
```

Todos os campos são opcionais.

#### AppointmentStatusUpdate

```json
{
  "status": "COMPLETED",
  "notes": "string"
}
```

#### CancelAppointmentRequest

```json
{
  "cancellation_reason": "string"
}
```

#### AppointmentListResponse

```json
{
  "total": 25,
  "appointments": [...]
}
```

#### AppointmentStatsResponse

```json
{
  "total": 45,
  "by_status": {
    "CONFIRMED": 10,
    "COMPLETED": 30,
    "CANCELLED": 3,
    "NO_SHOW": 2
  },
  "revenue": "1350.00"
}
```

---

### Public API

#### PublicSalonInfo

```json
{
  "id": 1,
  "name": "string",
  "address": "string",
  "phone": "string",
  "allow_professional_selection": true,
  "services": [
    {
      "id": 1,
      "name": "string",
      "description": "string",
      "price": "50.00",
      "duration_minutes": 60
    }
  ]
}
```

#### PublicProfessionalsResponse

```json
{
  "allow_selection": true,
  "professionals": [
    {
      "id": 1,
      "name": "string",
      "photo_url": null
    }
  ]
}
```

#### AvailabilityRequest

```json
{
  "service_id": 1,
  "appointment_date": "2025-12-28",
  "professional_id": 1
}
```

#### AvailabilityResponse

```json
{
  "available_slots": [
    {
      "time": "09:00",
      "end_time": "10:00"
    }
  ]
}
```

#### CheckCustomerRequest

```json
{
  "phone": "string"
}
```

#### CheckCustomerResponse

```json
{
  "exists": true,
  "customer": {
    "name": "string",
    "phone": "string",
    "email": "string"
  }
}
```

Ou quando não existe:

```json
{
  "exists": false,
  "customer": null
}
```

#### PublicAppointmentCreate

```json
{
  "service_id": 1,
  "professional_id": 1,
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "customer": {
    "name": "string",
    "phone": "string",
    "email": "string"
  },
  "notes": "string"
}
```

---

## Validation Rules

### Common Patterns

#### Date Format

```
YYYY-MM-DD

Exemplos:
✓ 2025-12-28
✓ 2025-01-01
✗ 28/12/2025
✗ 12-28-2025
```

#### Time Format

```
HH:MM (24 horas)

Exemplos:
✓ 08:00
✓ 14:30
✓ 23:59
✗ 8:00
✗ 2:30 PM
```

#### Phone Format

Normalizado automaticamente para: `(XX) XXXXX-XXXX`

```
Aceita:
- "11987654321"
- "(11) 98765-4321"
- "11 98765-4321"
- "(11)98765-4321"

Armazena:
- "(11) 98765-4321"
```

#### Email Format

```
Standard email validation (RFC 5322)

Exemplos:
✓ user@example.com
✓ user.name@example.com
✓ user+tag@example.com
✗ user@
✗ @example.com
```

#### Decimal/Price Format

```
Máximo 10 dígitos, 2 casas decimais

Exemplos:
✓ "50.00"
✓ "120.50"
✓ "0.99"
✗ "50.999"
✗ "12345678901.00"
```

---

## Field Constraints

### String Fields

| Campo | Min Length | Max Length | Notas |
|-------|------------|------------|-------|
| name | 2 | 100 | |
| email | - | 255 | Must be valid email |
| password | 6 | 255 | Hashed before storage |
| address | - | 255 | |
| phone | 10 | 20 | Auto-normalized |
| slug | 3 | 100 | Auto-generated, lowercase |
| reason | - | 255 | Optional |
| notes | - | 500 | Optional |

### Integer Fields

| Campo | Min | Max | Notas |
|-------|-----|-----|-------|
| day_of_week | 0 | 6 | 0=Monday, 6=Sunday |
| duration_minutes | 1 | 480 | 8 hours max |
| limit (pagination) | 1 | 500 | |
| offset (pagination) | 0 | ∞ | |

### Boolean Fields

Todos os campos boolean aceitam: `true`, `false`, `1`, `0`, `"true"`, `"false"`

---

## Default Values

### Salons

```python
is_active: true
allow_professional_selection: true
allow_custom_breaks: true
```

### Professionals

```python
is_active: true
role: PROFESSIONAL  # Exceto via /auth/register (OWNER)
```

### Services

```python
is_active: true
```

### Customers

```python
is_active: true
email: null
birth_date: null
```

### Work Schedules

```python
is_available: true
```

### Professional Breaks

```python
is_active: true
reason: null
```

### Appointments

```python
status: CONFIRMED
notes: null
cancellation_reason: null
```

---

## Immutable Fields

Campos que não podem ser alterados após criação:

### Salons
- `name`
- `slug`

### Professionals
- `salon_id`

### Services
- `salon_id`

### Customers
- `salon_id`
- `created_by_id`

### Work Schedules
- `day_of_week`
- `professional_id`

### Professional Breaks
- `break_type`
- `day_of_week` (para RECURRING)
- `break_date` (para PONCTUAL)
- `professional_id`

### Appointments
- `customer_id`
- `service_id`
- `salon_id`

**Nota:** Se precisar alterar um campo imutável, deve deletar e criar novo registro.
