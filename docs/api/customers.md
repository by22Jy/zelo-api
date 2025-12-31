# Customers

Gerenciamento de clientes do salão.

**Router Prefix:** `/api/v1/customers`
**Tag:** Clientes
**Autenticação:** Obrigatória (JWT Token)

---

## Endpoints

### POST `/customers/`

Cria um novo cliente.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Qualquer profissional pode criar clientes

#### Request Body

```json
{
  "name": "string",
  "phone": "string",
  "email": "string",
  "birth_date": "YYYY-MM-DD"
}
```

#### Campos

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| name | string | Sim | Nome completo do cliente |
| phone | string | Sim | Telefone (formato: (XX) XXXXX-XXXX) |
| email | string | Não | Email do cliente |
| birth_date | date | Não | Data de nascimento |

#### Validações e Normalização

- **Phone:** Automaticamente normalizado para formato (XX) XXXXX-XXXX
  - Aceita: `11987654321`, `(11) 98765-4321`, `11 98765-4321`
  - Armazena: `(11) 98765-4321`
- **Email:** Validado formato de email
- **Name:** Obrigatório, mínimo 2 caracteres

#### Response (201 Created)

```json
{
  "id": 1,
  "name": "Maria Santos",
  "phone": "(11) 98765-4321",
  "email": "maria@email.com",
  "birth_date": "1990-05-15",
  "is_active": true,
  "salon_id": 1,
  "created_by_id": 2,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-27T10:00:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/customers/" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Maria Santos",
    "phone": "11987654321",
    "email": "maria@email.com",
    "birth_date": "1990-05-15"
  }'
```

---

### GET `/customers/`

Lista todos os clientes do salão.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Todos do mesmo salão

#### Query Parameters

| Parâmetro | Tipo | Obrigatório | Padrão | Descrição |
|-----------|------|-------------|--------|-----------|
| include_inactive | boolean | Não | false | Incluir clientes inativos |

#### Response (200 OK)

```json
[
  {
    "id": 1,
    "name": "Maria Santos",
    "phone": "(11) 98765-4321",
    "email": "maria@email.com",
    "is_active": true
  },
  {
    "id": 2,
    "name": "João Silva",
    "phone": "(11) 91111-2222",
    "email": null,
    "is_active": true
  }
]
```

#### Exemplo de Uso

```bash
# Apenas ativos
curl -X GET "http://localhost:8000/api/v1/customers/" \
  -H "Authorization: Bearer {token}"

# Incluindo inativos
curl -X GET "http://localhost:8000/api/v1/customers/?include_inactive=true" \
  -H "Authorization: Bearer {token}"
```

---

### GET `/customers/{customer_id}`

Retorna detalhes de um cliente específico.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Cliente deve pertencer ao salão

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| customer_id | integer | ID do cliente |

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Maria Santos",
  "phone": "(11) 98765-4321",
  "email": "maria@email.com",
  "birth_date": "1990-05-15",
  "is_active": true,
  "salon_id": 1,
  "created_by_id": 2,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-27T10:00:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/customers/1" \
  -H "Authorization: Bearer {token}"
```

---

### GET `/customers/{customer_id}/details`

Retorna cliente com relacionamentos completos (salão, criador).

**Autenticação:** Sim (qualquer professional)
**Autorização:** Cliente deve pertencer ao salão

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| customer_id | integer | ID do cliente |

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Maria Santos",
  "phone": "(11) 98765-4321",
  "email": "maria@email.com",
  "birth_date": "1990-05-15",
  "is_active": true,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-27T10:00:00Z",
  "salon": {
    "id": 1,
    "name": "Salão Bela Vista"
  },
  "created_by": {
    "id": 2,
    "name": "Ana Silva"
  }
}
```

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/customers/1/details" \
  -H "Authorization: Bearer {token}"
```

**Caso de Uso:** Exibir histórico completo do cliente no frontend.

---

### PUT `/customers/{customer_id}`

Atualiza dados de um cliente.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Cliente deve pertencer ao salão

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| customer_id | integer | ID do cliente |

#### Request Body

Todos os campos são opcionais:

```json
{
  "name": "string",
  "phone": "string",
  "email": "string",
  "birth_date": "YYYY-MM-DD"
}
```

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Maria Santos Silva",
  "phone": "(11) 98765-4321",
  "email": "maria.silva@email.com",
  "birth_date": "1990-05-15",
  "is_active": true,
  "salon_id": 1,
  "created_by_id": 2,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-27T15:30:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X PUT "http://localhost:8000/api/v1/customers/1" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "maria.silva@email.com",
    "name": "Maria Santos Silva"
  }'
```

