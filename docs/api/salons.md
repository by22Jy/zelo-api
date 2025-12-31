# Salons

Gerenciamento de salões.

**Router Prefix:** `/api/v1/salons`
**Tag:** Salões
**Autenticação:** Obrigatória (JWT Token)

---

## Endpoints

### GET `/salons/my-salon`

Retorna informações do salão do profissional autenticado.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Qualquer profissional pode ver seu próprio salão

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Salão Bela Vista",
  "address": "Av. Paulista, 1000 - São Paulo, SP",
  "phone": "(11) 98765-4321",
  "slug": "salao-bela-vista",
  "is_active": true,
  "allow_professional_selection": true,
  "allow_custom_breaks": true
}
```

#### Campos da Resposta

| Campo | Tipo | Descrição |
|-------|------|-----------|
| id | integer | ID único do salão |
| name | string | Nome do salão (imutável) |
| address | string | Endereço completo |
| phone | string | Telefone de contato |
| slug | string | Identificador único para URL pública (imutável) |
| is_active | boolean | Se o salão está ativo |
| allow_professional_selection | boolean | Se clientes podem escolher profissional no agendamento público |
| allow_custom_breaks | boolean | Se profissionais podem criar intervalos customizados |

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/salons/my-salon" \
  -H "Authorization: Bearer {token}"
```

---

### GET `/salons/my-salon/with-professionals`

Retorna informações do salão incluindo lista completa de profissionais.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Qualquer profissional pode ver

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Salão Bela Vista",
  "address": "Av. Paulista, 1000 - São Paulo, SP",
  "phone": "(11) 98765-4321",
  "slug": "salao-bela-vista",
  "is_active": true,
  "allow_professional_selection": true,
  "allow_custom_breaks": true,
  "professionals": [
    {
      "id": 1,
      "email": "ana@belavista.com",
      "name": "Ana Silva",
      "role": "OWNER",
      "is_active": true,
      "created_at": "2025-01-15T10:00:00",
      "updated_at": "2025-01-15T10:00:00"
    },
    {
      "id": 2,
      "email": "joao@belavista.com",
      "name": "João Santos",
      "role": "PROFESSIONAL",
      "is_active": true,
      "created_at": "2025-01-16T14:30:00",
      "updated_at": "2025-01-16T14:30:00"
    }
  ]
}
```

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/salons/my-salon/with-professionals" \
  -H "Authorization: Bearer {token}"
```

**Caso de Uso:** Útil para exibir equipe do salão no dashboard do frontend.

---

### PUT `/salons/my-salon`

Atualiza informações do salão.

**Autenticação:** Sim
**Autorização:** Apenas OWNER

#### Request Body

```json
{
  "address": "string",
  "phone": "string",
  "is_active": true,
  "allow_professional_selection": true,
  "allow_custom_breaks": true
}
```

#### Campos (todos opcionais)

| Campo | Tipo | Descrição |
|-------|------|-----------|
| address | string | Novo endereço |
| phone | string | Novo telefone |
| is_active | boolean | Ativar/desativar salão |
| allow_professional_selection | boolean | Permitir seleção de profissional |
| allow_custom_breaks | boolean | Permitir intervalos customizados |

#### Campos Imutáveis

Os seguintes campos NÃO podem ser alterados:
- `name` - Nome do salão
- `slug` - URL pública

#### Response (200 OK)

```json
{
  "id": 1,
  "name": "Salão Bela Vista",
  "address": "Rua Nova, 500 - São Paulo, SP",
  "phone": "(11) 91111-2222",
  "slug": "salao-bela-vista",
  "is_active": true,
  "allow_professional_selection": false,
  "allow_custom_breaks": true
}
```

#### Exemplo de Uso

```bash
curl -X PUT "http://localhost:8000/api/v1/salons/my-salon" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "address": "Rua Nova, 500 - São Paulo, SP",
    "phone": "(11) 91111-2222",
    "allow_professional_selection": false
  }'
```

#### Erros Comuns

| Código | Mensagem | Solução |
|--------|----------|---------|
| 403 | Forbidden | Apenas OWNER pode atualizar salão |
| 404 | Salon not found | Salão não existe |
| 422 | Validation error | Verificar formato de dados |

---

### POST `/salons/my-salon/deactivate`

Desativa o salão. Todos os profissionais perdem acesso.

**Autenticação:** Sim
**Autorização:** Apenas OWNER

#### Response (204 No Content)

Sem corpo de resposta.

#### Comportamento

- Salão é marcado como inativo (`is_active = false`)
- Todos os profissionais do salão perdem acesso
- Agendamentos públicos são bloqueados
- Dados não são deletados (soft delete)
- Pode ser reativado com `/salons/my-salon/reactivate`

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/salons/my-salon/deactivate" \
  -H "Authorization: Bearer {token}"
