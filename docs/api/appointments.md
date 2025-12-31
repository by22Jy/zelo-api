# Appointments

Sistema completo de agendamentos - gestão interna e agendamento público.

---

## Visão Geral

O sistema de agendamentos possui duas interfaces:

1. **API Privada** (`/api/v1/appointments`) - Gestão interna pelo salão
   - Autenticação obrigatória
   - CRUD completo de agendamentos
   - Controle de status, check-in, no-show
   - Estatísticas e relatórios

2. **API Pública** (`/api/v1/public`) - Agendamento por clientes
   - Sem autenticação
   - Acesso via slug do salão
   - Cliente escolhe serviço, profissional, horário
   - Cria agendamento automaticamente

---

# PARTE 1: API Privada (Gestão Interna)

**Router Prefix:** `/api/v1/appointments`
**Tag:** Gestão de Agendamentos
**Autenticação:** Obrigatória (JWT Token)

## Endpoints Privados

### GET `/appointments`

Lista agendamentos com filtros avançados.

**Autenticação:** Sim
**Autorização:**
- OWNER/ADMIN: Vê todos os agendamentos do salão
- PROFESSIONAL: Vê apenas próprios agendamentos

#### Query Parameters

| Parâmetro | Tipo | Obrigatório | Padrão | Descrição |
|-----------|------|-------------|--------|-----------|
| appointment_date | date | Não | - | Filtrar por data específica (YYYY-MM-DD) |
| start_date | date | Não | - | Data inicial do período |
| end_date | date | Não | - | Data final do período |
| professional_id | integer | Não | - | Filtrar por profissional |
| customer_id | integer | Não | - | Filtrar por cliente |
| status | string | Não | - | CONFIRMED, COMPLETED, NO_SHOW, CANCELLED |
| limit | integer | Não | 100 | Máximo de resultados (1-500) |
| offset | integer | Não | 0 | Paginação offset |

#### Response (200 OK)

```json
{
  "total": 25,
  "appointments": [
    {
      "id": 1,
      "customer_id": 1,
      "customer_name": "Maria Santos",
      "service_id": 1,
      "service_name": "Corte Feminino",
      "professional_id": 2,
      "professional_name": "Ana Silva",
      "appointment_date": "2025-12-28",
      "appointment_time": "14:00",
      "end_time": "15:00",
      "status": "CONFIRMED",
      "notes": null,
      "cancellation_reason": null,
      "created_at": "2025-12-27T10:00:00Z",
      "updated_at": "2025-12-27T10:00:00Z"
    }
  ]
}
```

#### Exemplos de Uso

```bash
# Todos agendamentos do dia
curl -X GET "http://localhost:8000/api/v1/appointments?appointment_date=2025-12-28" \
  -H "Authorization: Bearer {token}"

# Agendamentos de um profissional específico
curl -X GET "http://localhost:8000/api/v1/appointments?professional_id=2" \
  -H "Authorization: Bearer {token}"

# Agendamentos do mês
curl -X GET "http://localhost:8000/api/v1/appointments?start_date=2025-12-01&end_date=2025-12-31" \
  -H "Authorization: Bearer {token}"

# Apenas confirmados
curl -X GET "http://localhost:8000/api/v1/appointments?status=CONFIRMED" \
  -H "Authorization: Bearer {token}"
```

---

### GET `/appointments/{appointment_id}`

Retorna detalhes de um agendamento específico.

**Autenticação:** Sim
**Autorização:**
- OWNER/ADMIN: Pode ver qualquer agendamento
- PROFESSIONAL: Pode ver apenas próprios agendamentos

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| appointment_id | integer | ID do agendamento |

#### Response (200 OK)

```json
{
  "id": 1,
  "customer_id": 1,
  "customer_name": "Maria Santos",
  "service_id": 1,
  "service_name": "Corte Feminino",
  "professional_id": 2,
  "professional_name": "Ana Silva",
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "end_time": "15:00",
  "status": "CONFIRMED",
  "notes": "Cliente prefere franja reta",
  "cancellation_reason": null,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-27T10:00:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/appointments/1" \
  -H "Authorization: Bearer {token}"
```

---

### POST `/appointments`

Cria um novo agendamento (gestão interna).

**Autenticação:** Sim
**Autorização:**
- PROFESSIONAL: Pode criar apenas para si mesmo
- OWNER/ADMIN: Pode criar para qualquer profissional