---

### PATCH `/customers/{customer_id}/deactivate`

Desativa um cliente (soft delete).

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| customer_id | integer | ID do cliente |

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Maria Santos",
  "phone": "(11) 98765-4321",
  "email": "maria@email.com",
  "birth_date": "1990-05-15",
  "is_active": false,
  "salon_id": 1,
  "created_by_id": 2,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-27T16:00:00Z"
}
```

#### Comportamento

- Cliente não aparece em listagens padrão
- Não pode criar novos agendamentos
- Agendamentos existentes permanecem
- Dados preservados (soft delete)

#### Exemplo de Uso

```bash
curl -X PATCH "http://localhost:8000/api/v1/customers/1/deactivate" \
  -H "Authorization: Bearer {token}"
```

---

### PATCH `/customers/{customer_id}/reactivate`

Reativa um cliente desativado.

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| customer_id | integer | ID do cliente |

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Maria Santos",
  "phone": "(11) 98765-4321",
  "email": "maria@email.com",
  "birth_date": "1990-05-15",
  "is_active": true,
  "salon_id": 1,
  "created_by_id": 2,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-27T16:30:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X PATCH "http://localhost:8000/api/v1/customers/1/reactivate" \
  -H "Authorization: Bearer {token}"
```

---

### GET `/customers/phone/{phone}`

Busca cliente por telefone no salão.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Retorna apenas clientes do próprio salão

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| phone | string | Telefone do cliente (qualquer formato) |

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Maria Santos",
  "phone": "(11) 98765-4321",
  "email": "maria@email.com",
  "birth_date": "1990-05-15",
  "is_active": true,
  "salon_id": 1,
  "created_by_id": 2,
  "created_at": "2025-12-27T10:00:00Z",
  "updated_at": "2025-12-27T10:00:00Z"
}
```

#### Response (404 Not Found)

```json
{
  "detail": "Customer not found"
}
```

#### Exemplo de Uso

```bash
# Aceita vários formatos
curl -X GET "http://localhost:8000/api/v1/customers/phone/11987654321" \
  -H "Authorization: Bearer {token}"

curl -X GET "http://localhost:8000/api/v1/customers/phone/(11)%2098765-4321" \
  -H "Authorization: Bearer {token}"
```

**Caso de Uso:** Verificar se cliente já existe antes de criar novo cadastro.

---

## Regras de Negócio

### Cadastro de Cliente

- Cliente pertence a um salão específico
- `created_by_id` registra qual profissional cadastrou
- Telefone é usado como identificador principal
- Email é opcional

### Normalização de Telefone

O sistema normaliza automaticamente telefones para o formato `(XX) XXXXX-XXXX`:

```
Entrada               → Saída
"11987654321"        → "(11) 98765-4321"
"(11) 98765-4321"    → "(11) 98765-4321"
"11 98765-4321"      → "(11) 98765-4321"
"(11)98765-4321"     → "(11) 98765-4321"
```

### Busca por Telefone

- Busca normaliza o telefone antes de consultar
- Encontra cliente independente do formato digitado
- Retorna 404 se não encontrado (não é erro 400)

### Soft Delete

- Clientes inativos são preservados no banco
- Mantém histórico de agendamentos
- Podem ser reativados
- Não aparecem em listagens padrão

---

## Fluxos de Trabalho

### Novo Agendamento - Verificar Cliente Existente

```
[Frontend] Digite telefone: "11987654321"
  ↓
GET /customers/phone/11987654321
  ↓
[Caso 1] 200 OK → Cliente existe
  → Preenche nome/email automaticamente
  → Prossegue para seleção de serviço
  ↓
[Caso 2] 404 Not Found → Cliente novo
  → Solicita nome completo
  → POST /customers/ para criar
  → Prossegue para agendamento
```

### Cadastro Rápido de Cliente

```
[Profissional] Novo agendamento
  ↓
