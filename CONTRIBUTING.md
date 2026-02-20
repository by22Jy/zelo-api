# Guia de Contribuição - Zelo API

Obrigado pelo interesse em contribuir com o Zelo API! Este documento fornece todas as informações necessárias para começar a contribuir com o projeto.

## 📋 Índice

- [Código de Conduta](#código-de-conduta)
- [Como Começar](#como-começar)
- [Configuração do Ambiente](#configuração-do-ambiente)
- [Padrões de Código](#padrões-de-código)
- [Fluxo de Trabalho](#fluxo-de-trabalho)
- [Testes](#testes)
- [Commits](#commits)
- [Pull Requests](#pull-requests)
- [Dúvidas e Suporte](#dúvidas-e-suporte)

---

## Código de Conduta

Este projeto segue um código de conduta baseado em respeito e colaboração. Esperamos que todos os contribuidores:

- Sejam respeitosos e inclusivos
- Aceitem críticas construtivas
- Foquem no que é melhor para a comunidade
- Mostrem empatia com outros membros

## Como Começar

### Pré-requisitos

- **Python 3.13+**
- **PostgreSQL 15+**
- **Git**
- **Docker** (recomendado para ambiente de desenvolvimento)
- **Make** (opcional, mas recomendado)

### Ferramentas Recomendadas

- Editor: VSCode, PyCharm, ou qualquer editor com suporte a Python
- Extensões úteis: Python, Pylance, Ruff

---

## Configuração do Ambiente

### 1. Fork e Clone

```bash
# Faça um fork do repositório no GitHub
# Clone seu fork
git clone https://github.com/SEU_USERNAME/zelo-api.git
cd zelo-api

# Adicione o repositório upstream
git remote add upstream https://github.com/fsimoes81/zelo-api.git
```

### 2. Ambiente Virtual

```bash
# Crie e ative o ambiente virtual
python -m venv .venv

# Linux/Mac
source .venv/bin/activate

# Windows
.venv\Scripts\activate
```

### 3. Instalação de Dependências

```bash
# Instale as dependências
pip install -r requirements.txt

# Ou usando uv (mais rápido)
uv sync
```

### 4. Configuração do Banco de Dados

```bash
# Usando Docker (recomendado)
make docker-up

# Aguarde os containers iniciarem
sleep 3

# Aplique as migrations
make db-upgrade

# Configure o banco de testes
make test-db-upgrade
```

### 5. Variáveis de Ambiente

```bash
# Copie o arquivo de exemplo
cp .env.example .env

# Edite com suas configurações
# Mínimo necessário:
# - DATABASE_URL
# - SECRET_KEY
```

### 6. Verifique a Instalação

```bash
# Rode os testes
make test

# Inicie o servidor
make run

# Acesse http://localhost:8000/docs
```

---

## Padrões de Código

### Estilo de Código

Este projeto segue **PEP 8** com algumas customizações:

- **Line length:** 120 caracteres
- **Linter:** Ruff
- **Formatter:** Ruff

### Verificando e Corrigindo Estilo

```bash
# Verificar problemas
ruff check .

# Corrigir automaticamente
ruff check --fix .

# Formatar código
ruff format .
```

### Type Hints

Use type hints em todas as funções:

```python
# ✅ Bom
def get_user(user_id: int) -> User:
    return db.query(User).filter(User.id == user_id).first()

# ❌ Evite
def get_user(user_id):
    return db.query(User).filter(User.id == user_id).first()
```

### Docstrings

Documente funções públicas com docstrings:

```python
def calculate_availability(
    professional_id: int,
    date: date,
    service_id: int
) -> list[datetime]:
    """
    Calcula os horários disponíveis para um profissional.
    
    Args:
        professional_id: ID do profissional
        date: Data para verificar disponibilidade
        service_id: ID do serviço
        
    Returns:
        Lista de datetime com horários disponíveis
        
    Raises:
        ValueError: Se profissional ou serviço não existir
    """
    pass
```

### Imports

Organize imports em grupos:

```python
# 1. Standard library
from datetime import datetime
from typing import Optional

# 2. Third-party
from fastapi import HTTPException
from sqlalchemy.orm import Session

# 3. Local imports
from app.models import User
from app.schemas import UserCreate
```

---

## Fluxo de Trabalho

### 1. Mantenha seu Fork Atualizado

```bash
# Busque as últimas mudanças do upstream
git fetch upstream

# Mescle com sua branch main
git checkout main
git merge upstream/main
```

### 2. Crie uma Branch

```bash
# Nome descritivo
git checkout -b feature/adicionar-nova-funcionalidade
# ou
git checkout -b fix/corrigir-bug-agendamento
# ou
git checkout -b docs/melhorar-readme
```

### 3. Faça suas Mudanças

- Faça commits pequenos e focados
- Siga os padrões de código
- Adicione testes
- Atualize documentação se necessário

### 4. Teste suas Mudanças

```bash
# Rode todos os testes
make test

# Rode com cobertura
make test-cov

# Teste específico
make test-one file=tests/integration/test_appointments.py
```

### 5. Commit e Push

```bash
git add .
git commit -m "tipo: descrição da mudança"
git push origin feature/adicionar-nova-funcionalidade
```

### 6. Abra um Pull Request

- Vá ao GitHub e abra um PR
- Preencha o template
- Aguarde revisão

---

## Testes

### Estrutura de Testes

```
tests/
├── unit/          # Testes unitários (rápidos, sem DB)
├── integration/   # Testes de integração (com DB)
├── performance/   # Benchmarks e testes de performance
└── conftest.py    # Fixtures compartilhadas
```

### Rodando Testes

```bash
# Todos os testes
make test

# Apenas unitários (rápidos)
make test-unit

# Apenas integração
make test-integration

# Com cobertura
make test-cov

# Com debug
make test-debug

# Performance
make test-performance
```

### Escrevendo Testes

```python
def test_create_appointment_success(client: TestClient, db: Session):
    """Testa criação de agendamento com dados válidos."""
    # Arrange
    appointment_data = {
        "service_id": 1,
        "appointment_date": "2025-11-20",
        "appointment_time": "14:00:00",
        "customer": {
            "name": "João Silva",
            "phone": "(41) 99999-9999"
        }
    }
    
    # Act
    response = client.post("/api/v1/public/salon/slug/appointments", 
                          json=appointment_data)
    
    # Assert
    assert response.status_code == 201
    assert response.json()["status"] == "CONFIRMED"
```

### Cobertura Mínima

- **Meta:** 80% de cobertura
- **Novo código:** Deve incluir testes
- **Bug fixes:** Devem incluir teste que reproduce o bug

---

## Commits

### Formato

Seguimos [Conventional Commits](https://www.conventionalcommits.org/):

```
tipo(escopo): descrição

[corpo opcional]

[footer opcional]
```

### Tipos

- `feat`: Nova funcionalidade
- `fix`: Correção de bug
- `docs`: Documentação
- `style`: Formatação (não afeta código)
- `refactor`: Refatoração
- `test`: Testes
- `chore`: Manutenção
- `perf`: Performance

### Exemplos

```bash
# ✅ Bons commits
git commit -m "feat: adicionar endpoint de cancelamento de agendamento"
git commit -m "fix: corrigir cálculo de disponibilidade com intervalos"
git commit -m "docs: adicionar exemplos de uso da API"
git commit -m "test: adicionar testes para sistema de intervalos"

# ❌ Evite
git commit -m "update"
git commit -m "fix bug"
git commit -m "changes"
```

### Escopos Comuns

- `appointments`: Agendamentos
- `availability`: Disponibilidade
- `auth`: Autenticação
- `db`: Banco de dados
- `api`: API endpoints
- `perf`: Performance

---

## Pull Requests

### Checklist

Antes de abrir um PR:

- [ ] Código segue os padrões do projeto
- [ ] Testes foram adicionados/atualizados
- [ ] Todos os testes passam
- [ ] Documentação foi atualizada (se necessário)
- [ ] Commits seguem o padrão
- [ ] Branch está atualizada com main
- [ ] Não há conflitos

### Template

Ao abrir um PR, inclua:

```markdown
## Descrição
[Descreva as mudanças]

## Tipo de Mudança
- [ ] Bug fix
- [ ] Nova funcionalidade
- [ ] Breaking change
- [ ] Documentação

## Como Testar
[Passos para testar]

## Checklist
- [ ] Testes passando
- [ ] Cobertura mantida/acima de 80%
- [ ] Documentação atualizada
```

### Revisão

- Responda a todos os comentários
- Faça as alterações solicitadas
- Mantenha discussões respeitosas
- Aprenda com o feedback

---

## Estrutura do Projeto

```
zelo-api/
├── app/
│   ├── api/           # Endpoints da API
│   ├── core/          # Configurações e segurança
│   ├── models/        # Modelos SQLAlchemy
│   ├── schemas/       # Schemas Pydantic
│   ├── services/      # Lógica de negócio
│   └── main.py        # Entrada da aplicação
├── tests/
│   ├── unit/          # Testes unitários
│   ├── integration/   # Testes de integração
│   └── performance/   # Benchmarks
├── alembic/           # Migrations
├── docs/              # Documentação técnica
├── scripts/           # Scripts utilitários
├── Makefile           # Comandos úteis
└── pyproject.toml     # Configuração do projeto
```

---

## Dúvidas e Suporte

### Problemas Comuns

**Erro de conexão com banco:**
```bash
# Verifique se os containers estão rodando
docker ps

# Reinicie os containers
make docker-down
make docker-up
```

**Testes falhando:**
```bash
# Resete o banco de testes
make test-db-reset

# Rode novamente
make test
```

### Canais de Comunicação

- **Issues:** [GitHub Issues](https://github.com/fsimoes81/zelo-api/issues)
- **Documentação:** Pasta `/docs`
- **API Docs:** http://localhost:8000/docs (com servidor rodando)

### Reportando Bugs

Ao reportar um bug, inclua:

1. Descrição clara do problema
2. Passos para reproduzir
3. Comportamento esperado vs atual
4. Logs ou screenshots (se relevante)
5. Ambiente (Python version, OS, etc)

### Sugerindo Funcionalidades

1. Verifique se já existe uma issue
2. Descreva a funcionalidade
3. Explique o caso de uso
4. Se possível, sugira implementação

---

## Agradecimentos

Obrigado por contribuir com o Zelo API! Cada contribuição, seja grande ou pequena, ajuda a melhorar o projeto para toda a comunidade.

**Happy coding! 🚀**