#### Request Body

```json
{
  "customer_id": 1,
  "service_id": 1,
  "professional_id": 2,
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "notes": "Cliente prefere franja reta"
}
```

#### Campos

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| customer_id | integer | Sim | ID do cliente |
| service_id | integer | Sim | ID do serviço |
| professional_id | integer | Não* | ID do profissional (auto-selecionado se omitido) |
| appointment_date | date | Sim | Data do agendamento (YYYY-MM-DD) |
| appointment_time | string | Sim | Horário (HH:MM) |
| notes | string | Não | Observações |

*Se `professional_id` for omitido, sistema escolhe automaticamente um profissional disponível.

#### Validações

- Cliente, serviço e profissional devem pertencer ao salão
- Profissional deve oferecer o serviço
- Horário deve estar disponível (sem conflitos)
- Data não pode ser no passado
- Profissional deve estar trabalhando no dia/horário

#### Response (201 Created)

```json
{
  "id": 1,
  "customer_id": 1,
  "customer_name": "Maria Santos",
  "service_id": 1,
  "service_name": "Corte Feminino",
  "professional_id": 2,
  "professional_name": "Ana Silva",
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "end_time": "15:00",
  "status": "CONFIRMED",
  "notes": "Cliente prefere franja reta",
  "cancellation_reason": null,
  "created_at": "2025-12-28T10:00:00Z",
  "updated_at": "2025-12-28T10:00:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/appointments" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": 1,
    "service_id": 1,
    "professional_id": 2,
    "appointment_date": "2025-12-28",
    "appointment_time": "14:00",
    "notes": "Cliente prefere franja reta"
  }'
```

---

### PATCH `/appointments/{appointment_id}`

Atualiza um agendamento (reagendar, alterar profissional, notas).

**Autenticação:** Sim
**Autorização:**
- PROFESSIONAL: Pode atualizar apenas próprios agendamentos
- OWNER/ADMIN: Pode atualizar qualquer agendamento

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| appointment_id | integer | ID do agendamento |

#### Request Body

Todos os campos são opcionais:

```json
{
  "appointment_date": "2025-12-29",
  "appointment_time": "15:00",
  "professional_id": 3,
  "notes": "Reagendado a pedido do cliente"
}
```

#### Restrições

- Não pode atualizar agendamentos CANCELLED ou COMPLETED
- Novas data/horário devem estar disponíveis
- Se alterar profissional, deve validar disponibilidade e serviço

#### Response (200 OK)

```json
{
  "id": 1,
  "customer_id": 1,
  "customer_name": "Maria Santos",
  "service_id": 1,
  "service_name": "Corte Feminino",
  "professional_id": 3,
  "professional_name": "João Costa",
  "appointment_date": "2025-12-29",
  "appointment_time": "15:00",
  "end_time": "16:00",
  "status": "CONFIRMED",
  "notes": "Reagendado a pedido do cliente",
  "cancellation_reason": null,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-28T11:00:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X PATCH "http://localhost:8000/api/v1/appointments/1" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "appointment_date": "2025-12-29",
    "appointment_time": "15:00"
  }'
```

---

### POST `/appointments/{appointment_id}/cancel`

Cancela um agendamento.

**Autenticação:** Sim
**Autorização:**
- PROFESSIONAL: Pode cancelar próprios agendamentos
- OWNER/ADMIN: Pode cancelar qualquer agendamento

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| appointment_id | integer | ID do agendamento |

#### Request Body

```json
{
  "cancellation_reason": "Cliente solicitou cancelamento"
}
```

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| cancellation_reason | string | Não | Motivo do cancelamento |

#### Response (200 OK)

```json
{
  "id": 1,
  "customer_id": 1,
  "customer_name": "Maria Santos",
  "service_id": 1,
  "service_name": "Corte Feminino",
  "professional_id": 2,
  "professional_name": "Ana Silva",
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "end_time": "15:00",
  "status": "CANCELLED",
  "notes": null,
  "cancellation_reason": "Cliente solicitou cancelamento",
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-28T12:00:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/appointments/1/cancel" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "cancellation_reason": "Cliente solicitou cancelamento"
  }'
```

---

### PATCH `/appointments/{appointment_id}/status`

Atualiza o status de um agendamento.

**Autenticação:** Sim
**Autorização:**
- PROFESSIONAL: Pode atualizar status de próprios agendamentos
- OWNER/ADMIN: Pode atualizar qualquer agendamento

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| appointment_id | integer | ID do agendamento |

