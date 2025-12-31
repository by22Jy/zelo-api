# Professional Breaks

Gerenciamento de intervalos e folgas dos profissionais.

**Router Prefix:** `/api/v1/professionals/me/breaks`
**Tag:** Professional Breaks
**Autenticação:** Obrigatória (JWT Token)

---

## Visão Geral

Professional Breaks permitem que profissionais definam períodos em que não estarão disponíveis para agendamentos:

- **RECURRING** (Recorrente): Intervalo que se repete toda semana no mesmo dia (ex: almoço de segunda a sexta, 12:00-13:00)
- **PONCTUAL** (Pontual): Intervalo específico em uma data exata (ex: dentista dia 28/12, 14:00-16:00)

**Importante:** O salão deve permitir intervalos customizados (`allow_custom_breaks = true`) ou o profissional deve ser OWNER.

---

## Endpoints

### POST `/professionals/me/breaks/recurring`

Cria um intervalo recorrente (semanal, mesmo dia).

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional
**Restrição:** Salão deve permitir custom breaks OU profissional deve ser OWNER

#### Request Body

```json
{
  "day_of_week": 0,
  "start_time": "12:00",
  "end_time": "13:00",
  "reason": "Almoço"
}
```

#### Campos

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| day_of_week | integer | Sim | Dia da semana (0-6: 0=Monday, 6=Sunday) |
| start_time | string | Sim | Hora de início (HH:MM) |
| end_time | string | Sim | Hora de término (HH:MM) |
| reason | string | Não | Motivo do intervalo |

#### Validações

- Salão deve permitir custom breaks (exceto OWNER)
- `end_time` > `start_time`
- Não pode sobrepor outros breaks do mesmo dia
- Não pode conflitar com agendamentos confirmados
- `day_of_week` deve estar entre 0-6

#### Response (201 Created)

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

#### Exemplo de Uso

```bash
# Almoço toda segunda, 12:00-13:00
curl -X POST "http://localhost:8000/api/v1/professionals/me/breaks/recurring" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "day_of_week": 0,
    "start_time": "12:00",
    "end_time": "13:00",
    "reason": "Almoço"
  }'
```

---

### POST `/professionals/me/breaks/ponctual`

Cria um intervalo pontual (data específica).

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional
**Restrição:** Salão deve permitir custom breaks OU profissional deve ser OWNER

#### Request Body

```json
{
  "break_date": "2025-12-28",
  "start_time": "14:00",
  "end_time": "16:00",
  "reason": "Consulta médica"
}
```

#### Campos

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| break_date | date | Sim | Data do intervalo (YYYY-MM-DD) |
| start_time | string | Sim | Hora de início (HH:MM) |
| end_time | string | Sim | Hora de término (HH:MM) |
| reason | string | Não | Motivo do intervalo |

#### Validações

- Salão deve permitir custom breaks (exceto OWNER)
- `break_date` não pode ser no passado
- `end_time` > `start_time`
- Não pode conflitar com agendamentos confirmados nesta data
- Não pode sobrepor outros breaks na mesma data

#### Response (201 Created)

```json
{
  "id": 2,
  "break_type": "PONCTUAL",
  "day_of_week": null,
  "break_date": "2025-12-28",
  "start_time": "14:00",
  "end_time": "16:00",
  "reason": "Consulta médica",
  "is_active": true,
  "professional_id": 1
}
```

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/professionals/me/breaks/ponctual" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "break_date": "2025-12-28",
    "start_time": "14:00",
    "end_time": "16:00",
    "reason": "Consulta médica"
  }'
