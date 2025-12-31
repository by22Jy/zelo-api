# Professionals

Gerenciamento de profissionais do salão.

**Router Prefix:** `/api/v1/professionals`
**Tag:** Profissionais
**Autenticação:** Obrigatória (JWT Token)

---

## Endpoints

### GET `/professionals/me`

Retorna o perfil do profissional autenticado.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional

#### Response (200 OK)

```json
{
  "id": 1,
  "email": "ana@belavista.com",
  "name": "Ana Silva",
  "role": "OWNER",
  "is_active": true,
  "salon_id": 1,
  "created_at": "2025-01-15T10:00:00Z",
  "updated_at": "2025-01-15T10:00:00Z"
}
```

#### Campos da Resposta

| Campo | Tipo | Descrição |
|-------|------|-----------|
| id | integer | ID único do profissional |
| email | string | Email de login |
| name | string | Nome completo |
| role | string | OWNER, ADMIN ou PROFESSIONAL |
| is_active | boolean | Se está ativo |
| salon_id | integer | ID do salão vinculado |
| created_at | datetime | Data de criação |
| updated_at | datetime | Data da última atualização |

#### Exemplo de Uso

```bash
curl -X GET "http://localhost:8000/api/v1/professionals/me" \
  -H "Authorization: Bearer {token}"
```

---

### PUT `/professionals/me`

Atualiza o perfil do próprio profissional.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Próprio profissional

#### Request Body

```json
{
  "name": "string",
  "email": "string"
}
```

#### Campos (ambos opcionais)

| Campo | Tipo | Descrição |
|-------|------|-----------|
| name | string | Novo nome |
| email | string | Novo email (deve ser único) |

#### Campos Não Editáveis

- `role` - Apenas OWNER/ADMIN pode alterar roles
- `is_active` - Apenas OWNER/ADMIN pode desativar
- `salon_id` - Vínculo não pode ser alterado

#### Response (200 OK)

```json
{
  "id": 1,
  "email": "ana.silva@belavista.com",
  "name": "Ana Paula Silva",
  "role": "OWNER",
  "is_active": true,
  "salon_id": 1,
  "created_at": "2025-01-15T10:00:00Z",
  "updated_at": "2025-12-27T15:30:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X PUT "http://localhost:8000/api/v1/professionals/me" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Ana Paula Silva",
    "email": "ana.silva@belavista.com"
  }'
```

---

### GET `/professionals/`

Lista todos os profissionais do salão.

**Autenticação:** Sim (qualquer professional)
**Autorização:** Todos do mesmo salão

#### Query Parameters

| Parâmetro | Tipo | Obrigatório | Padrão | Descrição |
|-----------|------|-------------|--------|-----------|
| include_inactive | boolean | Não | false | Incluir profissionais inativos |

#### Response (200 OK)

```json
[
  {
    "id": 1,
    "name": "Ana Silva",
    "email": "ana@belavista.com",
    "role": "OWNER",
    "is_active": true
  },
  {
    "id": 2,
    "name": "João Santos",
    "email": "joao@belavista.com",
    "role": "PROFESSIONAL",
    "is_active": true
  }
]
```

#### Exemplo de Uso

```bash
# Apenas ativos (padrão)
curl -X GET "http://localhost:8000/api/v1/professionals/" \
  -H "Authorization: Bearer {token}"

# Incluindo inativos
curl -X GET "http://localhost:8000/api/v1/professionals/?include_inactive=true" \
  -H "Authorization: Bearer {token}"
```

**Caso de Uso:** Listar equipe do salão para seleção de profissional em agendamentos.

---

### POST `/professionals/`

Cria um novo profissional no salão.

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Request Body

```json
{
  "name": "string",
  "email": "string",
  "password": "string",
  "role": "OWNER|ADMIN|PROFESSIONAL"
}
```

#### Campos

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| name | string | Sim | Nome completo |
| email | string | Sim | Email único no salão |
| password | string | Sim | Senha (min 6 caracteres) |
| role | string | Sim | OWNER, ADMIN ou PROFESSIONAL |

#### Validações

- Email deve ser único no sistema
- Role deve ser válida
- Senha deve atender requisitos mínimos
- ADMIN não pode criar OWNER (apenas OWNER pode criar OWNER)

#### Response (201 Created)

