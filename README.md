# Zelo API - Sistema de Agendamento para Sal�es

API REST para gerenciamento de agendamentos em sal�es de beleza, desenvolvida com FastAPI e PostgreSQL.

## =� Funcionalidades

### Principais Features

- **Agendamento P�blico:** Clientes podem agendar servi�os via link p�blico do sal�o
- **Gest�o de Profissionais:** Gerenciamento completo de profissionais e suas especialidades
- **Servi�os Customiz�veis:** Cat�logo de servi�os com pre�os e dura��es flex�veis
- **Hor�rios de Trabalho:** Configura��o de hor�rios por profissional e dia da semana
- **Intervalos Customizados:** Suporte a m�ltiplos breaks por profissional (recorrentes ou pontuais)
- **Disponibilidade Inteligente:** Algoritmo que considera hor�rios, breaks e agendamentos existentes
- **Sistema de Cache:** Otimiza��o de performance com cache em mem�ria
- **Feature Flags:** Rollback seguro com feature toggles

### Status dos Agendamentos

- **CONFIRMED:** Agendamento confirmado
- **COMPLETED:** Servi�o conclu�do
- **CANCELLED:** Cancelado pelo cliente ou profissional
- **NO_SHOW:** Cliente n�o compareceu

## =� Documenta��o

### Documenta��o T�cnica

- **[Resumo de Mudan�as (Fase 3)](docs/fase3_changes_summary.md)** - Vis�o geral das mudan�as recentes
- **[Performance Baseline](docs/performance_baseline.md)** - M�tricas de performance pr�-Fase 3
- **[Performance P�s-Fase 3](docs/performance_post_phase3.md)** - An�lise de performance atualizada
- **[Feature Flag](docs/feature_flag_custom_breaks.md)** - Como usar feature flags
- **[Rollback Plan](docs/rollback_plan_custom_breaks.md)** - Procedimentos de emerg�ncia

### Arquitetura

- **FastAPI** - Framework web moderno e perform�tico
- **PostgreSQL** - Banco de dados relacional
- **SQLAlchemy** - ORM para Python
- **Alembic** - Migrations de banco de dados
- **Pydantic** - Valida��o de dados

## =� Instala��o

### Pr�-requisitos

- Python 3.13+
- PostgreSQL 15+
- pip e virtualenv

### Setup Local

1. Clone o reposit�rio:
```bash
git clone https://github.com/ominia/zelo-api.git
cd zelo-api
```

2. Crie e ative o ambiente virtual:
```bash
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# ou
.venv\Scripts\activate  # Windows
```

3. Instale as depend�ncias:
```bash
pip install -r requirements.txt
```

4. Configure as vari�veis de ambiente:
```bash
cp .env.example .env
# Edite .env com suas configura��es
```

5. Execute as migrations:
```bash
alembic upgrade head
```

6. Inicie o servidor:
```bash
uvicorn app.main:app --reload
```

A API estar� dispon�vel em `http://localhost:8000`

## >� Testes

### Executar Todos os Testes

```bash
pytest
```

### Testes por Categoria

```bash
# Testes unit�rios
pytest tests/unit/ -v

# Testes de integra��o
pytest tests/integration/ -v

# Testes de performance
pytest tests/performance/ -v -s
```

### Coverage

```bash
pytest --cov=app --cov-report=html
```

### Testes com Output de Debug

Por padrão, os testes rodam com output limpo (logs ocultos). Para ver logs de debug durante os testes:

```bash
# Mostrar todos os logs de debug
pytest tests/ -v --log-cli-level=DEBUG

# Mostrar apenas logs INFO (útil para benchmarks)
pytest tests/performance/ -v --log-cli-level=INFO

# Debug de arquivo específico
pytest tests/integration/test_availability.py -v --log-cli-level=DEBUG

# Normal (output limpo - padrão)
pytest tests/ -v
```

**Níveis de log disponíveis:**
- `DEBUG`: Todos os detalhes (requests, responses, setup)
- `INFO`: Resultados e métricas importantes
- `WARNING`: Avisos
- `ERROR`: Apenas erros

## =' Configura��o

### Vari�veis de Ambiente

```bash
# Database
DATABASE_URL=postgresql://user:password@localhost:5432/dbname

# Security
SECRET_KEY=your-secret-key-here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Environment
ENVIRONMENT=development
DEBUG=True

# Feature Flags
USE_CUSTOM_BREAKS=True
```

### Feature Flags

#### `USE_CUSTOM_BREAKS`

Controla o sistema de intervalos customizados para profissionais.

- `True`: Usa sistema novo (m�ltiplos breaks)
- `False`: Usa sistema legado (WorkSchedule.break_start/break_end)

**Rollback r�pido:**
```bash
# Em .env
USE_CUSTOM_BREAKS=False
# Reiniciar aplica��o
```

