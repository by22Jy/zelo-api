# Work Schedules

Gerenciamento de horários de trabalho dos profissionais.

**Router Prefix:** `/api/v1/work-schedules`
**Tag:** Horários de Trabalho
**Autenticação:** Obrigatória (JWT Token)

---

## Visão Geral

Work Schedules definem os dias e horários que um profissional está disponível para trabalhar. São a base para o cálculo de disponibilidade de agendamentos.

**Conceitos:**
- Cada profissional pode ter até **7 schedules** (1 por dia da semana)
- Dias são representados por números: **0 = Monday, 1 = Tuesday, ..., 6 = Sunday**
- Horários são definidos em formato 24h (HH:MM)
- `is_available = false` marca dia como folga

---

## Endpoints

### POST `/work-schedules/`

Cria um horário de trabalho para o profissional autenticado.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional

#### Request Body

```json
{
  "day_of_week": 0,
  "start_time": "08:00",
  "end_time": "18:00",
  "is_available": true
}
```

#### Campos

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| day_of_week | integer | Sim | Dia da semana (0-6: 0=Monday, 6=Sunday) |
| start_time | string | Sim | Hora de início (HH:MM) |
| end_time | string | Sim | Hora de término (HH:MM) |
| is_available | boolean | Não (default: true) | Se está disponível neste dia |

#### Validações

- `day_of_week` deve estar entre 0 e 6
- `end_time` deve ser maior que `start_time`
- Não pode ter duplicatas (mesmo profissional + mesmo dia)
- Formato de tempo: HH:MM (ex: "08:00", "18:30")

#### Response (201 Created)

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

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/work-schedules/" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "day_of_week": 0,
    "start_time": "08:00",
    "end_time": "18:00",
    "is_available": true
  }'
```

---

### POST `/work-schedules/bulk`

Cria múltiplos horários de uma vez (até 7, um por dia da semana).

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional

#### Request Body

```json
{
  "schedules": [
    {
      "day_of_week": 0,
      "start_time": "08:00",
      "end_time": "18:00",
      "is_available": true
    },
    {
      "day_of_week": 1,
      "start_time": "08:00",
      "end_time": "18:00",
      "is_available": true
    }
  ]
}
```

#### Validações

- Máximo de 7 schedules (1 por dia da semana)
- Não pode ter dias duplicados
- Todas as validações de criação individual aplicam-se

#### Response (201 Created)

```json
[
  {
    "id": 1,
    "day_of_week": 0,
    "start_time": "08:00",
    "end_time": "18:00",
    "is_available": true,
    "professional_id": 1
  },
  {
    "id": 2,
    "day_of_week": 1,
    "start_time": "08:00",
    "end_time": "18:00",
    "is_available": true,
    "professional_id": 1
  }
]
```

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/work-schedules/bulk" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "schedules": [
      {"day_of_week": 0, "start_time": "08:00", "end_time": "18:00", "is_available": true},
      {"day_of_week": 1, "start_time": "08:00", "end_time": "18:00", "is_available": true},
      {"day_of_week": 2, "start_time": "08:00", "end_time": "18:00", "is_available": true},
      {"day_of_week": 3, "start_time": "08:00", "end_time": "18:00", "is_available": true},
      {"day_of_week": 4, "start_time": "08:00", "end_time": "18:00", "is_available": true}
    ]
  }'
```

**Caso de Uso:** Configuração inicial de horários do profissional.

---

### GET `/work-schedules/me`

Lista todos os horários do profissional autenticado.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional

#### Response (200 OK)

```json
[
  {
    "id": 1,
    "day_of_week": 0,
    "start_time": "08:00",
    "end_time": "18:00",
    "is_available": true,
    "professional_id": 1
  },
  {
    "id": 2,
    "day_of_week": 1,
    "start_time": "08:00",
    "end_time": "18:00",
    "is_available": true,
    "professional_id": 1
  }
]
```

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/work-schedules/me" \
  -H "Authorization: Bearer {token}"