```

---

### GET `/professionals/me/breaks/`

Lista todos os intervalos (recorrentes e pontuais).

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional

#### Query Parameters

| Parâmetro | Tipo | Obrigatório | Padrão | Descrição |
|-----------|------|-------------|--------|-----------|
| include_inactive | boolean | Não | false | Incluir intervalos inativos |

#### Response (200 OK)

```json
{
  "total": 3,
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
    },
    {
      "id": 2,
      "break_type": "PONCTUAL",
      "day_of_week": null,
      "break_date": "2025-12-28",
      "start_time": "14:00",
      "end_time": "16:00",
      "reason": "Consulta médica",
      "is_active": true,
      "professional_id": 1
    }
  ]
}
```

#### Exemplo de Uso

```bash
# Apenas ativos
curl -X GET "http://localhost:8000/api/v1/professionals/me/breaks/" \
  -H "Authorization: Bearer {token}"

# Incluindo inativos
curl -X GET "http://localhost:8000/api/v1/professionals/me/breaks/?include_inactive=true" \
  -H "Authorization: Bearer {token}"
```

---

### PUT `/professionals/me/breaks/{break_id}`

Atualiza um intervalo existente.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Deve ser owner do break

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| break_id | integer | ID do intervalo |

#### Request Body

Todos os campos são opcionais:

```json
{
  "start_time": "12:30",
  "end_time": "13:30",
  "is_active": true,
  "reason": "Almoço estendido"
}
```

#### Campos Imutáveis

- `break_type` - Tipo não pode ser alterado
- `day_of_week` - Dia da semana (para RECURRING)
- `break_date` - Data (para PONCTUAL)

#### Validações

- Não pode sobrepor outros breaks
- Não pode conflitar com agendamentos confirmados
- `end_time` > `start_time`

#### Response (200 OK)

```json
{
  "id": 1,
  "break_type": "RECURRING",
  "day_of_week": 0,
  "break_date": null,
  "start_time": "12:30",
  "end_time": "13:30",
  "reason": "Almoço estendido",
  "is_active": true,
  "professional_id": 1
}
```

#### Exemplo de Uso

```bash
curl -X PUT "http://localhost:8000/api/v1/professionals/me/breaks/1" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "start_time": "12:30",
    "end_time": "13:30"
  }'
```

---

### DELETE `/professionals/me/breaks/{break_id}`

Deleta (soft delete) um intervalo.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Deve ser owner do break

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| break_id | integer | ID do intervalo |

#### Response (204 No Content)

Sem corpo de resposta.

#### Comportamento

- Soft delete: `is_active = false`
- Dados preservados para histórico
- Não aparece em listagens padrão

#### Exemplo de Uso

```bash
curl -X DELETE "http://localhost:8000/api/v1/professionals/me/breaks/1" \
  -H "Authorization: Bearer {token}"
```

---

## Regras de Negócio

### Tipos de Break

#### RECURRING (Recorrente)
- Repete toda semana no mesmo dia
- Usa `day_of_week` (0-6)
- `break_date` é null
- Exemplo: Almoço toda segunda, 12:00-13:00

#### PONCTUAL (Pontual)
- Ocorre uma vez em data específica
- Usa `break_date` (YYYY-MM-DD)
- `day_of_week` é null
- Exemplo: Dentista dia 28/12, 14:00-16:00

### Permissões

| Tipo de Profissional | Pode Criar Breaks? |
|---------------------|-------------------|
| OWNER | Sim, sempre |
| ADMIN | Sim, se salão permitir custom breaks |
| PROFESSIONAL | Sim, se salão permitir custom breaks |

**Verificação:**
```bash
GET /salons/my-salon
→ Verificar: "allow_custom_breaks": true/false
```

### Validações de Conflito

#### 1. Conflito com Agendamentos
Não pode criar/atualizar break se houver agendamentos CONFIRMED no período:

```
Break desejado: 14:00-16:00 dia 28/12
Agendamento existente: 15:00-16:00 dia 28/12 (CONFIRMED)
→ ERRO: Conflito com agendamento
```

#### 2. Sobreposição de Breaks
Não pode criar break que sobreponha outro break do mesmo profissional:

```
Break 1: 12:00-13:00 (segunda)
Break 2: 12:30-13:30 (segunda)
→ ERRO: Sobreposição de breaks
```

### Cálculo de Disponibilidade

Breaks são subtraídos dos slots disponíveis:

```
Horário de trabalho: 08:00-18:00
Break (almoço): 12:00-13:00

