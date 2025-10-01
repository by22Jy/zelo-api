# 🏗️ Guia de Workflow - Sistema de Salão com FastAPI

## 📚 Índice

1. [Arquitetura em Camadas](#arquitetura-em-camadas)
2. [Estrutura de Pastas](#estrutura-de-pastas)
3. [Workflow Passo a Passo](#workflow-passo-a-passo)
4. [Core vs Utils](#core-vs-utils)
5. [Fluxo de Requisição](#fluxo-de-requisição)
6. [Exemplo Prático Completo](#exemplo-prático-completo)
7. [Checklist](#checklist)

---

## 🏗️ Arquitetura em Camadas

### Estrutura Recomendada

```
app/
├── core/                    # Configurações e fundações do sistema
│   ├── config.py           # Variáveis de ambiente, settings
│   ├── database.py         # Conexão com banco, SessionLocal
│   ├── security.py         # Funções de hash, JWT, autenticação
│   └── exceptions.py       # Exceções personalizadas
│
├── models/                  # Camada de DADOS (SQLAlchemy)
│   ├── salon.py
│   ├── professional.py
│   └── service.py          # (futuro)
│
├── schemas/                 # Camada de VALIDAÇÃO (Pydantic)
│   ├── salon.py
│   ├── professional.py
│   └── auth.py
│
├── services/                # Camada de LÓGICA DE NEGÓCIO
│   ├── salon_service.py
│   ├── professional_service.py
│   └── auth_service.py
│
├── api/
│   └── v1/
│       ├── endpoints/       # Camada de ROTAS (Controllers)
│       │   ├── auth.py
│       │   ├── salons.py
│       │   └── professionals.py
│       ├── dependencies.py  # Dependencies do FastAPI
│       └── router.py        # Agrupa todos os routers
│
├── utils/                   # Funções auxiliares GENÉRICAS
│   ├── datetime_utils.py   # Formatar datas, calcular diferenças
│   ├── string_utils.py     # Slugify, capitalize, etc
│   └── validators.py       # Validadores customizados
│
├── alembic/                 # Migrations
│   └── versions/
│
└── main.py                  # Ponto de entrada da aplicação
```

---

## 📋 Workflow Passo a Passo

### 1️⃣ Criar Modelo (models/)

**Quando:** Você precisa de uma nova entidade no banco de dados

**O que vai aqui:**
- Classes SQLAlchemy (tabelas do banco)
- Relacionamentos entre tabelas
- Constraints (unique, foreign key, etc)

**Exemplo:**
```python
# models/service.py
from sqlalchemy import Column, Integer, String, Numeric, ForeignKey
from app.core.database import Base

class Service(Base):
    __tablename__ = 'services'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    price = Column(Numeric(10, 2), nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    salon_id = Column(Integer, ForeignKey('salons.id'), nullable=False)
    
    # Relacionamento
    salon = relationship("Salon", back_populates="services")
```

---

### 2️⃣ Migração Alembic

**Quando:** Após criar/modificar qualquer modelo

**Comandos:**
```bash
# Gerar migration automática
alembic revision --autogenerate -m "Add service model"

# Aplicar migration
alembic upgrade head

# Reverter migration (se necessário)
alembic downgrade -1
```

**⚠️ Importante:** Sempre revise a migration gerada antes de aplicar!

---

### 3️⃣ Criar Schemas (schemas/)

**Quando:** Você precisa validar dados de entrada/saída da API

**O que vai aqui:**
- Classes Pydantic para validação
- Diferentes schemas para Create, Update, Response
- Validadores customizados

**Exemplo:**
```python
# schemas/service.py
from pydantic import BaseModel, Field
from decimal import Decimal
from typing import Optional

# Para CRIAR serviço
class ServiceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    price: Decimal = Field(..., ge=0)
    duration_minutes: int = Field(..., ge=5, le=480)

# Para ATUALIZAR serviço
class ServiceUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    price: Optional[Decimal] = Field(None, ge=0)
    duration_minutes: Optional[int] = Field(None, ge=5, le=480)

# Para RESPOSTA da API
class ServiceResponse(BaseModel):
    id: int
    name: str
    price: Decimal
    duration_minutes: int
    salon_id: int
    
    class Config:
        from_attributes = True
```

**🔑 Diferença entre Model e Schema:**
- **Model** = Como os dados são **armazenados** (banco de dados)
- **Schema** = Como os dados são **validados** e **trafegados** (API)

---

### 4️⃣ Criar Service (services/)

**Quando:** Você tem LÓGICA DE NEGÓCIO complexa

**O que vai aqui:**
- Regras de negócio
- Operações que envolvem múltiplas tabelas
- Validações de negócio (não apenas de formato)
- Operações CRUD complexas

**Exemplo:**
```python
# services/service_service.py
from sqlalchemy.orm import Session
from app.models.service import Service
from app.schemas.service import ServiceCreate, ServiceUpdate
from app.core.exceptions import DuplicateServiceException, InvalidPriceException

class ServiceService:
    
    @staticmethod
    def create_service(db: Session, data: ServiceCreate, salon_id: int) -> Service:
        """
        Cria um serviço com regras de negócio.
        
        REGRAS:
        - Nome deve ser único no salão
        - Preço não pode ser negativo
        - Salão precisa estar ativo
        """
        
        # Validação de negócio: nome único no salão
        existing = db.query(Service).filter(
            Service.name == data.name,
            Service.salon_id == salon_id
        ).first()
        
        if existing:
            raise DuplicateServiceException(f"Serviço '{data.name}' já existe neste salão")
        
        # Validação de negócio: preço válido
        if data.price < 0:
            raise InvalidPriceException("Preço não pode ser negativo")
        
        # Criar serviço
        service = Service(
            name=data.name,
            price=data.price,
            duration_minutes=data.duration_minutes,
            salon_id=salon_id
        )
        
        db.add(service)
        db.commit()
        db.refresh(service)
        
        return service
    
    @staticmethod
    def get_salon_services(db: Session, salon_id: int) -> list[Service]:
        """Retorna todos os serviços de um salão"""
        return db.query(Service).filter(
            Service.salon_id == salon_id
        ).all()
    
    @staticmethod
    def update_service(
        db: Session, 
        service_id: int, 
        data: ServiceUpdate, 
        salon_id: int
    ) -> Service:
        """Atualiza um serviço (apenas do mesmo salão)"""
        
        service = db.query(Service).filter(
            Service.id == service_id,
            Service.salon_id == salon_id
        ).first()
        
        if not service:
            raise ServiceNotFoundException()
        
        # Atualizar apenas campos fornecidos
        update_data = data.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(service, key, value)
        
        db.commit()
        db.refresh(service)
        
        return service
```

**❓ Por que separar em Service?**
- ✅ Endpoint fica **limpo** (só recebe request e chama service)
- ✅ Service pode ser **reutilizado** em outros lugares
- ✅ **Testes** ficam mais fáceis
- ✅ Lógica de negócio fica **centralizada**

---

### 5️⃣ Core vs Utils

#### CORE/ - Fundações do Sistema

**Quando usar:** Para coisas **essenciais** e **específicas** do seu projeto

**O que vai aqui:**

| Arquivo | Propósito | Exemplo |
|---------|-----------|---------|
| `config.py` | Configurações do sistema | DATABASE_URL, SECRET_KEY |
| `database.py` | Conexão com banco | SessionLocal, get_db() |
| `security.py` | Segurança e autenticação | Hash de senha, JWT |
| `exceptions.py` | Exceções do negócio | ProfessionalInactiveException |

**Características:**
- ✅ Específico do seu projeto
- ✅ Essencial para o funcionamento
- ✅ Usado em todo o projeto
- ❌ NÃO é reutilizável em outros projetos

---

#### UTILS/ - Funções Auxiliares Genéricas

**Quando usar:** Para funções **genéricas** e **reutilizáveis**

**O que vai aqui:**

| Arquivo | Propósito | Exemplo |
|---------|-----------|---------|
| `datetime_utils.py` | Manipulação de datas | Formatar, calcular diferenças |
| `string_utils.py` | Manipulação de strings | Slugify, remover acentos |
| `file_utils.py` | Manipulação de arquivos | Upload, validação |
| `validators.py` | Validadores gerais | CPF, telefone, CEP |
| `formatters.py` | Formatadores | Moeda, porcentagem |

**Características:**
- ✅ Genérico (poderia usar em qualquer projeto)
- ✅ Sem lógica de negócio
- ✅ Funções puras (entrada → saída)
- ✅ Fácil de testar isoladamente

**Exemplos:**

```python
# ❌ NÃO vai em utils (é específico do negócio)
def check_professional_can_access(professional, salon_id):
    """Isso é regra de negócio específica do seu sistema!"""
    if not professional.is_active:
        raise ProfessionalInactiveException()

# ✅ VAI em utils (é genérico)
def format_phone_number(phone: str) -> str:
    """Remove formatação de telefone: (11) 98888-8888 → 11988888888"""
    return re.sub(r'[^\d]', '', phone)

# ✅ VAI em utils (é genérico)
def calculate_age(birth_date: date) -> int:
    """Calcula idade a partir da data de nascimento"""
    today = date.today()
    return today.year - birth_date.year - (
        (today.month, today.day) < (birth_date.month, birth_date.day)
    )

# ✅ VAI em utils (é genérico)
def slugify(text: str) -> str:
    """Transforma texto em slug: 'João Silva' → 'joao-silva'"""
    import unicodedata
    text = unicodedata.normalize('NFKD', text)
    text = text.encode('ascii', 'ignore').decode('ascii')
    text = text.lower().strip()
    return re.sub(r'[^\w\s-]', '', text).replace(' ', '-')
```

**🎯 Regra de Ouro:**
> **Se você consegue copiar a função para outro projeto sem modificar nada = UTILS**
> 
> **Se a função depende das regras do seu negócio = SERVICE ou CORE**

---

### 6️⃣ Criar Endpoints (api/v1/endpoints/)

**Quando:** Você precisa expor funcionalidade via API

**O que vai aqui:**
- Definição de rotas (GET, POST, PUT, DELETE)
- Validação de entrada (schemas)
- Chamada para services
- Retorno de resposta

**Exemplo:**
```python
# api/v1/endpoints/services.py
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.v1.dependencies import get_current_professional
from app.schemas.service import ServiceCreate, ServiceUpdate, ServiceResponse
from app.services.service_service import ServiceService
from app.models.professional import Professional, ProfessionalRole
from app.core.exceptions import InsufficientPermissionsException

router = APIRouter(prefix="/services", tags=["Services"])

@router.post("/", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
def create_service(
    data: ServiceCreate,
    current_professional: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Cria um novo serviço no salão.
    
    Apenas OWNER e ADMIN podem criar serviços.
    """
    
    # Verificar permissão
    if current_professional.role not in [ProfessionalRole.OWNER, ProfessionalRole.ADMIN]:
        raise InsufficientPermissionsException("OWNER ou ADMIN")
    
    # Delegar lógica para o service
    service = ServiceService.create_service(
        db=db,
        data=data,
        salon_id=current_professional.salon_id
    )
    
    return service

@router.get("/", response_model=list[ServiceResponse])
def list_services(
    current_professional: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """Lista todos os serviços do salão"""
    
    services = ServiceService.get_salon_services(
        db=db,
        salon_id=current_professional.salon_id
    )
    
    return services

@router.put("/{service_id}", response_model=ServiceResponse)
def update_service(
    service_id: int,
    data: ServiceUpdate,
    current_professional: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """Atualiza um serviço existente"""
    
    # Verificar permissão
    if current_professional.role not in [ProfessionalRole.OWNER, ProfessionalRole.ADMIN]:
        raise InsufficientPermissionsException("OWNER ou ADMIN")
    
    service = ServiceService.update_service(
        db=db,
        service_id=service_id,
        data=data,
        salon_id=current_professional.salon_id
    )
    
    return service
```

**❌ Endpoint NUNCA deve ter:**
- Lógica de negócio complexa
- Queries SQL diretas
- Validações de regra de negócio

**✅ Endpoint DEVE ter:**
- Validação de permissões
- Validação de entrada (schemas)
- Chamada para service
- Tratamento de exceções (se necessário)

---

### 7️⃣ Router.py - Agregador de Rotas

**Localização:** `app/api/v1/router.py`

**Propósito:** Agregar TODOS os routers dos endpoints em um só lugar

**Exemplo:**
```python
# api/v1/router.py
from fastapi import APIRouter
from app.api.v1.endpoints import auth, professionals, salons, services

api_router = APIRouter()

# Incluir todos os routers dos endpoints
api_router.include_router(auth.router)
api_router.include_router(professionals.router)
api_router.include_router(salons.router)
api_router.include_router(services.router)
```

**No main.py:**
```python
# main.py
from fastapi import FastAPI
from app.api.v1.router import api_router

app = FastAPI(
    title="Sistema de Salão API",
    version="1.0.0"
)

# Incluir o router principal com prefixo /api/v1
app.include_router(api_router, prefix="/api/v1")

# Agora suas rotas ficam:
# POST /api/v1/auth/login
# GET /api/v1/professionals/me
# POST /api/v1/services
# GET /api/v1/services
```

**🎯 Por que fazer isso?**
- ✅ Facilita versionamento da API (v1, v2, v3)
- ✅ Organização centralizada
- ✅ Fácil ver todas as rotas de uma vez
- ✅ Prefixo global (/api/v1) em um só lugar

---

## 📊 Fluxo de Requisição

```
Cliente faz requisição: POST /api/v1/services
                    ↓
            main.py (FastAPI app)
                    ↓
        api/v1/router.py (agrupa routers)
                    ↓
    api/v1/endpoints/services.py (valida entrada, permissões)
                    ↓
    services/service_service.py (executa lógica de negócio)
                    ↓
        models/service.py (acessa banco de dados)
                    ↓
        core/database.py (conexão com banco)
                    ↓
            PostgreSQL (persiste dados)
                    ↓
            Retorna resposta
                    ↓
                Cliente
```

---

## 🎯 Exemplo Prático Completo

### Criar funcionalidade de **Serviços do Salão**:

#### **Passo 1: Criar Modelo**
```bash
# Criar arquivo: models/service.py
# Definir: Tabela services com colunas e relacionamentos
```

#### **Passo 2: Gerar Migration**
```bash
alembic revision --autogenerate -m "Add service model"
alembic upgrade head
```

#### **Passo 3: Criar Schemas**
```bash
# Criar arquivo: schemas/service.py
# Definir: ServiceCreate, ServiceUpdate, ServiceResponse
```

#### **Passo 4: Criar Service**
```bash
# Criar arquivo: services/service_service.py
# Definir: Lógica de negócio (validações, regras)
```

#### **Passo 5: Criar Endpoint**
```bash
# Criar arquivo: api/v1/endpoints/services.py
# Definir: Rotas HTTP (POST, GET, PUT, DELETE)
```

#### **Passo 6: Registrar no Router**
```python
# Editar: api/v1/router.py
# Adicionar: api_router.include_router(services.router)
```

#### **Passo 7: Testar**
```bash
# Rodar servidor
uvicorn app.main:app --reload

# Acessar documentação interativa
# http://localhost:8000/docs

# Testar endpoint
# POST /api/v1/services
```

---

## ✅ Checklist - Nova Funcionalidade

Ao criar uma nova funcionalidade, siga esta ordem:

- [ ] **1. Criar modelo** em `models/`
  - [ ] Definir tabela, colunas, tipos
  - [ ] Definir relacionamentos
  - [ ] Adicionar constraints (unique, foreign key)

- [ ] **2. Gerar e aplicar migration**
  ```bash
  alembic revision --autogenerate -m "Descrição"
  alembic upgrade head
  ```

- [ ] **3. Criar schemas** em `schemas/`
  - [ ] Schema para Create
  - [ ] Schema para Update (campos opcionais)
  - [ ] Schema para Response

- [ ] **4. Criar service** em `services/` (se tiver lógica complexa)
  - [ ] Implementar regras de negócio
  - [ ] Validações específicas
  - [ ] Operações CRUD

- [ ] **5. Criar endpoint** em `api/v1/endpoints/`
  - [ ] Definir rotas HTTP
  - [ ] Validar permissões
  - [ ] Chamar service
  - [ ] Documentar com docstrings

- [ ] **6. Registrar router** em `api/v1/router.py`
  - [ ] Importar router do endpoint
  - [ ] Adicionar com include_router()

- [ ] **7. Testar**
  - [ ] Testar no Swagger (/docs)
  - [ ] Testar casos de sucesso
  - [ ] Testar casos de erro
  - [ ] Criar testes automatizados (futuro)

---

## 📝 Dicas Finais

### **Organização de Código**

1. **Um arquivo por entidade**
   - ✅ `models/service.py`, `schemas/service.py`, `services/service_service.py`
   - ❌ Não misturar várias entidades em um arquivo

2. **Nomes consistentes**
   - Model: `Service`
   - Schema Create: `ServiceCreate`
   - Schema Response: `ServiceResponse`
   - Service class: `ServiceService`
   - Endpoint file: `services.py`

3. **Imports organizados**
   ```python
   # Bibliotecas padrão
   from datetime import datetime
   
   # Bibliotecas terceiras
   from fastapi import APIRouter, Depends
   from sqlalchemy.orm import Session
   
   # Imports locais
   from app.models.service import Service
   from app.schemas.service import ServiceCreate
   ```

### **Boas Práticas**

- ✅ Use type hints em todas as funções
- ✅ Documente funções complexas
- ✅ Use exceções personalizadas
- ✅ Mantenha endpoints limpos (máximo 20 linhas)
- ✅ Lógica de negócio sempre nos services
- ✅ Sempre revise migrations antes de aplicar
- ✅ Use Pydantic para validação de dados

---

## 🚀 Resumo

**Fluxo de Desenvolvimento:**
```
Modelo → Migration → Schema → Service → Endpoint → Router → Teste
```

**Lembre-se:**
- **Models** = Banco de dados (SQLAlchemy)
- **Schemas** = Validação API (Pydantic)
- **Services** = Lógica de negócio
- **Endpoints** = Rotas HTTP (controllers)
- **Core** = Fundações específicas do projeto
- **Utils** = Funções genéricas reutilizáveis

---

**Criado para:** Sistema de Gerenciamento de Salão  
**Framework:** FastAPI + SQLAlchemy + Alembic  
**Versão:** 1.0