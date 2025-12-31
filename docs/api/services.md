# Services

Gerenciamento de serviços oferecidos pelo salão.

**Router Prefix:** `/api/v1/services`
**Tag:** Serviços
**Autenticação:** Obrigatória (JWT Token)

---

## Endpoints

### POST `/services/`

Cria um novo serviço.

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Request Body

```json
{
  "name": "string",
  "description": "string",
  "price": "decimal",
  "duration_minutes": 30
}
```

#### Campos

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| name | string | Sim | Nome do serviço |
| description | string | Não | Descrição detalhada |
| price | decimal | Sim | Preço em reais (ex: 50.00) |
| duration_minutes | integer | Sim | Duração em minutos (ex: 30, 45, 60) |

#### Response (201 Created)

```json
{
  "id": 1,
  "name": "Corte Masculino",
  "description": "Corte de cabelo masculino com acabamento",
  "price": "35.00",
  "duration_minutes": 30,
  "is_active": true,
  "salon_id": 1
}
```

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/services/" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Corte Masculino",
    "description": "Corte de cabelo masculino com acabamento",
    "price": "35.00",
    "duration_minutes": 30
  }'
```

---

### GET `/services/`

Lista todos os serviços do salão.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Todos do mesmo salão

#### Query Parameters

| Parâmetro | Tipo | Obrigatório | Padrão | Descrição |
|-----------|------|-------------|--------|-----------|
| include_inactive | boolean | Não | false | Incluir serviços inativos |

#### Response (200 OK)

```json
[
  {
    "id": 1,
    "name": "Corte Masculino",
    "description": "Corte de cabelo masculino com acabamento",
    "price": "35.00",
    "duration_minutes": 30,
    "is_active": true,
    "salon_id": 1
  },
  {
    "id": 2,
    "name": "Coloração Completa",
    "description": "Coloração de todo o cabelo",
    "price": "120.00",
    "duration_minutes": 90,
    "is_active": true,
    "salon_id": 1
  }
]
```

#### Exemplo de Uso

```bash
# Apenas ativos
curl -X GET "http://localhost:8000/api/v1/services/" \
  -H "Authorization: Bearer {token}"

# Incluindo inativos
curl -X GET "http://localhost:8000/api/v1/services/?include_inactive=true" \
  -H "Authorization: Bearer {token}"
```

---

### GET `/services/{service_id}`

Retorna detalhes de um serviço específico.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Serviço deve pertencer ao salão do profissional

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| service_id | integer | ID do serviço |

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Corte Masculino",
  "description": "Corte de cabelo masculino com acabamento",
  "price": "35.00",
  "duration_minutes": 30,
  "is_active": true,
  "salon_id": 1
}
```

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/services/1" \
  -H "Authorization: Bearer {token}"
```

---

### PUT `/services/{service_id}`

Atualiza um serviço existente.

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| service_id | integer | ID do serviço a atualizar |

#### Request Body

Todos os campos são opcionais:

```json
{
  "name": "string",
  "description": "string",
  "price": "decimal",
  "duration_minutes": 45,
  "is_active": true
}
```

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Corte Masculino Premium",
  "description": "Corte de cabelo masculino com acabamento e barba",
  "price": "50.00",
  "duration_minutes": 45,
  "is_active": true,
  "salon_id": 1
}
```

#### Exemplo de Uso

```bash
curl -X PUT "http://localhost:8000/api/v1/services/1" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "price": "50.00",
    "duration_minutes": 45
  }'
```

---

### PATCH `/services/{service_id}`

Atualização parcial de serviço (mesmo comportamento que PUT).

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Exemplo de Uso

```bash
curl -X PATCH "http://localhost:8000/api/v1/services/1" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "price": "55.00"
  }'
```

---

### POST `/services/{service_id}/deactivate`

Desativa um serviço (soft delete).

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| service_id | integer | ID do serviço a desativar |

#### Response (204 No Content)

Sem corpo de resposta.

