# Zelo API - Documentação Backend

Documentação completa da API REST do sistema de gerenciamento de salões Zelo.

## Visão Geral

**Framework:** FastAPI (Python)
**Base URL:** `/api/v1`
**Autenticação:** JWT Bearer Token
**Database:** SQLAlchemy ORM (PostgreSQL/SQLite)

## Índice da Documentação

### 1. Autenticação e Autorização
- [**Authentication**](./authentication.md) - Registro, login e gestão de tokens
- [**Authorization**](./authorization.md) - Regras de acesso por role (OWNER, ADMIN, PROFESSIONAL)

### 2. Recursos Principais

#### Gestão do Salão
- [**Salons**](./salons.md) - Gerenciamento de salões
- [**Professionals**](./professionals.md) - Gerenciamento de profissionais
- [**Services**](./services.md) - Gerenciamento de serviços
- [**Customers**](./customers.md) - Gerenciamento de clientes

#### Agendamento
- [**Work Schedules**](./work-schedules.md) - Horários de trabalho dos profissionais
- [**Professional Breaks**](./professional-breaks.md) - Intervalos e folgas
- [**Appointments**](./appointments.md) - Agendamentos (privado e público)

### 3. Referências Técnicas
- [**Models**](./models.md) - Schemas, DTOs e Enums

---

## Quick Start

### Autenticação Básica

```bash
# 1. Registrar novo salão + profissional owner
POST /api/v1/auth/register
{
  "salon_name": "Salão Exemplo",
  "professional_name": "João Silva",
  "email": "joao@exemplo.com",
  "password": "senha123",
  "address": "Rua Exemplo, 123",
  "phone": "(11) 98765-4321"
}

# Response: { "access_token": "eyJ...", "salon_id": 1, "professional_id": 1 }

# 2. Login
POST /api/v1/auth/login
{
  "email": "joao@exemplo.com",
  "password": "senha123"
}

# 3. Usar token nas próximas requisições
Authorization: Bearer eyJ...
```

### Fluxo de Agendamento Público

```bash
# 1. Cliente acessa página do salão
GET /api/v1/public/salon/salao-exemplo

# 2. Seleciona serviço e vê profissionais disponíveis
GET /api/v1/public/salon/salao-exemplo/services/1/professionals

# 3. Consulta horários disponíveis
POST /api/v1/public/salon/salao-exemplo/availability
{
  "service_id": 1,
  "appointment_date": "2025-12-28",
  "professional_id": 1
}

# 4. Cria agendamento
POST /api/v1/public/salon/salao-exemplo/appointments
{
  "service_id": 1,
  "professional_id": 1,
  "appointment_date": "2025-12-28",
  "appointment_time": "14:00",
  "customer": {
    "name": "Maria Santos",
    "phone": "(11) 99999-8888"
  }
}
```

---

## Códigos de Status HTTP

| Código | Significado | Uso |
|--------|-------------|-----|
| 200 | OK | GET, PUT, PATCH bem-sucedidos |
| 201 | Created | POST bem-sucedido (recurso criado) |
| 204 | No Content | DELETE ou ação sem corpo de resposta |
| 400 | Bad Request | Dados de entrada inválidos |
| 401 | Unauthorized | Token JWT ausente ou inválido |
| 403 | Forbidden | Autenticado mas sem permissão |
| 404 | Not Found | Recurso não encontrado |
| 409 | Conflict | Conflito de horário, regra de negócio violada |
| 422 | Unprocessable Entity | Erro de validação |
| 503 | Service Unavailable | Banco de dados ou serviço crítico indisponível |

---

## Estrutura de Erros

Todas as respostas de erro seguem o padrão:

```json
{
  "detail": "Descrição do erro"
}
```

Ou para erros de validação (422):

```json
{
  "detail": [
    {
      "loc": ["body", "email"],
      "msg": "field required",
      "type": "value_error.missing"
    }
  ]
}
```

---

## Roles e Permissões

| Feature | OWNER | ADMIN | PROFESSIONAL |
|---------|-------|-------|---------------|
| Gerenciar configurações do salão | ✓ | ✗ | ✗ |
| Gerenciar profissionais | ✓ | ✓ | ✗ |
| Gerenciar serviços | ✓ | ✓ | ✗ |
| Gerenciar clientes | ✓ | ✓ | ✓ (próprios) |
| Criar agendamentos | ✓ | ✓ | ✓ (próprios) |
| Ver todos agendamentos | ✓ | ✓ | ✗ |
| Gerenciar horários de trabalho | ✓ | ✓ | ✓ (próprios) |
| Gerenciar intervalos | ✓ | ✓ | ✓ (com restrições) |
| Ver estatísticas | ✓ | ✓ | ✗ |

---

## Ambientes

### Desenvolvimento
- Base URL: `http://localhost:8000`
- Docs: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Produção
- Base URL: Configure via variável de ambiente `API_BASE_URL`
- CORS: Configurar domínios permitidos

---

## Variáveis de Ambiente

```bash
# Database
DATABASE_URL=postgresql://user:pass@localhost/zelo

# Security
SECRET_KEY=your-secret-key-here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Application
ENVIRONMENT=development
DEBUG=True
API_V1_PREFIX=/api/v1
LOG_LEVEL=INFO

# Features
USE_CUSTOM_BREAKS=True
```

---

## Changelog e Versionamento

### v1.0.0 - Atual
- ✅ Sistema de autenticação com JWT
- ✅ Gestão completa de salões e profissionais
- ✅ Serviços e vinculação com profissionais
- ✅ Gestão de clientes
- ✅ Horários de trabalho configuráveis
- ✅ Intervalos recorrentes e pontuais
- ✅ Sistema de agendamentos (interno e público)
- ✅ Cálculo de disponibilidade
- ✅ API pública para agendamento de clientes

---

## Suporte

Para dúvidas sobre implementação no frontend:

1. Consulte a documentação específica de cada recurso
2. Verifique os exemplos de request/response
3. Teste endpoints via `/docs` (Swagger UI)
4. Se um endpoint necessário não existir, documente a necessidade

---

## Próximos Passos para o Frontend

1. **Autenticação**: Implementar login e armazenar token JWT
2. **Dashboard**: Usar endpoints de salons e professionals para exibir dados
3. **Agendamentos**: Implementar calendário usando work-schedules e appointments
4. **Página Pública**: Usar endpoints `/public/` para permitir agendamento de clientes
5. **Gestão**: CRUD de services, customers, professionals

Cada arquivo de documentação contém exemplos completos de request/response para facilitar a integração.
