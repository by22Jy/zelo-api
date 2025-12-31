# Authorization & Access Control

Sistema de autorização e controle de acesso da API Zelo.

---

## Visão Geral

O sistema usa **Role-Based Access Control (RBAC)** com três níveis de acesso:

1. **OWNER** - Dono do salão (máximas permissões)
2. **ADMIN** - Administrador (gerenciar equipe e operações)
3. **PROFESSIONAL** - Profissional (acesso limitado aos próprios recursos)

---

## Roles e Hierarquia

### Hierarquia de Permissões

```
OWNER (máximas permissões)
  ↓
ADMIN (permissões administrativas)
  ↓
PROFESSIONAL (permissões básicas)
```

**Importante:** Hierarquia não implica herança automática. Cada permissão é verificada explicitamente.

---

## Matriz de Permissões Completa

### Salons

| Operação | OWNER | ADMIN | PROFESSIONAL |
|----------|-------|-------|---------------|
| GET /salons/my-salon | ✓ | ✓ | ✓ |
| GET /salons/my-salon/with-professionals | ✓ | ✓ | ✓ |
| PUT /salons/my-salon | ✓ | ✗ | ✗ |
| POST /salons/my-salon/deactivate | ✓ | ✗ | ✗ |
| POST /salons/my-salon/reactivate | ✓ | ✗ | ✗ |

**Regra:** Apenas OWNER pode modificar configurações do salão.

---

### Professionals

| Operação | OWNER | ADMIN | PROFESSIONAL |
|----------|-------|-------|---------------|
| GET /professionals/me | ✓ | ✓ | ✓ |
| PUT /professionals/me | ✓ | ✓ | ✓ |
| GET /professionals/ | ✓ | ✓ | ✓ |
| POST /professionals/ | ✓ | ✓ | ✗ |
| PUT /professionals/{id} | ✓ | ✓ | ✗ |
| POST /professionals/{id}/deactivate | ✓ | ✓ | ✗ |
| Criar OWNER | ✓ | ✗ | ✗ |

**Regras Especiais:**
- Todos podem editar próprio perfil (nome, email)
- Apenas OWNER pode criar outro OWNER
- ADMIN pode criar ADMIN e PROFESSIONAL
- PROFESSIONAL não pode gerenciar outros profissionais

---

### Services

| Operação | OWNER | ADMIN | PROFESSIONAL |
|----------|-------|-------|---------------|
| GET /services/ | ✓ | ✓ | ✓ |
| GET /services/{id} | ✓ | ✓ | ✓ |
| POST /services/ | ✓ | ✓ | ✗ |
| PUT /services/{id} | ✓ | ✓ | ✗ |
| PATCH /services/{id} | ✓ | ✓ | ✗ |
| POST /services/{id}/deactivate | ✓ | ✓ | ✗ |
| POST /services/assign-to-professional/{id} | ✓ | ✓ | ✗ |
| GET /services/by-professional/{id} | ✓ | ✓ | ✓ |

**Regra:** Apenas OWNER/ADMIN podem gerenciar serviços e atribuições.

---

### Customers

| Operação | OWNER | ADMIN | PROFESSIONAL |
|----------|-------|-------|---------------|
| GET /customers/ | ✓ | ✓ | ✓ |
| GET /customers/{id} | ✓ | ✓ | ✓ |
| GET /customers/{id}/details | ✓ | ✓ | ✓ |
| POST /customers/ | ✓ | ✓ | ✓ |
| PUT /customers/{id} | ✓ | ✓ | ✓ |
| PATCH /customers/{id}/deactivate | ✓ | ✓ | ✗ |
| PATCH /customers/{id}/reactivate | ✓ | ✓ | ✗ |
| GET /customers/phone/{phone} | ✓ | ✓ | ✓ |

**Regras:**
- Todos podem criar e atualizar clientes
- Apenas OWNER/ADMIN podem desativar/reativar

---

### Work Schedules

