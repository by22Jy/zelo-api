# COMANDOS PARA EXECUTAR

```bash
# Desenvolvimento (com reload automático)
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Produção (sem reload)
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4

# Ver documentação interativa
http://localhost:8000/docs

# Ver documentação alternativa (ReDoc)
http://localhost:8000/redoc
```

```python
# ============================================
# app/api/__init__.py
# ============================================
# Arquivo vazio (necessário para Python reconhecer como pacote)


# ============================================
# app/api/v1/__init__.py
# ============================================
# Arquivo vazio (necessário para Python reconhecer como pacote)


# ============================================
# app/api/v1/endpoints/__init__.py
# ============================================
"""
Centraliza imports dos endpoints.
"""

from app.api.v1.endpoints import auth, professionals, salons

__all__ = ["auth", "professionals", "salons"]
```

# ESTRUTURA FINAL DO PROJETO

```bash
zelo-api/
├── .env # Variáveis de ambiente (não commitar)
├── .env.example # Template de variáveis
├── .gitignore # Arquivos a ignorar no git
├── .python-version # Versão do Python (3.13)
├── docker-compose.yml # PostgreSQL com Docker
├── requirements.txt # Dependências Python
├── alembic.ini # Configuração Alembic
├── alembic/
│ ├── env.py # Configuração ambiente migrations
│ └── versions/ # Arquivos de migration
│ └── abc123_initial_migration.py
├── app/
│ ├── **init**.py
│ ├── main.py # Ponto de entrada da aplicação
│ │
│ ├── core/ # Configurações e fundações
│ │ ├── **init**.py
│ │ ├── config.py # Settings (variáveis de ambiente)
│ │ ├── database.py # Conexão com banco
│ │ ├── security.py # Hash de senha, JWT
│ │ └── exceptions.py # Exceções personalizadas
│ │
│ ├── models/ # Modelos SQLAlchemy
│ │ ├── **init**.py
│ │ ├── base.py # Base declarativa
│ │ ├── salon.py # Modelo Salon
│ │ └── professional.py # Modelo Professional
│ │
│ ├── schemas/ # Schemas Pydantic
│ │ ├── **init**.py
│ │ ├── salon.py # Schemas de Salon
│ │ ├── professional.py # Schemas de Professional
│ │ └── auth.py # Schemas de autenticação
│ │
│ ├── services/ # Lógica de negócio
│ │ ├── **init**.py
│ │ ├── salon_service.py
│ │ ├── professional_service.py
│ │ └── auth_service.py
│ │
│ ├── api/
│ │ ├── **init**.py
│ │ └── v1/
│ │ ├── **init**.py
│ │ ├── router.py # Router principal v1
│ │ ├── dependencies.py # Dependencies FastAPI
│ │ └── endpoints/
│ │ ├── **init**.py
│ │ ├── auth.py
│ │ ├── professionals.py
│ │ └── salons.py
│ │
│ └── utils/ # Funções auxiliares genéricas
│ ├── **init**.py
│ └── jwt_helpers.py # Funções JWT
│
└── tests/ # Testes (futuro)
├── **init**.py
└── test_security.py
```

# ROTAS DISPONÍVEIS NA API

```bash
BASE URL: http://localhost:8000/api/v1

AUTENTICAÇÃO:
├── POST /auth/register - Criar conta (salão + owner)
├── POST /auth/login - Fazer login
└── POST /auth/login/select-salon - Login em salão específico

PROFISSIONAIS:
├── GET /professionals/me - Ver próprio perfil
├── PUT /professionals/me - Atualizar próprio perfil
├── GET /professionals/ - Listar profissionais do salão
├── POST /professionals/ - Adicionar profissional [ADMIN/OWNER]
├── PUT /professionals/{id} - Atualizar profissional [ADMIN/OWNER]
└── POST /professionals/{id}/deactivate - Desativar profissional [ADMIN/OWNER]

SALÕES:
├── GET /salons/my-salon - Ver salão atual
├── GET /salons/my-salon/with-professionals - Ver salão + equipe
├── PUT /salons/my-salon - Atualizar salão [OWNER]
├── POST /salons/my-salon/deactivate - Desativar salão [OWNER]
└── POST /salons/my-salon/reactivate - Reativar salão [OWNER]

UTILITÁRIOS:
├── GET / - Informações da API
├── GET /health - Health check
├── GET /docs - Documentação Swagger
└── GET /redoc - Documentação ReDoc
```

# EXEMPLO DE USO - FLUXO COMPLETO

### 1. REGISTRAR NOVO SALÃO

```python
POST /api/v1/auth/register
{
"email": "dono@salao.com",
"password": "senha123456",
"name": "João Silva",
"salon_name": "Salão Beleza Total",
"salon_address": "Rua das Flores, 123",
"salon_phone": "(41) 99999-9999"
}

Response:
{
"access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
"token_type": "bearer",
"professional_id": 1,
"salon_id": 1,
"message": "Conta criada com sucesso!"
}
```

### 2. FAZER LOGIN

```python
POST /api/v1/auth/login
{
"email": "dono@salao.com",
"password": "senha123456"
}

Response:
{
"access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
"token_type": "bearer",
"user": {
"id": 1,
"email": "dono@salao.com",
"name": "João Silva",
"role": "OWNER",
"salon_id": 1,
"salon_name": "Salão Beleza Total"
}
}
```

### 3. VER PRÓPRIO PERFIL (com token)

```python
GET /api/v1/professionals/me
Headers: Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...

Response:
{
"id": 1,
"email": "dono@salao.com",
"name": "João Silva",
"role": "OWNER",
"is_active": true,
"salon_id": 1,
"created_at": "2024-01-15T10:30:00",
"updated_at": "2024-01-15T10:30:00"
}
```

### 4. ADICIONAR PROFISSIONAL AO SALÃO

```python
POST /api/v1/professionals/
Headers: Authorization: Bearer [token]
{
"email": "maria@email.com",
"password": "senha123456",
"name": "Maria Santos",
"role": "PROFESSIONAL"
}

Response:
{
"id": 2,
"email": "maria@email.com",
"name": "Maria Santos",
"role": "PROFESSIONAL",
"is_active": true,
"salon_id": 1,
"created_at": "2024-01-15T11:00:00",
"updated_at": "2024-01-15T11:00:00"
}
```

### 5. LISTAR PROFISSIONAIS DO SALÃO

```python
GET /api/v1/professionals/
Headers: Authorization: Bearer [token]

Response:
[
{
"id": 1,
"email": "dono@salao.com",
"name": "João Silva",
"role": "OWNER",
"is_active": true
},
{
"id": 2,
"email": "maria@email.com",
"name": "Maria Santos",
"role": "PROFESSIONAL",
"is_active": true
}
]
```

### 6. VER DADOS DO SALÃO

```python
GET /api/v1/salons/my-salon
Headers: Authorization: Bearer [token]

Response:
{
"id": 1,
"name": "Salão Beleza Total",
"address": "Rua das Flores, 123",
"phone": "(41) 99999-9999",
"is_active": true,
"created_at": "2024-01-15T10:30:00",
"updated_at": "2024-01-15T10:30:00"
}
```