```json
{
  "id": 3,
  "email": "maria@belavista.com",
  "name": "Maria Costa",
  "role": "PROFESSIONAL",
  "is_active": true,
  "salon_id": 1,
  "created_at": "2025-12-27T16:00:00Z",
  "updated_at": "2025-12-27T16:00:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/professionals/" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Maria Costa",
    "email": "maria@belavista.com",
    "password": "senha_segura_123",
    "role": "PROFESSIONAL"
  }'
```

**Caso de Uso:** Adicionar novo membro à equipe do salão.

---

### PUT `/professionals/{professional_id}`

Atualiza outro profissional (admin function).

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| professional_id | integer | ID do profissional a atualizar |

#### Request Body

```json
{
  "name": "string",
  "email": "string",
  "password": "string",
  "role": "OWNER|ADMIN|PROFESSIONAL"
}
```

Todos os campos são opcionais.

#### Response (200 OK)

```json
{
  "id": 3,
  "email": "maria.costa@belavista.com",
  "name": "Maria Costa Santos",
  "role": "ADMIN",
  "is_active": true,
  "salon_id": 1,
  "created_at": "2025-12-27T16:00:00Z",
  "updated_at": "2025-12-27T17:00:00Z"
}
```

#### Exemplo de Uso

```bash
curl -X PUT "http://localhost:8000/api/v1/professionals/3" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Maria Costa Santos",
    "role": "ADMIN"
  }'
```

**Caso de Uso:** Promover profissional para ADMIN, corrigir informações.

---

### POST `/professionals/{professional_id}/deactivate`

Desativa um profissional.

**Autenticação:** Sim
**Autorização:** Apenas OWNER ou ADMIN

#### Path Parameters

| Parâmetro | Tipo | Descrição |
|-----------|------|-----------|
| professional_id | integer | ID do profissional a desativar |

#### Response (204 No Content)

Sem corpo de resposta.

#### Comportamento

- Profissional não pode mais fazer login
- Agendamentos existentes permanecem
- Não pode criar novos agendamentos
- Soft delete (dados preservados)
- Pode ser reativado alterando `is_active = true` via PUT

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/professionals/3/deactivate" \
  -H "Authorization: Bearer {token}"
```

**Caso de Uso:** Profissional deixou o salão, férias prolongadas.

---

## Roles e Hierarquia

### Tipos de Role

| Role | Descrição | Criado Por | Permissões |
|------|-----------|------------|------------|
| OWNER | Dono do salão | Sistema (registro) | Todas as permissões |
| ADMIN | Administrador | OWNER | Gerenciar profissionais, serviços, ver todos agendamentos |
| PROFESSIONAL | Profissional | OWNER/ADMIN | Ver próprios agendamentos, criar clientes |

### Matriz de Permissões

| Ação | OWNER | ADMIN | PROFESSIONAL |
|------|-------|-------|---------------|
| Ver próprio perfil | ✓ | ✓ | ✓ |
| Editar próprio perfil | ✓ | ✓ | ✓ |
| Listar profissionais | ✓ | ✓ | ✓ |
| Criar profissional | ✓ | ✓ | ✗ |
| Editar outro profissional | ✓ | ✓ | ✗ |
| Desativar profissional | ✓ | ✓ | ✗ |
| Criar OWNER | ✓ | ✗ | ✗ |
| Editar configurações do salão | ✓ | ✗ | ✗ |
| Desativar salão | ✓ | ✗ | ✗ |

---

## Regras de Negócio

### Criação de Profissional

1. **Via Registro (OWNER):**
   ```
   POST /auth/register → Cria salão + primeiro profissional (OWNER)
   ```

2. **Via Administração (ADMIN/OWNER):**
   ```
   POST /professionals/ → Adiciona profissional ao salão existente
   ```

### Email e Vínculo com Salão

- Um email pode estar vinculado a **múltiplos salões**
- Cada vínculo tem um `professional_id` único
- No login, se houver múltiplos vínculos, usuário escolhe o salão

**Exemplo:**
```
maria@email.com trabalha em 2 salões:
- professional_id 5 no Salão A (PROFESSIONAL)
- professional_id 12 no Salão B (ADMIN)

Ao fazer login, escolhe qual salão acessar
```

### Desativação

- Profissional desativado **não pode fazer login**
- Agendamentos passados **permanecem**
- Horários de trabalho **são preservados**
- Pode ser reativado por OWNER/ADMIN

---

## Fluxos de Trabalho

### Adicionar Novo Profissional

```
[OWNER/ADMIN] Login
  ↓
POST /professionals/
  → name, email, password, role
  ↓
[Sistema] Cria profissional ativo
  ↓