| Operação | OWNER | ADMIN | PROFESSIONAL |
|----------|-------|-------|---------------|
| POST /work-schedules/ | ✓ | ✓ | ✓* |
| POST /work-schedules/bulk | ✓ | ✓ | ✓* |
| GET /work-schedules/me | ✓ | ✓ | ✓ |
| GET /work-schedules/me/week | ✓ | ✓ | ✓ |
| GET /work-schedules/me/day/{day} | ✓ | ✓ | ✓ |
| GET /work-schedules/me/summary | ✓ | ✓ | ✓ |
| GET /work-schedules/me/available-slots/{day} | ✓ | ✓ | ✓ |
| GET /work-schedules/professional/{id} | ✓ | ✓ | ✗** |
| PUT /work-schedules/{id} | ✓ | ✓ | ✓* |
| PATCH /work-schedules/{id}/toggle-availability | ✓ | ✓ | ✓* |
| DELETE /work-schedules/{id} | ✓ | ✓ | ✓* |
| DELETE /work-schedules/me/all | ✓ | ✓ | ✓ |
| POST /work-schedules/professional/{id} | ✓ | ✓ | ✗ |
| DELETE /work-schedules/professional/{id}/all | ✓ | ✓ | ✗ |

**Regras:**
- \* Apenas para próprios schedules
- \** PROFESSIONAL pode ver apenas próprios, OWNER/ADMIN veem todos
- OWNER/ADMIN podem gerenciar schedules de qualquer profissional

---

### Professional Breaks

| Operação | OWNER | ADMIN | PROFESSIONAL |
|----------|-------|-------|---------------|
| POST /professionals/me/breaks/recurring | ✓ | ✓*** | ✓*** |
| POST /professionals/me/breaks/ponctual | ✓ | ✓*** | ✓*** |
| GET /professionals/me/breaks/ | ✓ | ✓ | ✓ |
| PUT /professionals/me/breaks/{id} | ✓ | ✓ | ✓* |
| DELETE /professionals/me/breaks/{id} | ✓ | ✓ | ✓* |

**Regras Especiais:**
- \* Apenas para próprios breaks
- \*** Requer `allow_custom_breaks = true` no salão (exceto OWNER que sempre pode)
- OWNER sempre pode criar breaks independente da configuração

---

### Appointments (Privado)

| Operação | OWNER | ADMIN | PROFESSIONAL |
|----------|-------|-------|---------------|
| GET /appointments | ✓ | ✓ | ✓* |
| GET /appointments/{id} | ✓ | ✓ | ✓* |
| POST /appointments | ✓ | ✓ | ✓** |
| PATCH /appointments/{id} | ✓ | ✓ | ✓* |
| POST /appointments/{id}/cancel | ✓ | ✓ | ✓* |
| PATCH /appointments/{id}/status | ✓ | ✓ | ✓* |
| PATCH /appointments/{id}/check-in | ✓ | ✓ | ✓* |
| PATCH /appointments/{id}/no-show | ✓ | ✓ | ✓* |
| GET /appointments/stats | ✓ | ✓ | ✗ |

**Regras:**
- \* PROFESSIONAL vê/modifica apenas próprios agendamentos
- \** PROFESSIONAL pode criar apenas para si mesmo
- OWNER/ADMIN podem criar para qualquer profissional
- Apenas OWNER/ADMIN acessam estatísticas

---

### Appointments (Público)

| Operação | Acesso |
|----------|--------|
| GET /public/salon/{slug} | Público |
| GET /public/salon/{slug}/services/{id}/professionals | Público |
| POST /public/salon/{slug}/availability | Público |
| POST /public/salon/{slug}/check-customer | Público |
| POST /public/salon/{slug}/appointments | Público |

**Regra:** Todos os endpoints públicos não requerem autenticação.

---

## Regras de Acesso por Recurso

### Ownership (Propriedade)

Profissionais só podem modificar recursos que pertencem a eles:

#### Own Resources (Recursos Próprios)

```python
# Work Schedules
if schedule.professional_id != current_user.id:
    if current_user.role not in [OWNER, ADMIN]:
        raise PermissionDenied

# Professional Breaks
if break.professional_id != current_user.id:
    if current_user.role not in [OWNER, ADMIN]:
        raise PermissionDenied

# Appointments
if appointment.professional_id != current_user.id:
    if current_user.role not in [OWNER, ADMIN]:
        raise PermissionDenied
```

#### Salon Resources (Recursos do Salão)

Todos os recursos devem pertencer ao mesmo salão do usuário:

```python
# Services
if service.salon_id != current_user.salon_id:
    raise NotFound

# Customers
if customer.salon_id != current_user.salon_id:
    raise NotFound

# Appointments
if appointment.salon_id != current_user.salon_id:
    raise NotFound
```

---

## Verificações de Autorização

### get_current_professional

Dependency básico - apenas verifica se usuário está autenticado:

```python
def get_current_professional(token: str):
    # Valida token JWT
    # Retorna Professional
    # Não verifica is_active ou role
```

**Uso:** Endpoints que não requerem verificação de status ativo.

---

### get_current_active_professional

Dependency que verifica se profissional está ativo:

```python
def get_current_active_professional(
    current_user: Professional = Depends(get_current_professional)
):
    if not current_user.is_active:
        raise InsufficientPermissions("Professional is inactive")
    return current_user
```

**Uso:** Maioria dos endpoints protegidos.

---

### get_current_active_owner

Dependency que exige role OWNER:

```python
def get_current_active_owner(
    current_user: Professional = Depends(get_current_active_professional)
):
    if current_user.role != ProfessionalRole.OWNER:
        raise InsufficientPermissions("Only owners can access this resource")
    return current_user
```

**Uso:** Endpoints exclusivos do OWNER (ex: desativar salão).

---

### get_current_active_admin_or_owner

Dependency que exige OWNER ou ADMIN:

```python
def get_current_active_admin_or_owner(
    current_user: Professional = Depends(get_current_active_professional)
):
    if current_user.role not in [ProfessionalRole.OWNER, ProfessionalRole.ADMIN]:
        raise InsufficientPermissions("Admin or owner access required")
    return current_user
```

**Uso:** Endpoints administrativos (ex: gerenciar serviços, profissionais).

---

### require_role

Helper customizado para verificar roles específicas:

```python
def require_role(*roles: ProfessionalRole):
    def dependency(current_user: Professional = Depends(get_current_active_professional)):
        if current_user.role not in roles:
            raise InsufficientPermissions(f"Required roles: {roles}")
        return current_user
    return dependency

# Uso
@router.post("/")
async def create_service(
    current_user: Professional = Depends(require_role(ProfessionalRole.OWNER, ProfessionalRole.ADMIN))
):
    ...
```

---

## Validações Específicas

### Criar Profissional OWNER

Apenas OWNER pode criar outro OWNER:

```python
if data.role == ProfessionalRole.OWNER:
    if current_user.role != ProfessionalRole.OWNER:
        raise PermissionDenied("Only owners can create other owners")
```

---

### Criar Professional Breaks

Requer permissão do salão (exceto OWNER):

```python
salon = get_salon(current_user.salon_id)

if current_user.role != ProfessionalRole.OWNER:
    if not salon.allow_custom_breaks:
        raise PermissionDenied("Salon does not allow custom breaks")
```

---

### Criar Agendamento para Outro Profissional

PROFESSIONAL só pode criar para si mesmo:

```python
if current_user.role == ProfessionalRole.PROFESSIONAL:
    if data.professional_id != current_user.id:
        raise PermissionDenied("Professionals can only create appointments for themselves")
```

---

### Ver Agendamentos

PROFESSIONAL vê apenas próprios:

```python
if current_user.role == ProfessionalRole.PROFESSIONAL:
    # Auto-filter by professional_id
    filters['professional_id'] = current_user.id

# OWNER/ADMIN veem todos do salão
```

---

## Exemplos de Implementação

### Endpoint Protegido - Apenas OWNER

```python
@router.put("/my-salon")
async def update_salon(
    data: SalonUpdate,
    current_user: Professional = Depends(get_current_active_owner)
):
    # Apenas OWNER chega aqui
    salon = get_salon(current_user.salon_id)
    update_salon(salon, data)
    return salon
```

---

### Endpoint Protegido - OWNER ou ADMIN

```python
@router.post("/")
async def create_service(
    data: ServiceCreate,
    current_user: Professional = Depends(get_current_active_admin_or_owner)
):
    # OWNER ou ADMIN chegam aqui
    service = create_service(current_user.salon_id, data)
    return service
```

---

### Endpoint Protegido - Own Resource