#### Request Body

```json
{
  "status": "COMPLETED",
  "notes": "Cliente satisfeita com resultado"
}
```

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| status | string | Sim | CONFIRMED, COMPLETED, NO_SHOW, CANCELLED |
| notes | string | Não | Observações adicionais |

#### Response (200 OK)

```json
{
  "id": 1,
  "customer_id": 1,
  "customer_name": "Maria Santos",
  "service_id": 1,
  "service_name": "Corte Feminino",
  "professional_id": 2,
  "professional_name": "Ana Silva",
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "end_time": "15:00",
  "status": "COMPLETED",
  "notes": "Cliente satisfeita com resultado",
  "cancellation_reason": null,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-28T15:00:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X PATCH "http://localhost:8000/api/v1/appointments/1/status" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "status": "COMPLETED",
    "notes": "Cliente satisfeita com resultado"
  }'
```

---

### PATCH `/appointments/{appointment_id}/check-in`

Registra check-in do cliente (marca como completado).

**Autenticação:** Sim
**Autorização:**
- PROFESSIONAL: Pode fazer check-in de próprios agendamentos
- OWNER/ADMIN: Pode fazer check-in de qualquer agendamento

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| appointment_id | integer | ID do agendamento |

#### Request Body

```json
{
  "notes": "Cliente chegou pontualmente"
}
```

Todos os campos são opcionais.

#### Validações

- Agendamento deve estar CONFIRMED
- Pode fazer check-in até 15 minutos antes do horário agendado
- Após check-in, status muda para COMPLETED

#### Response (200 OK)

```json
{
  "id": 1,
  "customer_id": 1,
  "customer_name": "Maria Santos",
  "service_id": 1,
  "service_name": "Corte Feminino",
  "professional_id": 2,
  "professional_name": "Ana Silva",
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "end_time": "15:00",
  "status": "COMPLETED",
  "notes": "Cliente chegou pontualmente",
  "cancellation_reason": null,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-28T14:00:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X PATCH "http://localhost:8000/api/v1/appointments/1/check-in" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "notes": "Cliente chegou pontualmente"
  }'
```

**Caso de Uso:** Recepcionista registra chegada do cliente, ou profissional marca como concluído.

---

### PATCH `/appointments/{appointment_id}/no-show`

Registra falta do cliente (no-show).

**Autenticação:** Sim
**Autorização:**
- PROFESSIONAL: Pode registrar no-show de próprios agendamentos
- OWNER/ADMIN: Pode registrar qualquer no-show

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| appointment_id | integer | ID do agendamento |

#### Request Body

```json
{
  "notes": "Cliente não compareceu e não avisou"
}
```

Todos os campos são opcionais.

#### Validações

- Agendamento deve estar CONFIRMED
- Sem restrição de horário (pode marcar no-show a qualquer momento)

#### Response (200 OK)

```json
{
  "id": 1,
  "customer_id": 1,
  "customer_name": "Maria Santos",
  "service_id": 1,
  "service_name": "Corte Feminino",
  "professional_id": 2,
  "professional_name": "Ana Silva",
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "end_time": "15:00",
  "status": "NO_SHOW",
  "notes": "Cliente não compareceu e não avisou",
  "cancellation_reason": null,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-28T14:30:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X PATCH "http://localhost:8000/api/v1/appointments/1/no-show" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "notes": "Cliente não compareceu e não avisou"
  }'
```

---

### GET `/appointments/stats`

Retorna estatísticas de agendamentos.

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Query Parameters

| Parâmetro | Tipo | Obrigatório | Descrição |
|-----------|------|-------------|-----------|
| start_date | date | Sim | Data inicial (YYYY-MM-DD) |
| end_date | date | Sim | Data final (YYYY-MM-DD) |

#### Response (200 OK)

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

#### Exemplo de Uso

```bash
# Estatísticas de dezembro/2025
curl -X GET "http://localhost:8000/api/v1/appointments/stats?start_date=2025-12-01&end_date=2025-12-31" \
  -H "Authorization: Bearer {token}"
```

---

# PARTE 2: API Pública (Agendamento de Clientes)

**Router Prefix:** `/api/v1/public`
**Tag:** Agendamentos Públicos
**Autenticação:** Não requerida

## Endpoints Públicos

### GET `/public/salon/{slug}`