#### Comportamento

- Serviço fica invisível para novos agendamentos
- Agendamentos existentes permanecem
- Dados são preservados (soft delete)
- Pode ser reativado via PUT com `is_active: true`

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/services/1/deactivate" \
  -H "Authorization: Bearer {token}"
```

---

### POST `/services/assign-to-professional/{professional_id}`

Vincula serviços a um profissional (substitui vínculos existentes).

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| professional_id | integer | ID do profissional |

#### Request Body

```json
{
  "service_ids": [1, 2, 3]
}
```

| Campo | Tipo | Descrição |
|-------|------|-----------|
| service_ids | array[integer] | Lista de IDs de serviços |

**Importante:** Esta operação **substitui** todos os vínculos existentes. Se passar lista vazia `[]`, remove todos os serviços do profissional.

#### Response (200 OK)

Retorna a lista de serviços atribuídos:

```json
[
  {
    "id": 1,
    "name": "Corte Masculino",
    "description": "Corte de cabelo masculino com acabamento",
    "price": "35.00",
    "duration_minutes": 30,
    "is_active": true,
    "salon_id": 1
  },
  {
    "id": 2,
    "name": "Barba",
    "description": "Barba completa",
    "price": "25.00",
    "duration_minutes": 20,
    "is_active": true,
    "salon_id": 1
  }
]
```

#### Exemplo de Uso

```bash
# Atribuir serviços 1 e 2 ao profissional 3
curl -X POST "http://localhost:8000/api/v1/services/assign-to-professional/3" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "service_ids": [1, 2]
  }'

# Remover todos os serviços do profissional
curl -X POST "http://localhost:8000/api/v1/services/assign-to-professional/3" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "service_ids": []
  }'
```

---

### GET `/services/by-professional/{professional_id}`

Retorna os serviços que um profissional pode executar.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Profissional deve pertencer ao mesmo salão

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| professional_id | integer | ID do profissional |

#### Response (200 OK)

```json
[
  {
    "id": 1,
    "name": "Corte Masculino",
    "description": "Corte de cabelo masculino com acabamento",
    "price": "35.00",
    "duration_minutes": 30,
    "is_active": true,
    "salon_id": 1
  }
]
```

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/services/by-professional/3" \
  -H "Authorization: Bearer {token}"
```

**Caso de Uso:** Frontend exibe quais serviços um profissional específico pode realizar.

---

## Regras de Negócio

### Vinculação Profissional-Serviço

- Um profissional pode executar **múltiplos serviços**
- Um serviço pode ser executado por **múltiplos profissionais**
- Relacionamento N:N através da tabela `professional_services`

### Preços e Duração

- **Preço:** Armazenado em decimal (ex: 35.00, 120.50)
- **Duração:** Sempre em minutos inteiros
- **Durações comuns:** 15, 20, 30, 45, 60, 90, 120 minutos

### Soft Delete

- Serviços nunca são deletados permanentemente
- `is_active = false` marca como inativo
- Serviços inativos:
  - Não aparecem em listagens padrão
  - Não podem ser usados em novos agendamentos
  - Agendamentos existentes permanecem válidos

---

## Fluxos de Trabalho

### Cadastrar Novo Serviço

```
[OWNER/ADMIN] Login
  ↓
POST /services/
  → name, description, price, duration
  ↓
[Sistema] Cria serviço ativo
  ↓
POST /services/assign-to-professional/{id}
  → Vincula aos profissionais que o executam
```

### Configurar Serviços de um Profissional

```
[OWNER/ADMIN] Gerenciar equipe
  ↓
GET /services/
  → Lista todos os serviços disponíveis
  ↓
GET /services/by-professional/{id}
  → Vê serviços atuais do profissional
  ↓
POST /services/assign-to-professional/{id}
  → service_ids: [1, 3, 5]
  → Atribui serviços selecionados
```

### Ajustar Preços

