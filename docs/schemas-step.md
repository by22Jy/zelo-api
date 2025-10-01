# 📋 Próximo Passo: Criar Schemas (Pydantic)

## 🎯 Objetivo

Criar schemas de validação para entrada e saída de dados da API.

---

## 📂 Estrutura a Criar

```
app/
├── schemas/
│   ├── __init__.py          # ← CRIAR
│   ├── salon.py             # ← CRIAR
│   ├── professional.py      # ← CRIAR
│   └── auth.py              # ← CRIAR
```

---

## 📝 Por que precisamos de Schemas?

### **Models vs Schemas:**

| Models (SQLAlchemy) | Schemas (Pydantic) |
|---------------------|-------------------|
| Como dados são **armazenados** | Como dados são **validados** |
| Estrutura do banco | Estrutura da API |
| Colunas, tipos SQL | Campos, validações |
| `password_hash` | `password` (sem hash) |

### **Exemplo prático:**

```python
# ❌ SEM Schema - Aceita qualquer coisa
@app.post("/salons")
def create_salon(data: dict):  # Perigoso!
    salon = Salon(**data)  # E se data tiver campos errados?
    
# ✅ COM Schema - Valida automaticamente
@app.post("/salons")
def create_salon(data: SalonCreate):  # Valida tudo!
    salon = Salon(**data.model_dump())  # Seguro!
```

---

## 🎨 Tipos de Schemas

Para cada entidade, criamos 3 schemas principais:

### **1. Create (Criação)**
```python
class SalonCreate(BaseModel):
    name: str
    address: str
    phone: str
    # SEM id, created_at, updated_at (gerados automaticamente)
```

### **2. Update (Atualização)**
```python
class SalonUpdate(BaseModel):
    name: Optional[str] = None  # Todos opcionais
    address: Optional[str] = None
    phone: Optional[str] = None
```

### **3. Response (Resposta)**
```python
class SalonResponse(BaseModel):
    id: int
    name: str
    address: str
    phone: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)
```

---

## 📋 Schemas a Criar

### **1. app/schemas/salon.py**

Schemas para o modelo Salon:
- `SalonBase` (campos comuns)
- `SalonCreate` (criar salão)
- `SalonUpdate` (atualizar salão)
- `SalonResponse` (retornar salão)
- `SalonWithProfessionals` (salão + lista de profissionais)

---

### **2. app/schemas/professional.py**

Schemas para o modelo Professional:
- `ProfessionalBase` (campos comuns)
- `ProfessionalCreate` (adicionar profissional ao salão)
- `ProfessionalUpdate` (atualizar profissional)
- `ProfessionalResponse` (retornar profissional)
- `ProfessionalWithSalon` (profissional + dados do salão)

---

### **3. app/schemas/auth.py**

Schemas específicos para autenticação:
- `RegisterRequest` (registrar novo salão + owner)
- `LoginRequest` (login)
- `LoginResponse` (token + dados do usuário)
- `TokenResponse` (apenas token)
- `RefreshTokenRequest` (renovar token)

---

## 🔑 Validações Importantes

### **Email:**
```python
from pydantic import EmailStr

email: EmailStr  # Valida formato automaticamente
```

### **Senha:**
```python
from pydantic import Field

password: str = Field(..., min_length=8, max_length=100)
```

### **Telefone:**
```python
phone: str = Field(..., pattern=r'^\(\d{2}\) \d{4,5}-\d{4}$')
# Formato: (41) 99999-9999
```

### **Datas:**
```python
from datetime import datetime

created_at: datetime  # Pydantic converte automaticamente
```

---

## ✅ Checklist de Criação

- [ ] **1. Criar pasta** `app/schemas/`
- [ ] **2. Criar** `app/schemas/__init__.py`
- [ ] **3. Criar** `app/schemas/salon.py`
  - [ ] SalonBase
  - [ ] SalonCreate
  - [ ] SalonUpdate
  - [ ] SalonResponse
- [ ] **4. Criar** `app/schemas/professional.py`
  - [ ] ProfessionalBase
  - [ ] ProfessionalCreate
  - [ ] ProfessionalUpdate
  - [ ] ProfessionalResponse
- [ ] **5. Criar** `app/schemas/auth.py`
  - [ ] RegisterRequest
  - [ ] LoginRequest
  - [ ] LoginResponse
  - [ ] TokenResponse
- [ ] **6. Testar imports**
  ```bash
  uv run python -c "from app.schemas import SalonCreate, ProfessionalCreate; print('✅ OK')"
  ```

---

## 🧪 Como Testar Schemas

Crie um arquivo temporário para testar:

```python
# test_schemas.py
from app.schemas.salon import SalonCreate
from pydantic import ValidationError

# ✅ Teste válido
try:
    salon = SalonCreate(
        name="Salão Teste",
        address="Rua X, 123",
        phone="(41) 99999-9999"
    )
    print(f"✅ Schema válido: {salon}")
except ValidationError as e:
    print(f"❌ Erro: {e}")

# ❌ Teste inválido (falta campo obrigatório)
try:
    salon = SalonCreate(
        name="Salão Teste"
        # Falta address e phone!
    )
except ValidationError as e:
    print(f"✅ Validação funcionou: {e.error_count()} erros")
```

---

## 📚 Conceitos Importantes

### **1. from_attributes (antigo orm_mode)**

Permite converter model SQLAlchemy → Schema Pydantic:

```python
class SalonResponse(BaseModel):
    id: int
    name: str
    
    model_config = ConfigDict(from_attributes=True)

# Uso:
salon_db = db.query(Salon).first()  # Model SQLAlchemy
salon_schema = SalonResponse.from_orm(salon_db)  # Schema Pydantic
```

### **2. model_dump() (antigo dict())**

Converte Schema → dict para criar Model:

```python
salon_data = SalonCreate(name="Teste", ...)
salon_dict = salon_data.model_dump()  # {'name': 'Teste', ...}
salon_db = Salon(**salon_dict)
```

### **3. exclude_unset**

Útil em Updates - ignora campos não enviados:

```python
update_data = ProfessionalUpdate(name="João")  # Só name
update_dict = update_data.model_dump(exclude_unset=True)
# {'name': 'João'}  ← Não inclui email, phone, etc
```

---

## 🎯 Próximos Passos Após Schemas

Depois de criar os schemas:

**➡️ SERVICES** (Lógica de negócio)
- `app/services/salon_service.py`
- `app/services/professional_service.py`
- `app/services/auth_service.py`

---

## 💡 Dicas

1. **Comece simples:** Crie primeiro schemas básicos, depois adiciona validações complexas
2. **Reaproveite código:** Use herança de schemas (SalonBase → SalonCreate)
3. **Documente:** Adicione docstrings e Field(description="...")
4. **Teste sempre:** Valide que schemas aceitam/rejeitam dados corretos

---

## ❓ Quer que eu crie os arquivos?

Posso te mostrar o código completo de todos os schemas agora! 🚀
