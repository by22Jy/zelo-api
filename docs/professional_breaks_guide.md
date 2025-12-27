# Guia de Uso - Professional Breaks

**Sistema de Intervalos Customizados para Profissionais**

Este guia fornece instruções práticas para usar o sistema de Professional Breaks (intervalos customizados) no Zelo API.

---

## 📋 Índice

1. [Introdução](#introdução)
2. [Conceitos Básicos](#conceitos-básicos)
3. [Configuração Inicial](#configuração-inicial)
4. [Casos de Uso Comuns](#casos-de-uso-comuns)
5. [Regras de Negócio](#regras-de-negócio)
6. [Troubleshooting](#troubleshooting)
7. [FAQ](#faq)
8. [Referências](#referências)

---

## Introdução

### O que são Professional Breaks?

Professional Breaks são intervalos personalizados que permitem aos profissionais bloquear horários específicos em sua agenda, oferecendo flexibilidade além dos horários de trabalho padrão.

### Quando usar?

- Almoços e pausas para refeições
- Reuniões internas ou externas
- Compromissos pessoais (médico, banco, etc.)
- Bloqueio temporário de agenda
- Férias ou dias de folga

### Benefícios

✅ **Flexibilidade:** Múltiplos intervalos por dia
✅ **Recorrência:** Configure uma vez, repete semanalmente
✅ **Granularidade:** Controle fino de horários
✅ **Rastreabilidade:** Histórico completo de intervalos
✅ **Integração:** Reflete automaticamente na disponibilidade pública

---

## Conceitos Básicos

### Tipos de Intervalos

#### 1. Recorrente (RECURRING)

Repete semanalmente no mesmo dia e horário.

**Exemplo:** Almoço todas as segundas-feiras das 12:00 às 13:00

```json
{
  "day_of_week": 0,  // 0=Segunda, 1=Terça, ..., 6=Domingo
  "start_time": "12:00:00",
  "end_time": "13:00:00",
  "reason": "Almoço"
}
```

#### 2. Pontual (PONCTUAL)

Ocorre uma única vez em data específica.

**Exemplo:** Reunião em 25/11/2025 das 10:00 às 12:00

```json
{
  "break_date": "2025-11-25",
  "start_time": "10:00:00",
  "end_time": "12:00:00",
  "reason": "Reunião externa"
}
```

### Dias da Semana

| Valor | Dia da Semana |
|-------|---------------|
| 0 | Segunda-feira |
| 1 | Terça-feira |
| 2 | Quarta-feira |
| 3 | Quinta-feira |
| 4 | Sexta-feira |
| 5 | Sábado |
| 6 | Domingo |

### Estados do Intervalo

- **Ativo (`is_active=true`):** Intervalo em vigor
- **Inativo (`is_active=false`):** Intervalo desativado (não afeta disponibilidade)

---

## Configuração Inicial

### 1. Habilitar Feature no Salão

**Permissão:** OWNER

```sql
-- Permitir que profissionais criem breaks
UPDATE salons
SET allow_custom_breaks = true
WHERE id = 1;
```

**Via API (futuro):**
```http
PATCH /api/v1/salons/me
{
  "allow_custom_breaks": true
}
```

### 2. Autenticação

Todos os endpoints requerem autenticação JWT:

```http
POST /api/v1/auth/login
Content-Type: application/json

{
  "email": "professional@example.com",
  "password": "senha123"
}
```

**Resposta:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

**Usar em requests subsequentes:**
```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

---

## Casos de Uso Comuns

### Caso 1: Configurar Horário de Almoço Semanal

**Cenário:** Profissional quer almoçar todos os dias úteis (segunda a sexta) das 12:00 às 13:00.

**Solução:** Criar 5 breaks recorrentes (um por dia)

```http
POST /api/v1/professionals/me/breaks/recurring
Authorization: Bearer {token}
Content-Type: application/json

# Segunda-feira
{
  "day_of_week": 0,
  "start_time": "12:00:00",
  "end_time": "13:00:00",
  "reason": "Almoço"
}

# Terça-feira
{
  "day_of_week": 1,
  "start_time": "12:00:00",
  "end_time": "13:00:00",
  "reason": "Almoço"
}

# ... Repetir para quarta (2), quinta (3), sexta (4)
```

**Resultado:** Todos os dias úteis terão 12:00-13:00 bloqueado.

---

### Caso 2: Bloquear Dia Específico (Férias)

**Cenário:** Profissional vai tirar o dia 25/11/2025 de folga.

**Opção A - Bloquear todo o expediente:**

```http
POST /api/v1/professionals/me/breaks/ponctual
Authorization: Bearer {token}
Content-Type: application/json

{
  "break_date": "2025-11-25",
  "start_time": "08:00:00",  // Início do expediente
  "end_time": "18:00:00",    // Fim do expediente
  "reason": "Férias"
}
```

**Opção B - Bloquear intervalo específico:**

```http
{
  "break_date": "2025-11-25",
  "start_time": "14:00:00",  // Tarde livre
  "end_time": "18:00:00",
  "reason": "Compromisso pessoal"
}
```

---

### Caso 3: Reunião Semanal

**Cenário:** Toda terça-feira das 16:00 às 17:00 há reunião de equipe.

```http
POST /api/v1/professionals/me/breaks/recurring
Authorization: Bearer {token}
Content-Type: application/json

{
  "day_of_week": 1,  // Terça-feira
  "start_time": "16:00:00",
  "end_time": "17:00:00",
  "reason": "Reunião de equipe"
}
```

---

### Caso 4: Ajustar Horário de Intervalo Existente

**Cenário:** Mudar horário de almoço de 12:00-13:00 para 12:30-13:30.

**Passo 1 - Listar breaks existentes:**

```http
GET /api/v1/professionals/me/breaks
Authorization: Bearer {token}
```

**Resposta:**
```json
{
  "professional_id": 5,
  "breaks": [
    {
      "id": 42,
      "break_type": "RECURRING",
      "day_of_week": 0,
      "start_time": "12:00:00",
      "end_time": "13:00:00",
      "reason": "Almoço"
    }
  ]
}
```

**Passo 2 - Atualizar break:**

```http
PUT /api/v1/professionals/me/breaks/42
Authorization: Bearer {token}
Content-Type: application/json

{
  "start_time": "12:30:00",
  "end_time": "13:30:00"
}
```

---

### Caso 5: Desativar Intervalo Temporariamente

**Cenário:** Suspender almoço por 1 semana (sem deletar configuração).

```http
PUT /api/v1/professionals/me/breaks/42
Authorization: Bearer {token}
Content-Type: application/json

{
  "is_active": false
}
```

**Reativar depois:**

```http
PUT /api/v1/professionals/me/breaks/42
Authorization: Bearer {token}
Content-Type: application/json

{
  "is_active": true
}
```

---

### Caso 6: Deletar Intervalo (Soft Delete)

**Cenário:** Não precisa mais do intervalo de almoço.

```http
DELETE /api/v1/professionals/me/breaks/42
Authorization: Bearer {token}
```

**Resultado:** Break é marcado como inativo (`is_active=false`), mas permanece no banco para auditoria.

---

### Caso 7: Verificar Disponibilidade Pública

**Cenário:** Cliente quer ver horários disponíveis considerando breaks.

```http
POST /api/v1/public/salon/meu-salao/availability
Content-Type: application/json

{
  "service_id": 1,
  "appointment_date": "2025-11-25",
  "professional_id": 5
}
```

**Resposta (breaks já aplicados):**
```json
{
  "available_slots": [
    {
      "time": "08:00:00",
      "professional_id": 5,
      "professional_name": "Maria Silva"
    },
    // 12:00:00 - 13:00:00 NÃO aparece (bloqueado por break)
    {
      "time": "14:00:00",
      "professional_id": 5,
      "professional_name": "Maria Silva"
    }
  ]
}
```

---

## Regras de Negócio

### Permissões

| Papel | Pode Criar Break? | Condição |
|-------|-------------------|----------|
| **OWNER** | ✅ Sempre | Independente de `allow_custom_breaks` |
| **MANAGER** | ✅ Sempre | Independente de `allow_custom_breaks` |
| **PROFESSIONAL** | 🔐 Condicional | Apenas se `allow_custom_breaks=true` |

### Validações

#### 1. Não Pode Sobrepor Outros Breaks

**❌ Inválido:**
```json
// Break 1: Segunda 10:00-12:00 (existe)
// Break 2: Segunda 11:00-13:00 (tenta criar)
```

**Erro:** `409 Conflict - Já existe intervalo configurado nesse horário`

**✅ Válido:**
```json
// Break 1: Segunda 10:00-12:00
// Break 2: Segunda 14:00-16:00 (sem sobreposição)
```

#### 2. Não Pode Conflitar com Agendamentos

**❌ Inválido:**
```json
// Agendamento: Segunda 10:00-11:00 (existe)
// Break: Segunda 09:00-11:00 (tenta criar - conflito!)
```

**Erro:** `409 Conflict - Já existe agendamento nesse horário`

**✅ Válido:**
```json
// Agendamento: Segunda 10:00-11:00
// Break: Segunda 14:00-15:00 (sem conflito)
```

#### 3. Horário Válido

**❌ Inválido:**
```json
{
  "start_time": "14:00:00",
  "end_time": "12:00:00"  // end_time < start_time
}
```

**Erro:** `422 Validation Error - end_time deve ser posterior a start_time`

#### 4. Data Futura (Pontuais)

**❌ Inválido:**
```json
{
  "break_date": "2025-01-01"  // Data no passado
}
```

**Erro:** `422 Validation Error - break_date deve ser futura`

#### 5. Day of Week Válido (Recorrentes)

**❌ Inválido:**
```json
{
  "day_of_week": 7  // Deve ser 0-6
}
```

**Erro:** `422 Validation Error - day_of_week deve estar entre 0 e 6`

---

## Troubleshooting

### Problema 1: Erro 403 Forbidden ao Criar Break

**Sintomas:**
```json
{
  "detail": "Salão não permite intervalos customizados para profissionais"
}
```

**Causas:**
- Salão tem `allow_custom_breaks=false`
- Usuário não é OWNER/MANAGER

**Soluções:**

1. **Se você é OWNER:** Habilite a feature no salão
   ```sql
   UPDATE salons SET allow_custom_breaks = true WHERE id = {salon_id};
   ```

2. **Se você é PROFESSIONAL:** Solicite ao OWNER que habilite a feature

3. **Verificar permissão atual:**
   ```http
   GET /api/v1/salons/me
   ```
   Conferir campo `allow_custom_breaks`

---

### Problema 2: Erro 409 Conflict ao Criar Break

**Sintomas:**
```json
{
  "detail": "Já existe intervalo configurado para Segunda-feira entre 12:00:00 e 13:00:00"
}
```

**Causas:**
- Já existe break no mesmo horário
- Sobreposição parcial com outro break

**Soluções:**

1. **Listar breaks existentes:**
   ```http
   GET /api/v1/professionals/me/breaks?include_inactive=true
   ```

2. **Verificar sobreposição:**
   - Break A: 10:00-12:00
   - Break B: 11:00-13:00 → **Sobrepõe!**

3. **Opções:**
   - Deletar break antigo primeiro
   - Ajustar horários sem sobreposição
   - Atualizar break existente (em vez de criar novo)

---

### Problema 3: Erro 409 ao Criar Break (Agendamento)

**Sintomas:**
```json
{
  "detail": "Já existe agendamento confirmado para 2025-11-25 entre 10:00:00 e 11:00:00"
}
```

**Causas:**
- Existe agendamento confirmado no horário desejado

**Soluções:**

1. **Verificar agendamentos:**
   ```http
   GET /api/v1/appointments?start_date=2025-11-25&end_date=2025-11-25
   ```

2. **Opções:**
   - Cancelar agendamento conflitante (se apropriado)
   - Criar break em horário diferente
   - Reagendar cliente para outro horário

---

### Problema 4: Break Não Aparece em Listagem

**Sintomas:**
- Break criado com sucesso (201)
- Não aparece em `GET /api/v1/professionals/me/breaks`

**Causas:**
- Break foi desativado (`is_active=false`)
- Listagem sem `include_inactive=true`

**Solução:**
```http
GET /api/v1/professionals/me/breaks?include_inactive=true
```

---

### Problema 5: Disponibilidade Ainda Mostra Horário Bloqueado

**Sintomas:**
- Break criado
- Endpoint `/availability` ainda retorna horários que deveriam estar bloqueados

**Causas:**
- Cache ainda não invalidou (TTL de 300s)

**Soluções:**

1. **Aguardar até 5 minutos:** Cache expira automaticamente

2. **Verificar break está ativo:**
   ```http
   GET /api/v1/professionals/me/breaks
   ```
   Conferir `is_active=true`

3. **Verificar integração:**
   - Break recorrente: `day_of_week` corresponde ao dia consultado?
   - Break pontual: `break_date` corresponde à data consultada?

---

## FAQ

### 1. Posso criar múltiplos breaks no mesmo dia?

**✅ Sim!** Você pode ter quantos breaks quiser, desde que não sobreponham.

**Exemplo:**
```json
// Break 1: Segunda 10:00-11:00 (café)
// Break 2: Segunda 12:00-13:00 (almoço)
// Break 3: Segunda 16:00-16:30 (lanche)
```

---

### 2. Break recorrente afeta todas as semanas?

**✅ Sim!** Break recorrente se repete indefinidamente em todas as semanas futuras.

**Exemplo:**
```json
{
  "day_of_week": 0,  // Segunda-feira
  "start_time": "12:00:00",
  "end_time": "13:00:00"
}
```

Bloqueia: 25/11/2025, 02/12/2025, 09/12/2025, ... (todas as segundas)

---

### 3. Posso desativar break por 1 semana apenas?

**Parcialmente.** Você pode:

**Opção A - Desativar e reativar manualmente:**
```http
# Desativar
PUT /api/v1/professionals/me/breaks/{id}
{"is_active": false}

# Reativar na semana seguinte
PUT /api/v1/professionals/me/breaks/{id}
{"is_active": true}
```

**Opção B - Criar break pontual excepcional:**
- Não existe "exceção" para recorrente
- Crie break pontual para sobrescrever se necessário

---

### 4. Break pontual expira automaticamente?

**❌ Não.** Break pontual permanece no banco indefinidamente (para auditoria), mas só afeta disponibilidade na data especificada.

**Exemplo:**
```json
{
  "break_date": "2025-11-25"
}
```

Só bloqueia 25/11/2025. Dias 26/11, 27/11, etc. não são afetados.

---

### 5. Posso alterar tipo de break (recorrente → pontual)?

**❌ Não diretamente.** Você precisa:

1. Deletar break antigo (recorrente)
2. Criar novo break (pontual)

**Não há conversão de tipo.**

---

### 6. O que acontece se deletar break com DELETE?

**Soft delete.** Break é marcado como inativo (`is_active=false`), mas:

- ✅ Permanece no banco para auditoria
- ✅ Não afeta disponibilidade futura
- ✅ Pode ser consultado com `include_inactive=true`
- ❌ Não pode ser reativado (criar novo se necessário)

---

### 7. Break afeta disponibilidade de outros profissionais?

**❌ Não.** Breaks são isolados por profissional.

**Exemplo:**
- Professional A cria break segunda 12:00-13:00
- Professional B continua disponível segunda 12:00-13:00 (se tiver work_schedule)

---

### 8. Posso criar break fora do horário de trabalho?

**⚠️ Tecnicamente sim**, mas não faz sentido.

**Exemplo:**
```json
// Work Schedule: Segunda 08:00-18:00
// Break: Segunda 20:00-21:00 (fora do expediente)
```

Break será criado, mas não tem efeito prático (horário já estava indisponível).

**Recomendação:** Crie breaks apenas dentro do `work_schedule`.

---

### 9. Como listar apenas breaks ativos?

**Padrão:** Sem parâmetros, só retorna ativos

```http
GET /api/v1/professionals/me/breaks
```

**Incluir inativos:**

```http
GET /api/v1/professionals/me/breaks?include_inactive=true
```

---

### 10. Posso criar break para outro profissional?

**❌ Não atualmente.** Endpoint `/professionals/me/breaks` só permite gerenciar breaks do próprio usuário autenticado.

**Futuro:** Endpoint admin `/professionals/{id}/breaks` pode ser adicionado para OWNER/MANAGER.

---

## Referências

### Documentação Técnica

- **[Fase 5: APIs e Testes](fase5_apis_testes.md)** - Documentação completa da implementação
- **[Fase 5: Tasks Detalhadas](fase5_apis_testes_tasks.md)** - Checklist de desenvolvimento
- **[Exemplos de API](api_examples/professional_breaks.md)** - Exemplos Python e TypeScript

### Documentação de API

- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`
- **Collection Insomnia:** `insomnia_collection_professional_breaks.json`

### Fases Anteriores

- **[Fase 1-3: Estrutura e Algoritmos](fase3_final_report.md)**
- **[Fase 4: Migração](fase4_final_report.md)** *(deprecado)*

### Feature Flags

- **[Feature Flag](feature_flag_custom_breaks.md)** - Como usar feature flags
- **[Rollback Plan](rollback_plan_custom_breaks.md)** - Procedimentos de emergência

---

**Última atualização:** 2025-11-21
**Versão:** 1.0
**Autor:** Equipe Zelo API