Ver `docs/feature_flag_custom_breaks.md` para detalhes.

## =� API Endpoints

### Endpoints P�blicos

**Informa��es do Sal�o:**
```http
GET /api/v1/public/salon/{slug}
```

**Disponibilidade:**
```http
POST /api/v1/public/salon/{slug}/availability
Content-Type: application/json

{
  "service_id": 1,
  "appointment_date": "2025-11-20",
  "professional_id": 2  // opcional
}
```

**Criar Agendamento:**
```http
POST /api/v1/public/salon/{slug}/appointments
Content-Type: application/json

{
  "service_id": 1,
  "appointment_date": "2025-11-20",
  "appointment_time": "14:00:00",
  "professional_id": 2,
  "customer": {
    "name": "Jo�o Silva",
    "phone": "(41) 99999-9999",
    "email": "joao@example.com"
  }
}
```

### Endpoints Privados (Autenticados)

**Autentica��o:**
```http
POST /api/v1/auth/register
POST /api/v1/auth/login
```

**Gerenciamento:**
```http
GET /api/v1/appointments
POST /api/v1/appointments
PATCH /api/v1/appointments/{id}/cancel
PATCH /api/v1/appointments/{id}/check-in
PATCH /api/v1/appointments/{id}/no-show

GET /api/v1/services
POST /api/v1/services
PATCH /api/v1/services/{id}

GET /api/v1/work-schedules
POST /api/v1/work-schedules
```

**Documenta��o Interativa:**
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## <� Performance

### M�tricas Atuais

| M�trica | Valor | Objetivo |
|---------|-------|----------|
| Tempo de resposta m�dio | ~2ms | < 1000ms |
| Queries m�dias por request | 1.5 | < 2.0 |
| Cache hit rate | ~90% | > 70% |

### Sistema de Cache

**Cache de Availability:**
- TTL: 300 segundos (5 minutos)
- Invalida��o: Ao criar/cancelar agendamentos

**Cache de Professional Breaks:**
- TTL: 300 segundos (5 minutos)
- Invalida��o: Ao criar/atualizar/deletar breaks

Ver `docs/performance_post_phase3.md` para benchmarks completos.

## =� Banco de Dados

### Principais Tabelas

- `salons` - Sal�es de beleza
- `professionals` - Profissionais/funcion�rios
- `services` - Cat�logo de servi�os
- `work_schedules` - Hor�rios de trabalho
- `professional_breaks` - Intervalos customizados (novo)
- `appointments` - Agendamentos
- `customers` - Clientes

### Migrations

```bash
# Criar nova migration
alembic revision --autogenerate -m "description"

# Aplicar migrations
alembic upgrade head

# Reverter �ltima migration
alembic downgrade -1
```

## = Seguran�a

### Autentica��o

- **JWT Tokens:** Autentica��o baseada em tokens
- **Password Hashing:** Senhas com hash bcrypt
- **Role-Based Access:** Controle de acesso por papel (OWNER, MANAGER, PROFESSIONAL)

### Valida��o

- **Pydantic Schemas:** Valida��o de dados em todas as entradas
- **SQL Injection Protection:** SQLAlchemy ORM previne SQL injection
- **CORS:** Configurado para origens espec�ficas

## =� Deploy

### Deploy em Produ��o

1. Configure vari�veis de ambiente de produ��o
2. Execute migrations: `alembic upgrade head`
3. Inicie com Gunicorn:
```bash
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker
```

### Rollout Gradual (Custom Breaks)

```sql
-- Habilitar para sal�es espec�ficos
UPDATE salons
SET allow_custom_breaks = true
WHERE id IN (1, 2, 3);
```

Ver `docs/rollback_plan_custom_breaks.md` para estrat�gia completa.

## =� Monitoramento

### M�tricas Recomendadas

- **Tempo de resposta:** Endpoint `/availability`
- **Cache hit rate:** `professional_breaks` e `availability`
- **N�mero de queries:** Por request
- **Taxa de erro:** 4xx e 5xx

### Logs

```python
# Configurar n�vel de log em .env
LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR
```

## > Contribuindo

### Workflow

1. Crie uma branch feature: `git checkout -b feature/nova-funcionalidade`
2. Fa�a commit das mudan�as: `git commit -m "Add: nova funcionalidade"`
3. Push para a branch: `git push origin feature/nova-funcionalidade`
4. Abra um Pull Request

### Padr�es de C�digo

- **PEP 8:** Estilo de c�digo Python
- **Type Hints:** Usar type hints em todas as fun��es
- **Docstrings:** Documentar fun��es p�blicas
- **Tests:** Cobertura m�nima de 80%

## =� Changelog

### v1.0.0 - 2025-11-16