Retorna informações públicas do salão (primeira requisição do cliente).

**Autenticação:** Não
**Autorização:** Público

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| slug | string | Slug do salão (ex: "salao-bela-vista") |

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Salão Bela Vista",
  "address": "Av. Paulista, 1000 - São Paulo, SP",
  "phone": "(11) 98765-4321",
  "allow_professional_selection": true,
  "services": [
    {
      "id": 1,
      "name": "Corte Feminino",
      "description": "Corte de cabelo feminino com acabamento",
      "price": "50.00",
      "duration_minutes": 60
    },
    {
      "id": 2,
      "name": "Corte Masculino",
      "description": "Corte de cabelo masculino",
      "price": "35.00",
      "duration_minutes": 30
    }
  ]
}
```

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/public/salon/salao-bela-vista"
```

**Caso de Uso:** Cliente acessa página de agendamento do salão.

---

### GET `/public/salon/{slug}/services/{service_id}/professionals`

Retorna profissionais que executam um serviço específico.

**Autenticação:** Não
**Autorização:** Público

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| slug | string | Slug do salão |
| service_id | integer | ID do serviço |

#### Response (200 OK)

**Caso 1: Salão permite seleção de profissional**

```json
{
  "allow_selection": true,
  "professionals": [
    {
      "id": 1,
      "name": "Ana Silva",
      "photo_url": null
    },
    {
      "id": 2,
      "name": "João Costa",
      "photo_url": null
    }
  ]
}
```

**Caso 2: Salão não permite seleção**

```json
{
  "allow_selection": false,
  "professionals": []
}
```

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/public/salon/salao-bela-vista/services/1/professionals"
```

**Caso de Uso:** Cliente escolheu "Corte Feminino", agora pode escolher profissional (se permitido).

---

### POST `/public/salon/{slug}/availability`

Calcula horários disponíveis para agendamento.

**Autenticação:** Não
**Autorização:** Público

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| slug | string | Slug do salão |

#### Request Body

```json
{
  "service_id": 1,
  "appointment_date": "2025-12-28",
  "professional_id": 2
}
```

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| service_id | integer | Sim | ID do serviço |
| appointment_date | date | Sim | Data desejada (YYYY-MM-DD) |
| professional_id | integer | Não* | ID do profissional (opcional se salão não permitir seleção) |

*Se omitido, sistema considera todos os profissionais que fazem o serviço.

#### Response (200 OK)

```json
{
  "available_slots": [
    {
      "time": "09:00",
      "end_time": "10:00"
    },
    {
      "time": "10:00",
      "end_time": "11:00"
    },
    {
      "time": "11:00",
      "end_time": "12:00"
    },
    {
      "time": "14:00",
      "end_time": "15:00"
    }
  ]
}
```

#### Cálculo de Disponibilidade

O sistema considera:
- Horário de trabalho do profissional
- Breaks (intervalos recorrentes e pontuais)
- Agendamentos existentes
- Duração do serviço

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/public/salon/salao-bela-vista/availability" \
  -H "Content-Type: application/json" \
  -d '{
    "service_id": 1,
    "appointment_date": "2025-12-28",
    "professional_id": 2
  }'
```

**Caso de Uso:** Cliente escolheu data, sistema mostra horários livres.

---

### POST `/public/salon/{slug}/check-customer`

Verifica se cliente já existe (busca por telefone).

**Autenticação:** Não
**Autorização:** Público

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| slug | string | Slug do salão |

#### Request Body

```json
{
  "phone": "11987654321"
}
```

#### Response (200 OK) - Cliente Existe

```json
{
  "exists": true,
  "customer": {
    "name": "Maria Santos",
    "phone": "(11) 98765-4321",
    "email": "maria@email.com"
  }
}
```

#### Response (200 OK) - Cliente Não Existe

```json
{
  "exists": false,
  "customer": null
}
```

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/public/salon/salao-bela-vista/check-customer" \
  -H "Content-Type: application/json" \
  -d '{
    "phone": "11987654321"
  }'