```

---

### GET `/work-schedules/me/week`

Retorna visão de semana completa dos horários.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional

#### Response (200 OK)

```json
{
  "0": {
    "day_of_week": 0,
    "day_name": "Monday",
    "start_time": "08:00",
    "end_time": "18:00",
    "is_available": true
  },
  "1": {
    "day_of_week": 1,
    "day_name": "Tuesday",
    "start_time": "08:00",
    "end_time": "18:00",
    "is_available": true
  },
  "2": {
    "day_of_week": 2,
    "day_name": "Wednesday",
    "start_time": "08:00",
    "end_time": "18:00",
    "is_available": true
  },
  "6": {
    "day_of_week": 6,
    "day_name": "Sunday",
    "start_time": null,
    "end_time": null,
    "is_available": false
  }
}
```

**Comportamento:** Dias sem schedule definido aparecem com `is_available: false` e times null.

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/work-schedules/me/week" \
  -H "Authorization: Bearer {token}"
```

---

### GET `/work-schedules/me/day/{day_of_week}`

Retorna horário de um dia específico.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| day_of_week | integer | Dia da semana (0-6) |

#### Response (200 OK)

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

#### Response (404 Not Found)

Quando não há schedule definido para o dia.

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/work-schedules/me/day/0" \
  -H "Authorization: Bearer {token}"
```

---

### GET `/work-schedules/me/summary`

Retorna resumo formatado da semana.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional

#### Response (200 OK)

```json
{
  "0": "Monday: 08:00-18:00",
  "1": "Tuesday: 08:00-18:00",
  "2": "Wednesday: 08:00-18:00",
  "3": "Thursday: 08:00-18:00",
  "4": "Friday: 08:00-18:00",
  "5": "Saturday: Off",
  "6": "Sunday: Off"
}
```

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/work-schedules/me/summary" \
  -H "Authorization: Bearer {token}"
```

**Caso de Uso:** Exibir agenda da semana de forma legível no dashboard.

---

### GET `/work-schedules/me/available-slots/{day_of_week}`

Retorna slots de tempo disponíveis para agendamento em um dia específico.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| day_of_week | integer | Dia da semana (0-6) |

#### Query Parameters

| Parâmetro | Tipo | Obrigatório | Padrão | Descrição |
|-----------|------|-------------|--------|-----------|
| slot_duration | integer | Não | 30 | Duração do slot em minutos |

#### Response (200 OK)

```json
{
  "available_slots": [
    {"time": "08:00", "end_time": "08:30"},
    {"time": "08:30", "end_time": "09:00"},
    {"time": "09:00", "end_time": "09:30"},
    {"time": "09:30", "end_time": "10:00"}
  ],
  "total_slots": 20
}
```

#### Exemplo de Uso

```bash
# Slots de 30 minutos (padrão)
curl -X GET "http://localhost:8000/api/v1/work-schedules/me/available-slots/0" \
  -H "Authorization: Bearer {token}"

# Slots de 60 minutos
curl -X GET "http://localhost:8000/api/v1/work-schedules/me/available-slots/0?slot_duration=60" \
  -H "Authorization: Bearer {token}"
```

**Caso de Uso:** Exibir grid de horários disponíveis no calendário.

---

### GET `/work-schedules/professional/{professional_id}`

Lista horários de outro profissional (admin function).

**Autenticação:** Sim
**Autorização:** OWNER/ADMIN podem ver qualquer profissional, profissionais regulares apenas os próprios

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| professional_id | integer | ID do profissional |

#### Response (200 OK)

```json
[
  {
    "id": 5,
    "day_of_week": 0,
    "start_time": "09:00",
    "end_time": "17:00",
    "is_available": true,
    "professional_id": 3
  }
]
```

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/work-schedules/professional/3" \
  -H "Authorization: Bearer {token}"
```

---

### PUT `/work-schedules/{schedule_id}`

Atualiza um horário existente.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Deve ser owner do schedule

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| schedule_id | integer | ID do schedule |

#### Request Body

Todos os campos são opcionais:

```json
{
  "start_time": "09:00",
  "end_time": "17:00",
  "is_available": true
}
```

**Campos Imutáveis:** `day_of_week`, `professional_id`

#### Response (200 OK)

```json
{
  "id": 1,
  "day_of_week": 0,
  "start_time": "09:00",
  "end_time": "17:00",
  "is_available": true,
  "professional_id": 1
}
```

#### Exemplo de Uso

```bash
curl -X PUT "http://localhost:8000/api/v1/work-schedules/1" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "start_time": "09:00",
    "end_time": "17:00"
  }'
