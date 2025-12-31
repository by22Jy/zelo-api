# Authentication

Sistema de autenticação e gestão de tokens da API Zelo.

**Router Prefix:** `/api/v1/auth`
**Tag:** Autenticação
**Autenticação Necessária:** Não (exceto select-salon)

---

## Endpoints

### POST `/auth/register`

Registra um novo salão com o profissional owner em uma transação atômica.

**Autenticação:** Não requerida

#### Request Body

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

#### Campos

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| salon_name | string | Sim | Nome do salão (será usado para gerar slug único) |
| professional_name | string | Sim | Nome completo do profissional owner |
| email | string | Sim | Email válido (usado para login) |
| password | string | Sim | Senha (mínimo 6 caracteres recomendado) |
| address | string | Sim | Endereço completo do salão |
| phone | string | Sim | Telefone no formato (XX) XXXXX-XXXX |

#### Validações

- Email deve ser válido e único no sistema
- Nome do salão deve ser único
- Senha deve atender requisitos de segurança
- Todos os campos são obrigatórios

#### Response (201 Created)

```json
{
  "professional_id": 1,
  "salon_id": 1,
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "salon_name": "Salão Bela Vista",
    "professional_name": "Ana Silva",
    "email": "ana@belavista.com",
    "password": "senha_segura_123",
    "address": "Av. Paulista, 1000 - São Paulo, SP",
    "phone": "(11) 98765-4321"
  }'
```

#### Regras de Negócio

1. Cria o salão automaticamente
2. Gera slug a partir do nome do salão (ex: "Salão Bela Vista" → "salao-bela-vista")
3. Cria o profissional com role OWNER
4. Vincula profissional ao salão
5. Retorna token JWT válido por 30 minutos
6. Transação atômica: se falhar qualquer etapa, reverte tudo

---

### POST `/auth/login`

Autentica um profissional usando email e senha.

**Autenticação:** Não requerida

#### Request Body

```json
{
  "email": "string",
  "password": "string"
}
```

#### Campos

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| email | string | Sim | Email cadastrado |
| password | string | Sim | Senha do profissional |

#### Response - Cenário 1: Profissional em 1 Salão (200 OK)

Quando o profissional está vinculado a apenas um salão ativo:

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "ana@belavista.com",
    "name": "Ana Silva",
    "role": "OWNER",
    "salon_id": 1,
    "salon_name": "Salão Bela Vista"
  }
}
```

#### Response - Cenário 2: Profissional em Múltiplos Salões (200 OK)

Quando o profissional trabalha em mais de um salão:

```json
{
  "message": "Profissional vinculado a múltiplos salões. Selecione um.",
  "salons": [
    {
      "professional_id": 1,
      "salon_id": 1,
      "salon_name": "Salão Bela Vista",
      "role": "OWNER"
    },
    {
      "professional_id": 5,
      "salon_id": 2,
      "salon_name": "Cabelos & Estilo",
      "role": "PROFESSIONAL"
    }
  ]
}
```

Neste caso, o frontend deve chamar `/auth/login/select-salon` com o `professional_id` escolhido.

#### Exemplo de Uso

```bash
# Login simples
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "ana@belavista.com",
    "password": "senha_segura_123"
  }'
```

#### Erros Comuns

| Código | Mensagem | Solução |
|--------|----------|---------|
| 401 | Email ou senha incorretos | Verificar credenciais |
| 404 | Profissional não encontrado | Email não cadastrado |
| 403 | Profissional inativo | Contatar administrador |

---

### POST `/auth/login/select-salon`

Completa o login selecionando um salão específico quando o profissional trabalha em múltiplos salões.

**Autenticação:** Não requerida

#### Request Body

```json
{
  "email": "string",
  "password": "string",
  "professional_id": 1
}
```

#### Campos

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| email | string | Sim | Email do profissional |
| password | string | Sim | Senha do profissional |
| professional_id | integer | Sim | ID do vínculo profissional-salão escolhido |

#### Validações

- Email e senha devem estar corretos
- `professional_id` deve pertencer aos vínculos ativos do profissional autenticado
- O salão vinculado deve estar ativo

#### Response (200 OK)

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "ana@belavista.com",
    "name": "Ana Silva",
    "role": "OWNER",
    "salon_id": 1,
    "salon_name": "Salão Bela Vista"
  }
}
```

#### Exemplo de Uso

```bash
curl -X POST "http://localhost:8000/api/v1/auth/login/select-salon" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "ana@belavista.com",
    "password": "senha_segura_123",
    "professional_id": 1
  }'
```

---

## JWT Token

### Estrutura do Token

O token JWT contém as seguintes informações:

```json
{
  "sub": "1",
  "email": "ana@belavista.com",
  "salon_id": "1",
  "role": "OWNER",
  "exp": 1735329600
}
```

### Payload