POST /customers/
  → name, phone (mínimo)
  → email, birth_date (opcional)
  ↓
[Sistema] Cria cliente ativo
  → Retorna ID
  ↓
POST /appointments/
  → customer_id = ID recém-criado
```

### Gestão de Base de Clientes

```
[Dashboard] Listar clientes
  ↓
GET /customers/
  → Exibe ativos
  ↓
[Filtro] Mostrar inativos
  ↓
GET /customers/?include_inactive=true
  ↓
[Ação] Reativar cliente
  ↓
PATCH /customers/{id}/reactivate
```

---

## Integração Frontend

### Svelte - Busca de Cliente por Telefone

```svelte
<script>
  import { apiCall } from '$lib/api';
  import { debounce } from '$lib/utils';

  let phone = '';
  let customer = null;
  let searching = false;
  let notFound = false;

  const searchCustomer = debounce(async () => {
    if (phone.length < 10) return;

    searching = true;
    notFound = false;

    try {
      customer = await apiCall(`/customers/phone/${phone}`);
    } catch (error) {
      if (error.status === 404) {
        notFound = true;
        customer = null;
      }
    } finally {
      searching = false;
    }
  }, 500);

  $: if (phone) searchCustomer();
</script>

<label>
  Telefone do Cliente:
  <input
    type="tel"
    bind:value={phone}
    placeholder="(11) 98765-4321"
  />
</label>

{#if searching}
  <p>Buscando...</p>
{:else if customer}
  <div class="customer-found">
    <p>✓ Cliente encontrado: <strong>{customer.name}</strong></p>
    {#if customer.email}
      <p>Email: {customer.email}</p>
    {/if}
  </div>
{:else if notFound}
  <p class="not-found">Cliente não encontrado. Cadastre abaixo:</p>
  <!-- Formulário de novo cliente -->
{/if}
```

### Svelte - Lista de Clientes

```svelte
<script>
  import { onMount } from 'svelte';
  import { apiCall } from '$lib/api';

  let customers = [];
  let loading = true;
  let includeInactive = false;

  async function loadCustomers() {
    loading = true;
    const url = includeInactive
      ? '/customers/?include_inactive=true'
      : '/customers/';
    customers = await apiCall(url);
    loading = false;
  }

  onMount(loadCustomers);
</script>

<h2>Clientes</h2>

<label>
  <input
    type="checkbox"
    bind:checked={includeInactive}
    on:change={loadCustomers}
  />
  Mostrar inativos
</label>

{#if loading}
  <p>Carregando...</p>
{:else}
  <table>
    <thead>
      <tr>
        <th>Nome</th>
        <th>Telefone</th>
        <th>Email</th>
        <th>Status</th>
        <th>Ações</th>
      </tr>
    </thead>
    <tbody>
      {#each customers as customer}
        <tr class:inactive={!customer.is_active}>
          <td>{customer.name}</td>
          <td>{customer.phone}</td>
          <td>{customer.email || '-'}</td>
          <td>{customer.is_active ? 'Ativo' : 'Inativo'}</td>
          <td>
            <button on:click={() => viewDetails(customer.id)}>Ver</button>
            <button on:click={() => editCustomer(customer.id)}>Editar</button>
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
{/if}
```

---

## Troubleshooting

### Não consigo desativar cliente

**Erro:** 403 Forbidden

**Solução:**
- Apenas OWNER ou ADMIN podem desativar clientes
- Profissionais regulares não têm essa permissão

### Cliente duplicado com telefones similares

**Problema:** Dois clientes com phones "11987654321" e "(11) 98765-4321"

**Solução:**
- Normalização deve prevenir isso
- Se ocorrer, é bug - reportar
- Usar GET /customers/phone/ para verificar antes de criar

### Busca por telefone retorna 404 mas cliente existe

**Diagnóstico:**
```bash
# Verificar formato exato no banco
GET /customers/
# Procurar manualmente o cliente na lista
```

**Solução:**
- Cliente pode estar inativo
- Usar `?include_inactive=true` na busca
- Ou reativar: PATCH /customers/{id}/reactivate

### Como deletar cliente permanentemente?

**Resposta:** Não é possível via API.
- Sistema usa apenas soft delete
- Clientes inativos são preservados para histórico
- Se necessário hard delete, executar via SQL direto no banco (não recomendado)