[Novo profissional] Recebe email/senha
  ↓
POST /auth/login
  → Primeiro acesso
```

### Promover Profissional para ADMIN

```
[OWNER] Login
  ↓
GET /professionals/
  → Lista equipe
  ↓
PUT /professionals/{id}
  → { "role": "ADMIN" }
  ↓
[Profissional] Ganha permissões de ADMIN
```

### Remover Profissional da Equipe

```
[OWNER/ADMIN] Login
  ↓
POST /professionals/{id}/deactivate
  ↓
[Sistema] is_active = false
  ↓
[Profissional] Não pode mais fazer login
```

---

## Integração Frontend

### Svelte - Listagem de Profissionais

```svelte
<script>
  import { onMount } from 'svelte';
  import { apiCall } from '$lib/api';

  let professionals = [];
  let loading = true;
  let includeInactive = false;

  async function loadProfessionals() {
    loading = true;
    const url = includeInactive
      ? '/professionals/?include_inactive=true'
      : '/professionals/';
    professionals = await apiCall(url);
    loading = false;
  }

  onMount(loadProfessionals);
</script>

<h2>Equipe</h2>

<label>
  <input type="checkbox" bind:checked={includeInactive} on:change={loadProfessionals} />
  Mostrar inativos
</label>

{#if loading}
  <p>Carregando...</p>
{:else}
  <table>
    <thead>
      <tr>
        <th>Nome</th>
        <th>Email</th>
        <th>Role</th>
        <th>Status</th>
        <th>Ações</th>
      </tr>
    </thead>
    <tbody>
      {#each professionals as pro}
        <tr class:inactive={!pro.is_active}>
          <td>{pro.name}</td>
          <td>{pro.email}</td>
          <td>{pro.role}</td>
          <td>{pro.is_active ? 'Ativo' : 'Inativo'}</td>
          <td>
            <button on:click={() => editProfessional(pro.id)}>Editar</button>
            {#if pro.is_active}
              <button on:click={() => deactivate(pro.id)}>Desativar</button>
            {/if}
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
{/if}
```

### Svelte - Criar Profissional

```svelte
<script>
  import { apiCall } from '$lib/api';

  let form = {
    name: '',
    email: '',
    password: '',
    role: 'PROFESSIONAL'
  };
  let submitting = false;

  async function createProfessional() {
    submitting = true;
    try {
      await apiCall('/professionals/', {
        method: 'POST',
        body: JSON.stringify(form)
      });
      alert('Profissional criado com sucesso!');
      // Reset form
      form = { name: '', email: '', password: '', role: 'PROFESSIONAL' };
    } catch (error) {
      alert('Erro ao criar profissional: ' + error.message);
    } finally {
      submitting = false;
    }
  }
</script>

<form on:submit|preventDefault={createProfessional}>
  <h3>Adicionar Profissional</h3>

  <label>
    Nome:
    <input type="text" bind:value={form.name} required />
  </label>

  <label>
    Email:
    <input type="email" bind:value={form.email} required />
  </label>

  <label>
    Senha:
    <input type="password" bind:value={form.password} required />
  </label>

  <label>
    Role:
    <select bind:value={form.role}>
      <option value="PROFESSIONAL">Professional</option>
      <option value="ADMIN">Admin</option>
      <option value="OWNER">Owner</option>
    </select>
  </label>

  <button type="submit" disabled={submitting}>
    {submitting ? 'Criando...' : 'Criar Profissional'}
  </button>
</form>
```

---

## Troubleshooting

### Não consigo criar OWNER

**Erro:** 403 Forbidden

**Solução:**
- Apenas OWNER pode criar outro OWNER
- Se você é ADMIN, peça ao OWNER para criar
- Ou crie como PROFESSIONAL e peça ao OWNER para promover

### Email já existe

**Erro:** 409 Conflict - "Professional with this email already exists"

**Solução:**
- Email está em uso em outro salão
- Profissional pode ter múltiplos vínculos
- Use outro email ou vincule o email existente ao salão

### Não consigo editar outro profissional

**Erro:** 403 Forbidden

**Solução:**
- Você precisa ser OWNER ou ADMIN
- Profissionais regulares só podem editar próprio perfil
- Use PUT /professionals/me para atualizar seu próprio perfil

### Desativei profissional por engano

**Solução:**
```bash
PUT /professionals/{id}
{
  "is_active": true
}
```

Endpoint de reativação não existe, mas OWNER/ADMIN pode usar PUT para reativar.