| Campo | Tipo | Descrição |
|-------|------|-----------|
| sub | string | ID do profissional (subject) |
| email | string | Email do profissional |
| salon_id | string | ID do salão atual |
| role | string | Role do profissional (OWNER, ADMIN, PROFESSIONAL) |
| exp | integer | Timestamp Unix de expiração |

### Uso do Token

Incluir em todas as requisições autenticadas:

```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

### Expiração

- **Tempo de vida:** 30 minutos (padrão configurável via `ACCESS_TOKEN_EXPIRE_MINUTES`)
- **Renovação:** Não há refresh token, usuário deve fazer login novamente após expiração
- **Revogação:** Tokens não podem ser revogados antes da expiração (stateless)

---

## Fluxo de Autenticação

### Fluxo 1: Novo Usuário

```
1. POST /auth/register
   → Cria salão + profissional owner
   → Retorna token JWT

2. Usar token para acessar recursos protegidos
```

### Fluxo 2: Login Simples (1 Salão)

```
1. POST /auth/login
   → Valida credenciais
   → Retorna token JWT + dados do usuário

2. Armazenar token (localStorage, sessionStorage, cookie)

3. Incluir token em requisições:
   Authorization: Bearer {token}
```

### Fluxo 3: Login com Múltiplos Salões

```
1. POST /auth/login
   → Retorna lista de salões

2. Frontend exibe lista para seleção

3. POST /auth/login/select-salon
   → professional_id = ID do vínculo escolhido
   → Retorna token JWT

4. Armazenar token e usar em requisições
```

---

## Segurança

### Hashing de Senhas

- Algoritmo: bcrypt
- Senhas nunca são armazenadas em texto plano
- Hash é gerado no momento do registro
- Validação usa comparação segura de hashes

### Proteção contra Ataques

- **Brute Force:** Implemente rate limiting no frontend/proxy
- **SQL Injection:** Protegido via SQLAlchemy ORM
- **XSS:** Sanitização automática pelo FastAPI
- **CSRF:** Use tokens CSRF em formulários web

### Boas Práticas

1. **HTTPS obrigatório em produção**
2. **Armazenar token de forma segura:**
   - localStorage: conveniente, mas vulnerável a XSS
   - httpOnly cookie: mais seguro
   - sessionStorage: limpa ao fechar aba

3. **Implementar logout:**
   ```javascript
   // Remover token do storage
   localStorage.removeItem('access_token');
   // Redirecionar para login
   window.location.href = '/login';
   ```

4. **Tratar expiração:**
   ```javascript
   // Interceptor de resposta
   if (response.status === 401) {
     // Token expirado, redirecionar para login
     localStorage.removeItem('access_token');
     window.location.href = '/login';
   }
   ```

---

## Exemplos de Integração Frontend

### Svelte - Store de Autenticação

```javascript
// stores/auth.js
import { writable } from 'svelte/store';

function createAuthStore() {
  const { subscribe, set, update } = writable({
    user: null,
    token: null,
    isAuthenticated: false
  });

  return {
    subscribe,
    login: async (email, password) => {
      const response = await fetch('/api/v1/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      });

      const data = await response.json();

      if (data.salons) {
        // Múltiplos salões - retornar para seleção
        return { multiSalon: true, salons: data.salons };
      }

      // Login único
      localStorage.setItem('access_token', data.access_token);
      set({
        user: data.user,
        token: data.access_token,
        isAuthenticated: true
      });

      return { multiSalon: false };
    },
    logout: () => {
      localStorage.removeItem('access_token');
      set({ user: null, token: null, isAuthenticated: false });
    }
  };
}

export const auth = createAuthStore();
```

### Svelte - API Helper

```javascript
// lib/api.js
import { get } from 'svelte/store';
import { auth } from './stores/auth';

export async function apiCall(endpoint, options = {}) {
  const token = get(auth).token;

  const response = await fetch(`/api/v1${endpoint}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token && { 'Authorization': `Bearer ${token}` }),
      ...options.headers
    }
  });

  if (response.status === 401) {
    auth.logout();
    window.location.href = '/login';
    throw new Error('Unauthorized');
  }

  return response.json();
}
```

---

## Troubleshooting

### Token inválido ou expirado

**Erro:** 401 Unauthorized - "Could not validate credentials"

**Solução:**
- Verificar se token está sendo enviado no header Authorization
- Verificar formato: "Bearer {token}" (não esquecer "Bearer ")
- Token pode ter expirado (30 min) - fazer login novamente

### Email já cadastrado

**Erro:** 409 Conflict - "Professional with this email already exists"

**Solução:**
- Email já está em uso
- Tentar fazer login em vez de registro
- Usar outro email

### Profissional inativo

**Erro:** 403 Forbidden - "Professional is inactive"

**Solução:**
- Profissional foi desativado pelo owner/admin
- Contatar administrador do salão para reativar

### Múltiplos salões - ID inválido

**Erro:** 403 Forbidden - "Invalid professional_id for this user"

**Solução:**
- O professional_id enviado não pertence ao usuário autenticado
- Verificar lista retornada em /auth/login
- Usar um dos professional_id válidos