Slots disponíveis:
08:00, 08:30, 09:00, ..., 11:30, [BREAK], 13:00, 13:30, ..., 17:30
```

---

## Fluxos de Trabalho

### Configurar Almoço Diário

```
[Profissional] Criar intervalo de almoço
  ↓
POST /professionals/me/breaks/recurring
  → Segunda a Sexta, 12:00-13:00
  → Criar 5 breaks separados (1 por dia)
  ↓
[Sistema] Valida permissões + conflitos
  ↓
[Sistema] Cria breaks
  ↓
Agendamentos não podem mais ser feitos 12:00-13:00
```

### Marcar Compromisso Específico

```
[Profissional] Tenho dentista dia 28/12
  ↓
POST /professionals/me/breaks/ponctual
  → break_date: "2025-12-28"
  → start_time: "14:00", end_time: "16:00"
  ↓
[Sistema] Verifica agendamentos dia 28/12
  ↓
[Caso 1] Sem conflitos → Cria break
[Caso 2] Agendamento às 15:00 → ERRO 409
  ↓
[Profissional] Deve reagendar cliente antes de criar break
```

### Ajustar Horário de Break

```
[Profissional] Mudar almoço de 12:00-13:00 para 12:30-13:30
  ↓
GET /professionals/me/breaks/
  → Encontra break_id do almoço de segunda
  ↓
PUT /professionals/me/breaks/{id}
  → {"start_time": "12:30", "end_time": "13:30"}
  ↓
[Sistema] Valida conflitos
  ↓
[Sistema] Atualiza break
```

---

## Integração Frontend

### Svelte - Criar Break Recorrente

```svelte
<script>
  import { apiCall } from '$lib/api';

  let breakForm = {
    day_of_week: 0,
    start_time: '12:00',
    end_time: '13:00',
    reason: ''
  };

  const weekDays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

  async function createRecurringBreak() {
    try {
      await apiCall('/professionals/me/breaks/recurring', {
        method: 'POST',
        body: JSON.stringify(breakForm)
      });
      alert('Intervalo recorrente criado!');
    } catch (error) {
      alert('Erro: ' + error.message);
    }
  }
</script>