**Adicionado:**
-  Sistema de intervalos customizados (m�ltiplos breaks)
-  Cache otimizado para performance
-  Feature flag para rollback seguro
-  Benchmarks de performance
-  Documenta��o completa

**Performance:**
- =� Tempo m�dio: 2.08ms (300x mais r�pido que meta)
- =� Cache hit rate: ~90%
- =� 255 testes passando

Ver `docs/fase3_changes_summary.md` para detalhes completos.

## =� Suporte

### Documenta��o

- **T�cnica:** `/docs/*`
- **API:** `http://localhost:8000/docs`

### Issues

Para reportar bugs ou solicitar features: [GitHub Issues](https://github.com/ominia/zelo-api/issues)

## =� Licen�a

Este projeto � propriet�rio da Ominia.

---

**Desenvolvido por:** Equipe Ominia
**�ltima Atualiza��o:** 2025-11-16
**Vers�o:** 1.0.0

## 🎯 Professional Breaks (Intervalos Customizados)

### Visão Geral

Sistema de gerenciamento de intervalos personalizados por profissional, permitindo maior flexibilidade no controle de disponibilidade.

### Tipos de Intervalos

**Recorrentes (RECURRING):**
- Repetem semanalmente no mesmo dia/horário
- Exemplo: Almoço todas as segundas-feiras 12:00-13:00

**Pontuais (PONCTUAL):**
- Ocorrem em data específica única
- Exemplo: Reunião externa em 25/11/2025 das 10:00-12:00

### Endpoints

```http
# Criar intervalo recorrente
POST /api/v1/professionals/me/breaks/recurring
{
  "day_of_week": 0,  # 0=Segunda, 1=Terça, ..., 6=Domingo
  "start_time": "12:00:00",
  "end_time": "13:00:00",
  "reason": "Almoço"
}

# Criar intervalo pontual
POST /api/v1/professionals/me/breaks/ponctual
{
  "break_date": "2025-11-25",
  "start_time": "10:00:00",
  "end_time": "12:00:00",
  "reason": "Reunião externa"
}

# Listar intervalos
GET /api/v1/professionals/me/breaks
GET /api/v1/professionals/me/breaks?include_inactive=true

# Atualizar intervalo
PUT /api/v1/professionals/me/breaks/{id}
{
  "start_time": "11:30:00",
  "end_time": "12:30:00"
}

# Desativar intervalo
DELETE /api/v1/professionals/me/breaks/{id}
```

### Permissões

**Feature Flag no Salão:**
```sql
-- Permitir que profissionais criem breaks
UPDATE salons
SET allow_custom_breaks = true
WHERE id = 1;
```

**Regras:**
- ✅ **OWNER:** Sempre pode criar breaks (independente do flag)
- 🔐 **PROFESSIONAL:** Só pode criar se `allow_custom_breaks=true`
- ⚠️ **Validações:** Não pode sobrepor outros breaks ou agendamentos existentes

### Integração com Availability

O sistema de disponibilidade **automaticamente** considera:
1. ✅ Horários de trabalho (`work_schedules`)
2. ✅ Intervalos customizados (`professional_breaks`)
3. ✅ Agendamentos existentes (`appointments`)

```python
# Availability já inclui breaks automaticamente
availability = AvailabilityService.get_available_slots(
    db=db,
    salon_id=1,
    service_id=1,
    target_date=date(2025, 11, 25),
    professional_id=2  # opcional
)
# Retorna apenas horários realmente disponíveis
```

### Performance

| Métrica | Valor | Status |
|---------|-------|--------|
| Cache TTL | 300s | ✅ Otimizado |
| Cache invalidation | Automático | ✅ Implementado |
| Queries por request | 1-2 | ✅ Eficiente |

### Migração de Dados

Sistema **deprecou completamente** `WorkSchedule.break_start/break_end` (Fase 5.8):

```bash
# Script de migração de dados legados
python scripts/migrate_breaks_to_professional_breaks.py

# Verificar status
python scripts/monitor_migration_status.py
```

### Documentação Técnica

**Fases do Desenvolvimento:**
- **[Fase 1-3](docs/fase3_final_report.md)** - Estrutura de dados e algoritmos
- **[Fase 4](docs/fase4_final_report.md)** - Dual-write e migração (deprecado)
- **[Fase 5](docs/fase5_apis_testes.md)** - APIs, testes e deprecação completa

**Guias:**
- **[FAQ](docs/fase4_faq.md)** - Perguntas frequentes
- **[Migration](docs/fase4_migration.md)** - Procedimento de migração
- **[Rollback](docs/rollback_plan_custom_breaks.md)** - Plano de contingência

**Testes:**
- **[Cobertura](docs/coverage_report_fase5.md)** - 75% total, 90-97% Professional Breaks
- **284 testes passando** - 100% de aprovação (excluindo E2E em desenvolvimento)