```

**Caso de Uso:** Cliente digita telefone, sistema preenche nome/email automaticamente.

---

### POST `/public/salon/{slug}/appointments`

Cria agendamento via página pública.

**Autenticação:** Não
**Autorização:** Público

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| slug | string | Slug do salão |

#### Request Body

```json
{
  "service_id": 1,
  "professional_id": 2,
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "customer": {
    "name": "Maria Santos",
    "phone": "11987654321",
    "email": "maria@email.com"
  },
  "notes": "Primeira vez no salão"
}
```

#### Campos

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| service_id | integer | Sim | ID do serviço |
| professional_id | integer | Não* | ID do profissional |
| appointment_date | date | Sim | Data (YYYY-MM-DD) |
| appointment_time | string | Sim | Horário (HH:MM) |
| customer.name | string | Sim | Nome do cliente |
| customer.phone | string | Sim | Telefone |
| customer.email | string | Não | Email |
| notes | string | Não | Observações |

*Se omitido, sistema escolhe automaticamente profissional disponível.

#### Processo de Criação

1. Busca cliente por telefone
2. Se não existe, cria novo cliente
3. Verifica disponibilidade (double-check)
4. Se `professional_id` omitido, escolhe automaticamente
5. Cria agendamento com status CONFIRMED

#### Response (201 Created)

```json
{
  "id": 1,
  "customer_id": 1,
  "customer_name": "Maria Santos",
  "service_id": 1,
  "service_name": "Corte Feminino",
  "professional_id": 2,
  "professional_name": "Ana Silva",
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "end_time": "15:00",
  "status": "CONFIRMED",
  "notes": "Primeira vez no salão",
  "cancellation_reason": null,
  "created_at": "2025-12-27T18:00:00Z",
  "updated_at": "2025-12-27T18:00:00Z"
}
```

#### Erros Possíveis

| Código | Mensagem | Solução |
|--------|----------|---------|
| 404 | Salon not found | Verificar slug |
| 404 | Service not found | Serviço não existe/inativo |
| 400 | Invalid data | Verificar campos obrigatórios |
| 409 | Slot not available | Horário já ocupado |

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/public/salon/salao-bela-vista/appointments" \
  -H "Content-Type: application/json" \
  -d '{
    "service_id": 1,
    "professional_id": 2,
    "appointment_date": "2025-12-28",
    "appointment_time": "14:00",
    "customer": {
      "name": "Maria Santos",
      "phone": "11987654321",
      "email": "maria@email.com"
    },
    "notes": "Primeira vez no salão"
  }'
```

---

## Fluxo Completo de Agendamento Público

```
[Cliente] Acessa link do salão
  ↓
GET /public/salon/{slug}
  → Exibe nome, serviços, preços
  ↓
[Cliente] Escolhe serviço (ex: Corte Feminino)
  ↓
GET /public/salon/{slug}/services/1/professionals
  → Se allow_selection: Exibe lista de profissionais
  → Se não: Pula esta etapa
  ↓
[Cliente] Escolhe profissional (se aplicável)
  ↓
[Cliente] Seleciona data desejada
  ↓
POST /public/salon/{slug}/availability
  → service_id, appointment_date, professional_id
  → Sistema retorna horários livres: [09:00, 10:00, 14:00, 15:00]
  ↓
[Cliente] Escolhe horário (ex: 14:00)
  ↓
[Cliente] Preenche dados pessoais
  ↓
POST /public/salon/{slug}/check-customer
  → phone: "11987654321"
  → Se existir: Preenche nome/email automaticamente
  → Se não: Cliente preenche manualmente
  ↓
[Cliente] Confirma agendamento
  ↓
POST /public/salon/{slug}/appointments
  → service_id, professional_id, date, time, customer
  ↓
[Sistema] Cria/encontra cliente
[Sistema] Valida disponibilidade
[Sistema] Cria agendamento CONFIRMED
  ↓
[Cliente] Recebe confirmação (id, data, hora, profissional)
```

---

## Estados de Agendamento

### Ciclo de Vida

```
CONFIRMED  →  COMPLETED  (check-in realizado, serviço concluído)
           →  NO_SHOW    (cliente não compareceu)
           →  CANCELLED  (cancelado por salão ou cliente)
```

### Transições Permitidas

| De | Para | Ação |
|----|------|------|
| CONFIRMED | COMPLETED | PATCH /check-in ou /status |
| CONFIRMED | NO_SHOW | PATCH /no-show |
| CONFIRMED | CANCELLED | POST /cancel |
| CONFIRMED | CONFIRMED | PATCH / (reagendar) |

**Não permitido:** Alterar agendamentos COMPLETED, NO_SHOW ou CANCELLED.

---

## Integração Frontend (Svelte)

### Página Pública de Agendamento