```

---

### PATCH `/work-schedules/{schedule_id}/toggle-availability`

Alterna disponibilidade (marca dia como off/on).

**Autenticação:** Sim (qualquer professional)
**Autorização:** Deve ser owner do schedule

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| schedule_id | integer | ID do schedule |

#### Response (200 OK)

```json
{
  "id": 1,
  "day_of_week": 6,
  "start_time": "08:00",
  "end_time": "18:00",
  "is_available": false,
  "professional_id": 1
}
```

#### Comportamento

- `is_available = true` → `is_available = false`
- `is_available = false` → `is_available = true`

#### Exemplo de Uso

```bash
curl -X PATCH "http://localhost:8000/api/v1/work-schedules/1/toggle-availability" \
  -H "Authorization: Bearer {token}"
```

**Caso de Uso:** Marcar/desmarcar dia como folga rapidamente.

---

### DELETE `/work-schedules/{schedule_id}`

Deleta um horário específico.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Deve ser owner do schedule

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| schedule_id | integer | ID do schedule |

#### Response (204 No Content)

Sem corpo de resposta.

#### Exemplo de Uso

```bash
curl -X DELETE "http://localhost:8000/api/v1/work-schedules/1" \
  -H "Authorization: Bearer {token}"
```

---

### DELETE `/work-schedules/me/all`

Deleta todos os horários do profissional autenticado.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional

#### Response (200 OK)

```json
{
  "message": "All work schedules deleted successfully",
  "deleted_count": 5
}
```

#### Exemplo de Uso

```bash
curl -X DELETE "http://localhost:8000/api/v1/work-schedules/me/all" \
  -H "Authorization: Bearer {token}"
```

**Caso de Uso:** Resetar agenda completamente para reconfigurar.

---

### POST `/work-schedules/professional/{professional_id}`

Cria horário para outro profissional (admin function).

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| professional_id | integer | ID do profissional |

#### Request Body

```json
{
  "day_of_week": 0,
  "start_time": "08:00",
  "end_time": "18:00",
  "is_available": true
}
```

#### Response (201 Created)

```json
{
  "id": 10,
  "day_of_week": 0,
  "start_time": "08:00",
  "end_time": "18:00",
  "is_available": true,
  "professional_id": 3
}
```

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/work-schedules/professional/3" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "day_of_week": 0,
    "start_time": "08:00",
    "end_time": "18:00",
    "is_available": true
  }'
```

---

### DELETE `/work-schedules/professional/{professional_id}/all`

Deleta todos os horários de outro profissional (admin function).

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| professional_id | integer | ID do profissional |

#### Response (200 OK)

```json
{
  "message": "All work schedules deleted successfully for professional 3",
  "deleted_count": 5
}
```

#### Exemplo de Uso

```bash
curl -X DELETE "http://localhost:8000/api/v1/work-schedules/professional/3/all" \
  -H "Authorization: Bearer {token}"
```

---

## Regras de Negócio

### Dias da Semana

Mapeamento de `day_of_week`:

| Número | Dia |
|--------|-----|
| 0 | Monday (Segunda) |
| 1 | Tuesday (Terça) |
| 2 | Wednesday (Quarta) |
| 3 | Thursday (Quinta) |
| 4 | Friday (Sexta) |
| 5 | Saturday (Sábado) |
| 6 | Sunday (Domingo) |

### Horários

- Formato 24 horas: "HH:MM"
- Exemplos válidos: "08:00", "14:30", "18:00", "23:59"
- `end_time` deve ser sempre maior que `start_time`

### Disponibilidade

- `is_available = true`: Profissional trabalha neste dia
- `is_available = false`: Dia de folga (off)
- Mesmo com `is_available = false`, start/end times são preservados

### Cálculo de Slots

```
Horário: 08:00-18:00 (10 horas = 600 minutos)
Slot: 30 minutos

Total de slots = 600 / 30 = 20 slots
Slots: 08:00, 08:30, 09:00, ..., 17:30
```

---