```python
@router.put("/work-schedules/{schedule_id}")
async def update_schedule(
    schedule_id: int,
    data: WorkScheduleUpdate,
    current_user: Professional = Depends(get_current_active_professional)
):
    schedule = get_schedule(schedule_id)

    # Verificar ownership
    if schedule.professional_id != current_user.id:
        if current_user.role not in [ProfessionalRole.OWNER, ProfessionalRole.ADMIN]:
            raise PermissionDenied("Can only update own schedules")

    update_schedule(schedule, data)
    return schedule
```

---

### Endpoint Protegido - Filtro Automático

```python
@router.get("/appointments")
async def list_appointments(
    filters: AppointmentFilters,
    current_user: Professional = Depends(get_current_active_professional)
):
    # PROFESSIONAL: auto-filtrar por professional_id
    if current_user.role == ProfessionalRole.PROFESSIONAL:
        filters.professional_id = current_user.id

    # OWNER/ADMIN: veem todos do salão
    appointments = get_appointments(current_user.salon_id, filters)
    return appointments
```

---

## Códigos de Erro de Autorização

### 401 Unauthorized

**Quando:** Token ausente, inválido ou expirado

```json
{
  "detail": "Could not validate credentials"
}
```

**Solução:** Fazer login novamente, obter novo token.

---

### 403 Forbidden

**Quando:** Autenticado mas sem permissão para ação

```json
{
  "detail": "Insufficient permissions"
}
```

**Exemplos:**
- PROFESSIONAL tentando criar serviço
- ADMIN tentando desativar salão
- Tentando modificar recurso de outro profissional

**Solução:** Verificar role necessária, pedir a OWNER/ADMIN.

---

### 404 Not Found

**Quando:** Recurso não existe OU pertence a outro salão

```json
{
  "detail": "Resource not found"
}
```

**Nota:** Sistema retorna 404 em vez de 403 para recursos de outros salões (security through obscurity).

---

## Boas Práticas de Segurança

### Frontend

1. **Esconder UI baseado em role:**
   ```javascript
   {#if user.role === 'OWNER'}
     <button>Desativar Salão</button>
   {/if}
   ```

2. **Não confiar apenas no frontend:**
   - Backend sempre valida permissões
   - Frontend é apenas UX, não segurança

3. **Tratar erros 403 gracefully:**
   ```javascript
   if (response.status === 403) {
     alert('Você não tem permissão para esta ação');
   }
   ```

---

### Backend

1. **Sempre usar dependencies de autorização:**
   ```python
   # ✓ Correto
   Depends(get_current_active_admin_or_owner)

   # ✗ Errado
   # Verificar role manualmente no corpo da função
   ```

2. **Filtrar por salon_id:**
   ```python
   # Sempre adicionar filtro de salão
   .filter(Service.salon_id == current_user.salon_id)
   ```

3. **Verificar ownership antes de modificar:**
   ```python
   if resource.professional_id != current_user.id:
       if current_user.role not in [OWNER, ADMIN]:
           raise PermissionDenied
   ```

---

## Checklist de Autorização

Ao criar novo endpoint, verificar:

- [ ] Requer autenticação? Adicionar `Depends(get_current_active_professional)`
- [ ] Requer role específica? Usar dependency apropriado
- [ ] Recurso pertence ao salão? Filtrar por `salon_id`
- [ ] Recurso pertence ao profissional? Verificar ownership
- [ ] PROFESSIONAL pode acessar? Aplicar filtros automáticos
- [ ] Documentar permissões na docstring
- [ ] Testar com 3 roles: OWNER, ADMIN, PROFESSIONAL
- [ ] Testar acesso de outro salão (deve falhar)
- [ ] Retornar 403 ou 404 apropriadamente

---

## Fluxograma de Autorização

```
Request
  ↓
[JWT Token válido?]
  NO → 401 Unauthorized
  YES ↓
[Professional ativo?]
  NO → 403 Forbidden
  YES ↓
[Role suficiente?]
  NO → 403 Forbidden
  YES ↓
[Recurso pertence ao salão?]
  NO → 404 Not Found
  YES ↓
[Own resource + ownership?]
  NO (e não OWNER/ADMIN) → 403 Forbidden
  YES ↓
[Regras de negócio OK?]
  NO → 403 ou 409
  YES ↓
✓ Autorizado
```