```

**Caso de Uso:** Salão fechado temporariamente, férias coletivas, manutenção.

---

### POST `/salons/my-salon/reactivate`

Reativa um salão desativado.

**Autenticação:** Sim
**Autorização:** Apenas OWNER

#### Response (204 No Content)

Sem corpo de resposta.

#### Comportamento

- Salão é marcado como ativo (`is_active = true`)
- Profissionais ativos recuperam acesso
- Agendamentos públicos são liberados

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/salons/my-salon/reactivate" \
  -H "Authorization: Bearer {token}"
```

---

## Regras de Negócio

### Criação de Salão

- Salões são criados automaticamente via `/auth/register`
- Não existe endpoint direto para criar salão (deve criar com owner)
- Slug é gerado automaticamente a partir do nome

### Slug Generation

Exemplo de geração de slug:

```
"Salão Bela Vista" → "salao-bela-vista"
"Cabelos & Cia."   → "cabelos-cia"
"Estúdio 123"      → "estudio-123"
```

Regras:
- Remove acentos
- Converte para minúsculas
- Substitui espaços por hífen
- Remove caracteres especiais

### Configurações de Permissões

#### `allow_professional_selection`

**true:** Cliente escolhe profissional no agendamento público
```
[Frontend] → Exibe lista de profissionais
[Cliente] → Seleciona "Quero ser atendido pela Ana"
```

**false:** Sistema aloca profissional automaticamente
```
[Frontend] → Não exibe opção de escolha
[Sistema] → Escolhe profissional disponível
```

#### `allow_custom_breaks`

**true:** Profissionais podem criar intervalos personalizados
```
[Professional] → Pode usar POST /professionals/me/breaks/recurring
[Professional] → Pode criar folgas específicas
```

**false:** Apenas OWNER pode gerenciar intervalos de profissionais
```
[Professional] → Bloqueado de criar intervalos
[OWNER] → Pode criar para qualquer profissional
```

---

## Fluxo de Trabalho

### Configuração Inicial do Salão

```
1. Registrar salão via /auth/register
   → Salão criado com configurações padrão

2. OWNER faz login

3. GET /salons/my-salon
   → Verifica configurações atuais

4. PUT /salons/my-salon
   → Ajusta configurações:
      - Atualiza endereço/telefone
      - Define allow_professional_selection
      - Define allow_custom_breaks

5. GET /salons/my-salon/with-professionals
   → Verifica equipe inicial (só OWNER)
```

### Gestão Contínua

```
[Dashboard Frontend]
  ↓
GET /salons/my-salon/with-professionals
  → Exibe dados do salão + equipe
  ↓
[Botão "Editar Salão"] (apenas OWNER)
  ↓
PUT /salons/my-salon
  → Atualiza configurações
```

---

## Integração Frontend

### Svelte - Componente de Configurações do Salão

```svelte
<script>
  import { onMount } from 'svelte';
  import { apiCall } from '$lib/api';

  let salon = {};
  let loading = true;
  let saving = false;

  onMount(async () => {
    salon = await apiCall('/salons/my-salon');
    loading = false;
  });

  async function updateSalon() {
    saving = true;
    try {
      const updated = await apiCall('/salons/my-salon', {
        method: 'PUT',
        body: JSON.stringify({
          address: salon.address,
          phone: salon.phone,
          allow_professional_selection: salon.allow_professional_selection,
          allow_custom_breaks: salon.allow_custom_breaks
        })
      });
      salon = updated;
      alert('Salão atualizado com sucesso!');
    } catch (error) {
      alert('Erro ao atualizar salão');
    } finally {
      saving = false;
    }
  }
</script>

{#if loading}
  <p>Carregando...</p>
{:else}
  <form on:submit|preventDefault={updateSalon}>
    <h2>{salon.name}</h2>
    <p>URL Pública: /public/salon/{salon.slug}</p>

    <label>
      Endereço:
      <input type="text" bind:value={salon.address} />
    </label>

    <label>
      Telefone:
      <input type="text" bind:value={salon.phone} />
    </label>

    <label>
      <input type="checkbox" bind:checked={salon.allow_professional_selection} />
      Permitir cliente escolher profissional
    </label>

    <label>
      <input type="checkbox" bind:checked={salon.allow_custom_breaks} />
      Permitir profissionais criarem intervalos
    </label>

    <button type="submit" disabled={saving}>
      {saving ? 'Salvando...' : 'Salvar Alterações'}
    </button>
  </form>
{/if}
```

---

## Troubleshooting

### Não consigo atualizar o salão

**Erro:** 403 Forbidden

**Solução:**
- Apenas OWNER pode atualizar salão
- Verificar role no token JWT
- Admin não tem permissão para alterar configurações do salão

### Quero mudar o nome do salão

**Não é possível:**
- Nome e slug são imutáveis após criação
- Razão: slug é usado em URLs públicas compartilhadas
- Solução: Contatar suporte ou criar novo salão

### Desativei o salão por engano

**Solução:**
```bash
POST /salons/my-salon/reactivate
```

Todos os profissionais ativos recuperam acesso automaticamente.