## Fluxos de Trabalho

### Configuração Inicial de Horários

```
[Novo Profissional] Primeiro acesso
  ↓
POST /work-schedules/bulk
  → Segunda a Sexta: 08:00-18:00
  → Sábado/Domingo: Off (não envia schedules)
  ↓
[Sistema] Cria 5 schedules
  ↓
GET /work-schedules/me/week
  → Verifica configuração
```

### Ajustar Horário de Um Dia

```
[Profissional] Alterar horário de segunda
  ↓
GET /work-schedules/me/day/0
  → Pega schedule atual
  ↓
PUT /work-schedules/{id}
  → {"start_time": "09:00", "end_time": "17:00"}
  ↓
[Sistema] Atualiza horário
```

### Marcar Dia como Folga

```
[Profissional] Não quero trabalhar sábado
  ↓
GET /work-schedules/me/day/5
  → schedule_id = 5
  ↓
PATCH /work-schedules/5/toggle-availability
  → is_available = false
  ↓
[Sistema] Sábado marcado como off
```

---

## Integração Frontend

### Svelte - Configurador de Horários Semanal

```svelte
<script>
  import { onMount } from 'svelte';
  import { apiCall } from '$lib/api';

  const weekDays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

  let schedules = {};
  let loading = true;

  onMount(async () => {
    schedules = await apiCall('/work-schedules/me/week');
    loading = false;
  });

  async function saveSchedule(dayOfWeek) {
    const schedule = schedules[dayOfWeek];

    if (schedule.id) {
      // Update existing
      await apiCall(`/work-schedules/${schedule.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          start_time: schedule.start_time,
          end_time: schedule.end_time,
          is_available: schedule.is_available
        })
      });
    } else {
      // Create new
      const created = await apiCall('/work-schedules/', {
        method: 'POST',
        body: JSON.stringify({
          day_of_week: dayOfWeek,
          start_time: schedule.start_time,
          end_time: schedule.end_time,
          is_available: schedule.is_available
        })
      });
      schedule.id = created.id;
    }
    alert('Horário salvo!');
  }
</script>

<h2>Horários de Trabalho</h2>

{#if loading}
  <p>Carregando...</p>
{:else}
  <div class="week-grid">
    {#each Object.keys(schedules) as dayIndex}
      {@const schedule = schedules[dayIndex]}
      <div class="day-card">
        <h3>{schedule.day_name}</h3>

        <label>
          <input type="checkbox" bind:checked={schedule.is_available} />
          Trabalhar neste dia
        </label>

        {#if schedule.is_available}
          <div class="time-inputs">
            <label>
              Início:
              <input type="time" bind:value={schedule.start_time} />
            </label>

            <label>
              Término:
              <input type="time" bind:value={schedule.end_time} />
            </label>
          </div>
        {/if}

        <button on:click={() => saveSchedule(dayIndex)}>Salvar</button>
      </div>
    {/each}
  </div>
{/if}
```

---

## Troubleshooting

### Erro: Duplicate schedule for day

**Problema:** Tentou criar schedule para dia que já tem.

**Solução:**
- Verificar com GET /work-schedules/me
- Usar PUT para atualizar schedule existente
- Ou DELETE + POST para recriar

### end_time deve ser maior que start_time

**Problema:** Horários invertidos ou iguais.

**Solução:**
- Verificar ordem: start < end
- Não pode: "18:00" - "08:00"
- Não pode: "12:00" - "12:00"

### Como configurar horários diferentes por dia?

**Resposta:** Cada dia é independente.

```bash
# Segunda: 08:00-18:00
POST /work-schedules/ {"day_of_week": 0, "start_time": "08:00", "end_time": "18:00"}

# Terça: 09:00-17:00
POST /work-schedules/ {"day_of_week": 1, "start_time": "09:00", "end_time": "17:00"}
```

### Como marcar folga permanente (ex: domingo sempre off)?

**Opção 1:** Não criar schedule para domingo (dia sem schedule = off)

**Opção 2:** Criar schedule com `is_available: false`
```bash
POST /work-schedules/
{
  "day_of_week": 6,
  "start_time": "00:00",
  "end_time": "23:59",
  "is_available": false
}
```