<h3>Novo Intervalo Recorrente</h3>
<form on:submit|preventDefault={createRecurringBreak}>
  <label>
    Dia da Semana:
    <select bind:value={breakForm.day_of_week}>
      {#each weekDays as day, index}
        <option value={index}>{day}</option>
      {/each}
    </select>
  </label>

  <label>
    Início:
    <input type="time" bind:value={breakForm.start_time} />
  </label>

  <label>
    Término:
    <input type="time" bind:value={breakForm.end_time} />
  </label>

  <label>
    Motivo (opcional):
    <input type="text" bind:value={breakForm.reason} placeholder="Ex: Almoço" />
  </label>

  <button type="submit">Criar Intervalo</button>
</form>
```

### Svelte - Criar Break Pontual

```svelte
<script>
  import { apiCall } from '$lib/api';

  let ponctualBreak = {
    break_date: '',
    start_time: '',
    end_time: '',
    reason: ''
  };

  async function createPonctualBreak() {
    try {
      await apiCall('/professionals/me/breaks/ponctual', {
        method: 'POST',
        body: JSON.stringify(ponctualBreak)
      });
      alert('Intervalo pontual criado!');
      // Reset form
      ponctualBreak = { break_date: '', start_time: '', end_time: '', reason: '' };
    } catch (error) {
      if (error.status === 409) {
        alert('Conflito com agendamento existente! Reagende o cliente primeiro.');
      } else {
        alert('Erro: ' + error.message);
      }
    }
  }
</script>

<h3>Novo Compromisso / Folga</h3>
<form on:submit|preventDefault={createPonctualBreak}>
  <label>
    Data:
    <input
      type="date"
      bind:value={ponctualBreak.break_date}
      min={new Date().toISOString().split('T')[0]}
      required
    />
  </label>

  <label>
    Início:
    <input type="time" bind:value={ponctualBreak.start_time} required />
  </label>

  <label>
    Término:
    <input type="time" bind:value={ponctualBreak.end_time} required />
  </label>

  <label>
    Motivo:
    <input type="text" bind:value={ponctualBreak.reason} placeholder="Ex: Dentista" />
  </label>

  <button type="submit">Criar</button>
</form>
```

### Svelte - Listar Breaks

```svelte
<script>
  import { onMount } from 'svelte';
  import { apiCall } from '$lib/api';

  let breaks = [];
  let loading = true;

  onMount(async () => {
    const response = await apiCall('/professionals/me/breaks/');
    breaks = response.breaks;
    loading = false;
  });

  async function deleteBreak(id) {
    if (confirm('Remover este intervalo?')) {
      await apiCall(`/professionals/me/breaks/${id}`, { method: 'DELETE' });
      breaks = breaks.filter(b => b.id !== id);
    }
  }
</script>

<h2>Meus Intervalos</h2>

{#if loading}
  <p>Carregando...</p>
{:else}
  <div class="breaks-list">
    <h3>Recorrentes</h3>
    {#each breaks.filter(b => b.break_type === 'RECURRING') as break_item}
      <div class="break-card">
        <strong>Dia {break_item.day_of_week}</strong><br />
        {break_item.start_time} - {break_item.end_time}<br />
        {#if break_item.reason}
          <em>{break_item.reason}</em>
        {/if}
        <button on:click={() => deleteBreak(break_item.id)}>Remover</button>
      </div>
    {/each}

    <h3>Pontuais</h3>
    {#each breaks.filter(b => b.break_type === 'PONCTUAL') as break_item}
      <div class="break-card">
        <strong>{break_item.break_date}</strong><br />
        {break_item.start_time} - {break_item.end_time}<br />
        {#if break_item.reason}
          <em>{break_item.reason}</em>
        {/if}
        <button on:click={() => deleteBreak(break_item.id)}>Remover</button>
      </div>
    {/each}
  </div>
{/if}
```

---

## Troubleshooting

### Erro: Custom breaks not allowed

**Erro:** 403 Forbidden - "Salon does not allow custom breaks"

**Solução:**
- Apenas OWNER pode criar breaks se salão não permitir
- Pedir ao OWNER para habilitar: PUT /salons/my-salon `{"allow_custom_breaks": true}`
- Ou OWNER cria breaks manualmente para profissionais

### Erro: Conflict with existing appointment

**Erro:** 409 Conflict - "Break conflicts with confirmed appointment"

**Solução:**
```
1. GET /appointments?appointment_date=2025-12-28
   → Ver agendamentos neste dia
2. PATCH /appointments/{id}/status
   → Remarcar ou cancelar agendamento
3. Tentar criar break novamente
```

### Break no passado

**Erro:** 400 Bad Request - "Break date cannot be in the past"

**Solução:**
- Breaks pontuais só podem ser criados para datas futuras
- Para histórico, não há necessidade de criar breaks passados

### Como criar almoço de segunda a sexta?

**Solução:** Criar 5 breaks separados (1 para cada dia):

```bash
for day in 0 1 2 3 4; do
  curl -X POST "/professionals/me/breaks/recurring" \
    -d "{\"day_of_week\": $day, \"start_time\": \"12:00\", \"end_time\": \"13:00\", \"reason\": \"Almoço\"}"
done
```

Ou usar interface do frontend para criar múltiplos.

### Como remover break definitivamente?

**Resposta:** DELETE faz soft delete.

```bash
DELETE /professionals/me/breaks/{id}
→ is_active = false (preservado no banco)
```

Para hard delete, seria necessário SQL direto (não recomendado).