```svelte
<script>
  import { onMount } from 'svelte';

  export let slug; // URL param

  let salon = null;
  let selectedService = null;
  let professionals = [];
  let selectedProfessional = null;
  let appointmentDate = '';
  let availableSlots = [];
  let selectedTime = '';
  let customer = { name: '', phone: '', email: '' };

  onMount(async () => {
    // Carregar dados do salão
    const res = await fetch(`/api/v1/public/salon/${slug}`);
    salon = await res.json();
  });

  async function selectService(service) {
    selectedService = service;

    // Carregar profissionais
    const res = await fetch(`/api/v1/public/salon/${slug}/services/${service.id}/professionals`);
    const data = await res.json();

    if (data.allow_selection) {
      professionals = data.professionals;
    } else {
      // Avançar direto para seleção de data
      selectedProfessional = null;
      professionals = [];
    }
  }

  async function loadAvailability() {
    const res = await fetch(`/api/v1/public/salon/${slug}/availability`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        service_id: selectedService.id,
        appointment_date: appointmentDate,
        professional_id: selectedProfessional?.id
      })
    });

    const data = await res.json();
    availableSlots = data.available_slots;
  }

  async function checkCustomer() {
    if (customer.phone.length < 10) return;

    const res = await fetch(`/api/v1/public/salon/${slug}/check-customer`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ phone: customer.phone })
    });

    const data = await res.json();
    if (data.exists) {
      customer.name = data.customer.name;
      customer.email = data.customer.email;
    }
  }

  async function createAppointment() {
    const res = await fetch(`/api/v1/public/salon/${slug}/appointments`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        service_id: selectedService.id,
        professional_id: selectedProfessional?.id,
        appointment_date: appointmentDate,
        appointment_time: selectedTime,
        customer
      })
    });

    if (res.ok) {
      const appointment = await res.json();
      alert(`Agendamento confirmado para ${appointment.appointment_date} às ${appointment.appointment_time}!`);
    } else {
      alert('Erro ao criar agendamento');
    }
  }
</script>

{#if salon}
  <h1>{salon.name}</h1>
  <p>{salon.address}</p>

  <!-- Step 1: Escolher Serviço -->
  <h2>Escolha um serviço</h2>
  {#each salon.services as service}
    <button on:click={() => selectService(service)}>
      {service.name} - R$ {service.price}
    </button>
  {/each}

  <!-- Step 2: Escolher Profissional (se permitido) -->
  {#if professionals.length > 0}
    <h2>Escolha um profissional</h2>
    {#each professionals as pro}
      <button on:click={() => (selectedProfessional = pro)}>
        {pro.name}
      </button>
    {/each}
  {/if}

  <!-- Step 3: Escolher Data -->
  {#if selectedService}
    <h2>Data do agendamento</h2>
    <input type="date" bind:value={appointmentDate} on:change={loadAvailability} />
  {/if}

  <!-- Step 4: Escolher Horário -->
  {#if availableSlots.length > 0}
    <h2>Horário disponível</h2>
    {#each availableSlots as slot}
      <button on:click={() => (selectedTime = slot.time)}>
        {slot.time}
      </button>
    {/each}
  {/if}

  <!-- Step 5: Dados do Cliente -->
  {#if selectedTime}
    <h2>Seus dados</h2>
    <input type="tel" bind:value={customer.phone} on:blur={checkCustomer} placeholder="Telefone" />
    <input type="text" bind:value={customer.name} placeholder="Nome" />
    <input type="email" bind:value={customer.email} placeholder="Email (opcional)" />

    <button on:click={createAppointment}>Confirmar Agendamento</button>
  {/if}
{/if}
```

---

## Troubleshooting

### Slot not available (409)

**Problema:** Horário escolhido já foi ocupado.

**Solução:**
- Recarregar disponibilidade: POST /availability
- Cliente escolhe outro horário

### Professional does not provide service

**Problema:** Profissional escolhido não faz o serviço.

**Solução:**
- Usar GET /services/{service_id}/professionals
- Permitir apenas profissionais válidos

### Cannot update CANCELLED appointment

**Problema:** Tentou reagendar agendamento cancelado.

**Solução:**
- Criar novo agendamento em vez de atualizar
- POST /appointments (novo)

### Appointment in the past

**Problema:** Data de agendamento é passada.

**Solução:**
- Validar no frontend: `date >= new Date()`
- Não permitir seleção de datas passadas
