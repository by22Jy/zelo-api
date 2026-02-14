# Instruções de Paginação para o Frontend

## Novo formato de resposta

Todos os endpoints de listagem agora retornam o formato padronizado:

```json
{
  "data": [ ... ],
  "metadata": {
    "total": 45,
    "page": 1,
    "page_size": 20,
    "total_pages": 3
  }
}
```

**Antes:** os endpoints retornavam uma lista direta (`[...]`) ou, no caso de appointments, `{ total, appointments }`.

**Agora:** todos retornam `{ data, metadata }`.

## Endpoints afetados

| Endpoint | Tipo de item em `data` |
|---|---|
| `GET /api/v1/appointments` | `AppointmentResponse` |
| `GET /api/v1/customers/` | `CustomerSimple` |
| `GET /api/v1/professionals/` | `ProfessionalSimple` |
| `GET /api/v1/services/` | `ServiceResponse` |

## Query params de paginação

| Param | Tipo | Default | Validação |
|---|---|---|---|
| `page` | int | `1` | `>= 1` |
| `page_size` | int | `20` | `>= 1`, `<= 100` |

Enviar `page_size > 100` retorna **422 Unprocessable Entity**.

### Exemplos de chamadas

```
GET /api/v1/customers/?page=1&page_size=10
GET /api/v1/appointments?page=2&page_size=50&status=CONFIRMED
GET /api/v1/services/?page=1&page_size=100&include_inactive=true
GET /api/v1/professionals/?page=1&page_size=20&include_inactive=false
```

## O que mudou por endpoint

### Appointments (`GET /api/v1/appointments`)

- **Antes:** `limit` (default 100, max 500) e `offset` (default 0)
- **Agora:** `page` (default 1) e `page_size` (default 20, max 100)
- **Antes:** resposta `{ total, appointments: [...] }`
- **Agora:** resposta `{ data: [...], metadata: { total, page, page_size, total_pages } }`

Migração: trocar `response.appointments` por `response.data` e `response.total` por `response.metadata.total`.

### Customers (`GET /api/v1/customers/`)

- **Antes:** retornava lista direta `[...]`
- **Agora:** retorna `{ data: [...], metadata: {...} }`

Migração: trocar `response` (array) por `response.data`.

### Professionals (`GET /api/v1/professionals/`)

- **Antes:** retornava lista direta `[...]`
- **Agora:** retorna `{ data: [...], metadata: {...} }`

Migração: trocar `response` (array) por `response.data`.

### Services (`GET /api/v1/services/`)

- **Antes:** retornava lista direta `[...]`
- **Agora:** retorna `{ data: [...], metadata: {...} }`

Migração: trocar `response` (array) por `response.data`.

## Sugestões de implementação no frontend

### Tipagem (TypeScript)

```typescript
interface PaginationMetadata {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

interface PaginatedResponse<T> {
  data: T[];
  metadata: PaginationMetadata;
}
```

### Cálculo de navegação

- `metadata.total_pages` já vem calculado pelo backend (`Math.ceil(total / page_size)`)
- Botão "Anterior" desabilitado quando `metadata.page === 1`
- Botão "Próximo" desabilitado quando `metadata.page === metadata.total_pages`
- Se `metadata.total === 0`, `total_pages` será `0`

### Endpoints que NÃO mudaram

Estes endpoints continuam retornando listas diretas (sem paginação):

- `GET /api/v1/services/by-professional/{id}` — retorna `ServiceResponse[]`
- `POST /api/v1/services/assign-to-professional/{id}` — retorna `ServiceResponse[]`
- Todos os endpoints de detalhe (`GET .../{ id }`)
- Endpoints públicos (`/api/v1/public/salon/{slug}/*`)