```
[OWNER/ADMIN] Dashboard
  ↓
GET /services/
  → Lista serviços
  ↓
PUT /services/{id}
  → { "price": "novo_preco" }
  ↓
[Sistema] Atualiza preço
  → Agendamentos futuros usam novo preço
  → Agendamentos passados mantêm preço original
```

---

## Integração Frontend

### Svelte - Lista de Serviços

```svelte
<script>
  import { onMount } from 'svelte';
  import { apiCall } from '$lib/api';

  let services = [];
  let loading = true;

  onMount(async () => {
    services = await apiCall('/services/');
    loading = false;
  });

  async function deactivateService(id) {
    if (confirm('Desativar este serviço?')) {
      await apiCall(`/services/${id}/deactivate`, { method: 'POST' });
      services = services.filter(s => s.id !== id);
    }
  }
</script>

<h2>Serviços</h2>

{#if loading}
  <p>Carregando...</p>
{:else}
  <table>
    <thead>
      <tr>
        <th>Serviço</th>
        <th>Preço</th>
        <th>Duração</th>
        <th>Ações</th>
      </tr>
    </thead>
    <tbody>
      {#each services as service}
        <tr>
          <td>
            <strong>{service.name}</strong><br />
            <small>{service.description}</small>
          </td>
          <td>R$ {service.price}</td>
          <td>{service.duration_minutes} min</td>
          <td>
            <button on:click={() => editService(service.id)}>Editar</button>
            <button on:click={() => deactivateService(service.id)}>Desativar</button>
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
{/if}
```

### Svelte - Atribuir Serviços a Profissional

```svelte
<script>
  import { onMount } from 'svelte';
  import { apiCall } from '$lib/api';

  export let professionalId;

  let allServices = [];
  let assignedServices = [];
  let selectedIds = [];
  let loading = true;

  onMount(async () => {
    [allServices, assignedServices] = await Promise.all([
      apiCall('/services/'),
      apiCall(`/services/by-professional/${professionalId}`)
    ]);

    // Pre-select assigned services
    selectedIds = assignedServices.map(s => s.id);
    loading = false;
  });

  async function saveAssignments() {
    await apiCall(`/services/assign-to-professional/${professionalId}`, {
      method: 'POST',
      body: JSON.stringify({ service_ids: selectedIds })
    });
    alert('Serviços atualizados!');
  }

  function toggleService(id) {
    if (selectedIds.includes(id)) {
      selectedIds = selectedIds.filter(sid => sid !== id);
    } else {
      selectedIds = [...selectedIds, id];
    }
  }
</script>

<h3>Serviços do Profissional</h3>

{#if loading}
  <p>Carregando...</p>
{:else}
  <div class="service-list">
    {#each allServices as service}
      <label>
        <input
          type="checkbox"
          checked={selectedIds.includes(service.id)}
          on:change={() => toggleService(service.id)}
        />
        {service.name} - R$ {service.price} ({service.duration_minutes} min)
      </label>
    {/each}
  </div>

  <button on:click={saveAssignments}>Salvar Atribuições</button>
{/if}
```

---

## Troubleshooting

### Não consigo criar/editar serviço

**Erro:** 403 Forbidden

**Solução:**
- Apenas OWNER ou ADMIN podem gerenciar serviços
- Profissionais regulares não têm permissão

### Serviço não aparece na listagem

**Solução:**
- Serviço pode estar inativo
- Use `?include_inactive=true` para verificar
- Reative via PUT `/services/{id}` com `is_active: true`

### Agendamento falha por serviço

**Erro:** "Professional does not provide this service"

**Solução:**
- Verificar se profissional tem o serviço atribuído
- GET `/services/by-professional/{id}` para confirmar
- Atribuir serviço via POST `/services/assign-to-professional/{id}`

### Como remover todos os serviços de um profissional?

**Solução:**
```bash
POST /services/assign-to-professional/{id}
{
  "service_ids": []
}
```

Passar array vazio remove todos os vínculos.
