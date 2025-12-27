# Fase 4: Logging Estruturado - Documentação

**Criado em:** 2025-11-18
**Status:** ✅ Implementado
**Responsável:** Categoria C.1

---

## 📋 Índice

1. [Visão Geral](#visão-geral)
2. [Estrutura de Logs](#estrutura-de-logs)
3. [Eventos Implementados](#eventos-implementados)
4. [Exemplos de Uso](#exemplos-de-uso)
5. [Filtragem de Logs](#filtragem-de-logs)
6. [Troubleshooting](#troubleshooting)

---

## 🎯 Visão Geral

O sistema de logging estruturado foi implementado para rastrear a transição entre o sistema legado (`WorkSchedule.break_start/break_end`) e o novo sistema de custom breaks (`ProfessionalBreak`).

### Objetivos

- **Visibilidade:** Identificar quando custom breaks estão sendo usados vs sistema legado
- **Debugging:** Facilitar diagnóstico de problemas durante transição
- **Métricas:** Coletar dados para monitorar adoção da feature
- **Auditoria:** Rastrear operações de dual-write

### Componentes com Logging

| Componente | Logs Implementados | Propósito |
|------------|-------------------|-----------|
| **AvailabilityService** | 12 pontos de log | Rastrear uso de custom breaks em cálculo de disponibilidade |
| **WorkScheduleService** | 30+ pontos de log | Rastrear operações de dual-write (create/update/delete) |

---

## 📝 Estrutura de Logs

Todos os logs seguem uma estrutura consistente usando o campo `extra` do Python logging.

### Campos Padrão

```python
{
    "event": str,              # Identificador do evento (ex: "custom_breaks_usage")
    "professional_id": int,    # ID do profissional
    "salon_id": int,           # ID do salão
    "system": str,             # Sistema usado: "custom_breaks", "legacy", ou "legacy_fallback"
    "context": str,            # Contexto da operação (opcional)
    # ... campos específicos do evento
}
```

### Níveis de Log

| Nível | Uso | Exemplos |
|-------|-----|----------|
| `INFO` | Operações normais, uso de custom breaks | Custom breaks encontrados, dual-write sucesso |
| `WARNING` | Feature flag desabilitada, erros esperados | Feature desabilitada globalmente, dual-write skip |
| `ERROR` | Erros não esperados, falhas em dual-write | Exceções durante dual-write |
| `DEBUG` | Detalhes de execução, métodos auxiliares | Logs em `_is_professional_available()` |

---

## 🔍 Eventos Implementados

### 1. AvailabilityService - Custom Breaks Usage

#### Evento: `custom_breaks_usage`

**Nível:** `INFO`

**Quando:** Custom breaks estão habilitados E salão permite E breaks encontrados

**Contextos possíveis:**
- `_calculate_slots_for_professional` (método principal)
- `check_slot_availability` (validação de slot específico)
- `_is_professional_available` (helper interno)

**Campos:**
```python
{
    "event": "custom_breaks_usage",
    "professional_id": 123,
    "salon_id": 45,
    "target_date": "2025-11-18",
    "breaks_count": 2,
    "system": "custom_breaks",
    "context": "_calculate_slots_for_professional"  # ou outro contexto
}
```

**Exemplo de log:**
```
[INFO] Using custom breaks for availability calculation
extra={'event': 'custom_breaks_usage', 'professional_id': 10, 'salon_id': 1,
       'target_date': '2025-11-20', 'breaks_count': 2, 'system': 'custom_breaks'}
```

---

#### Evento: `custom_breaks_disabled`

**Nível:** `WARNING` (método principal) ou `DEBUG` (métodos auxiliares)

**Quando:** Feature flag `USE_CUSTOM_BREAKS` está desabilitada globalmente

**Campos:**
```python
{
    "event": "custom_breaks_disabled",
    "salon_id": 45,
    "professional_id": 123,
    "feature_flag": "USE_CUSTOM_BREAKS",
    "system": "legacy",
    "context": "_calculate_slots_for_professional"  # opcional
}
```

**Exemplo de log:**
```
[WARNING] Custom breaks feature is DISABLED globally
extra={'event': 'custom_breaks_disabled', 'salon_id': 1, 'professional_id': 10,
       'feature_flag': 'USE_CUSTOM_BREAKS', 'system': 'legacy'}
```

---

#### Evento: `custom_breaks_disabled_salon`

**Nível:** `INFO` (método principal) ou `DEBUG` (métodos auxiliares)

**Quando:** Feature flag está habilitada MAS salão não permite custom breaks

**Campos:**
```python
{
    "event": "custom_breaks_disabled_salon",
    "salon_id": 45,
    "salon_name": "Salão Exemplo",
    "professional_id": 123,
    "system": "legacy",
    "context": "_calculate_slots_for_professional"  # opcional
}
```

**Exemplo de log:**
```
[INFO] Salon does not allow custom breaks, using legacy system
extra={'event': 'custom_breaks_disabled_salon', 'salon_id': 1,
       'salon_name': 'Salão Teste', 'professional_id': 10, 'system': 'legacy'}
```

---

#### Evento: `custom_breaks_fallback`

**Nível:** `INFO` (método principal) ou `DEBUG` (métodos auxiliares)

**Quando:** Custom breaks habilitado MAS nenhum break customizado encontrado, usando `WorkSchedule.break_start/end`

**Campos:**
```python
{
    "event": "custom_breaks_fallback",
    "professional_id": 123,
    "salon_id": 45,
    "target_date": "2025-11-18",
    "break_start": "12:00:00",
    "break_end": "13:00:00",
    "system": "legacy_fallback",
    "context": "_calculate_slots_for_professional"  # opcional
}
```

**Exemplo de log:**
```
[INFO] Falling back to WorkSchedule break (no custom breaks found)
extra={'event': 'custom_breaks_fallback', 'professional_id': 10, 'salon_id': 1,
       'target_date': '2025-11-20', 'break_start': '12:00:00',
       'break_end': '13:00:00', 'system': 'legacy_fallback'}
```

---

### 2. WorkScheduleService - Dual-Write Operations

> **Nota:** Logging de dual-write já foi implementado nas tarefas B.1-B.4.
> Documentação completa disponível em código-fonte.

#### Evento: `dual_write`

**Operações rastreadas:**
- `create_success` - ProfessionalBreak criado com sucesso
- `create_skip_duplicate` - Skip: break idêntico já existe
- `create_skip_conflict` - Skip: break com horários diferentes já existe
- `create_skip_permission` - Skip: profissional sem permissão
- `create_error` - Erro durante criação
- `update_success` - ProfessionalBreak atualizado
- `update_delete_success` - ProfessionalBreak deletado (soft-delete)
- `delete_success` - ProfessionalBreak deletado após delete de WorkSchedule
- (e muitos outros...)

**Campos comuns:**
```python
{
    "event": "dual_write",
    "operation": str,  # Ex: "create_success", "update_success"
    "professional_id": int,
    "day_of_week": int,
    "schedule_id": int,
    "break_id": int,  # quando aplicável
    # ... outros campos específicos da operação
}
```

**Exemplo de log:**
```
[INFO] Dual-write: ProfessionalBreak criado com sucesso
extra={'event': 'dual_write', 'operation': 'create_success',
       'professional_id': 10, 'day_of_week': 0, 'schedule_id': 55,
       'break_id': 12, 'break_times': '12:00-13:00'}
```

---

## 💡 Exemplos de Uso

### 1. Monitorar Adoção de Custom Breaks

**Objetivo:** Ver quantos salões estão usando custom breaks vs legado

**Filtrar logs INFO com event=custom_breaks_usage:**
```bash
# Logs estruturados em JSON (se configurado)
grep '"event": "custom_breaks_usage"' app.log | jq '.salon_id' | sort -u | wc -l
```

**Output esperado:**
```
5  # 5 salões usando custom breaks
```

---

### 2. Identificar Salões sem Custom Breaks

**Objetivo:** Listar salões que ainda usam sistema legado

**Filtrar logs com event=custom_breaks_disabled_salon:**
```bash
grep '"event": "custom_breaks_disabled_salon"' app.log | jq '.salon_name' | sort -u
```

**Output esperado:**
```
"Salão Clássico"
"Barbearia Tradicional"
```

---

### 3. Debug: Por que fallback foi usado?

**Objetivo:** Entender por que sistema caiu para legado apesar de custom breaks habilitados

**Filtrar logs com event=custom_breaks_fallback:**
```bash
grep '"event": "custom_breaks_fallback"' app.log | tail -10
```

**Output esperado:**
```
[INFO] Falling back to WorkSchedule break (no custom breaks found)
extra={'professional_id': 25, 'salon_id': 3, 'target_date': '2025-11-20',
       'break_start': '12:00:00', 'break_end': '13:00:00'}
```

**Interpretação:** Profissional 25 do salão 3 não tem ProfessionalBreak criado, usando break padrão.

---

### 4. Auditoria de Dual-Write

**Objetivo:** Ver todas operações de dual-write nas últimas 24h

**Filtrar logs com event=dual_write:**
```bash
# Últimas 24h
grep '"event": "dual_write"' app.log | grep "$(date -d '24 hours ago' +%Y-%m-%d)" | wc -l
```

**Output esperado:**
```
147  # 147 operações de dual-write hoje
```

---

## 🔧 Filtragem de Logs

### Por Sistema Usado

```bash
# Custom breaks
grep '"system": "custom_breaks"' app.log

# Sistema legado (feature desabilitada)
grep '"system": "legacy"' app.log

# Fallback (custom breaks habilitado mas sem dados)
grep '"system": "legacy_fallback"' app.log
```

### Por Contexto (Método)

```bash
# Método principal de cálculo de disponibilidade
grep '"context": "_calculate_slots_for_professional"' app.log

# Validação de slot específico
grep '"context": "check_slot_availability"' app.log

# Helper interno
grep '"context": "_is_professional_available"' app.log
```

### Por Salão ou Profissional

```bash
# Logs de um salão específico
grep '"salon_id": 5' app.log

# Logs de um profissional específico
grep '"professional_id": 123' app.log
```

### Por Data

```bash
# Logs de uma data específica
grep '"target_date": "2025-11-20"' app.log

# Logs de hoje
grep "\"target_date\": \"$(date +%Y-%m-%d)\"" app.log
```

---

## 🐛 Troubleshooting

### Problema: Custom breaks não são usados apesar de estarem configurados

**Logs a verificar:**
1. Verificar se feature flag está habilitada:
   ```bash
   grep "custom_breaks_disabled" app.log | tail -5
   ```

2. Verificar se salão permite custom breaks:
   ```bash
   grep "custom_breaks_disabled_salon" app.log | grep "salon_id.*: 5" | tail -5
   ```

3. Verificar se há custom breaks criados:
   ```bash
   grep "custom_breaks_usage" app.log | grep "breaks_count.*: 0" | tail -5
   ```

**Possíveis causas:**
- Feature flag `USE_CUSTOM_BREAKS` desabilitada em `.env`
- Campo `salon.allow_custom_breaks = False` no banco
- Nenhum `ProfessionalBreak` criado para o profissional

---

### Problema: Fallback está sendo usado com muita frequência

**Logs a verificar:**
```bash
# Contar fallbacks por profissional
grep "custom_breaks_fallback" app.log | jq '.professional_id' | sort | uniq -c | sort -rn
```

**Output exemplo:**
```
     45 25   # Profissional 25 tem 45 fallbacks
     12 30
      3 40
```

**Interpretação:** Profissional 25 não tem ProfessionalBreaks criados, sempre usa fallback.

**Solução:** Verificar se dual-write está funcionando ou criar breaks manualmente.

---

### Problema: Dual-write falhando silenciosamente

**Logs a verificar:**
```bash
# Buscar erros de dual-write
grep '"event": "dual_write"' app.log | grep -i error | tail -10
```

**Output exemplo:**
```json
{
  "event": "dual_write",
  "operation": "create_error",
  "professional_id": 15,
  "error": "permission_denied",
  "traceback": "..."
}
```

**Interpretação:** Profissional 15 não tem permissão para criar breaks.

**Solução:** Verificar role do profissional ou configurar permissões.

---

## 📊 Métricas Úteis

### Taxa de Adoção de Custom Breaks

```bash
# Total de salões usando custom breaks
CUSTOM=$(grep '"system": "custom_breaks"' app.log | jq '.salon_id' | sort -u | wc -l)

# Total de salões usando legado
LEGACY=$(grep '"system": "legacy"' app.log | jq '.salon_id' | sort -u | wc -l)

# Taxa de adoção
echo "scale=2; $CUSTOM / ($CUSTOM + $LEGACY) * 100" | bc
```

### Taxa de Sucesso de Dual-Write

```bash
# Sucessos
SUCCESS=$(grep '"event": "dual_write"' app.log | grep "_success" | wc -l)

# Total de operações
TOTAL=$(grep '"event": "dual_write"' app.log | wc -l)

# Taxa de sucesso
echo "scale=2; $SUCCESS / $TOTAL * 100" | bc
```

### Breaks por Profissional (média)

```bash
# Soma de breaks_count
SUM=$(grep "breaks_count" app.log | jq '.breaks_count' | awk '{sum+=$1} END {print sum}')

# Número de profissionais únicos
COUNT=$(grep "breaks_count" app.log | jq '.professional_id' | sort -u | wc -l)

# Média
echo "scale=2; $SUM / $COUNT" | bc
```

---

## 🎯 Próximos Passos

### Fase 4 - Categoria C.2: Métricas e Monitoramento

Após implementação de C.2, teremos:
- Script automatizado para coletar métricas
- Dashboard CLI para visualizar status da migração
- Queries SQL para análise de dados
- Documentação de métricas-chave

---

## 📚 Referências

### Documentos Relacionados
- **Categoria C Tasks:** [`docs/fase4_migration_tasks.md`](./fase4_migration_tasks.md) - Linha 637-851
- **Análise de Impactos:** [`docs/fase4_impact_analysis.md`](./fase4_impact_analysis.md)
- **Feature Flag:** [`docs/feature_flag_custom_breaks.md`](./feature_flag_custom_breaks.md)
- **Cache Documentation:** [`docs/cache_documentation.md`](./cache_documentation.md)

### Código-Fonte
- **AvailabilityService:** `app/services/availability_service.py` (linhas 309-381, 579-647, 769-837)
- **WorkScheduleService:** `app/services/work_schedule_service.py` (30+ pontos de logging)

---

**Última atualização:** 2025-11-18
**Status da Categoria C.1:** ✅ CONCLUÍDA
**Próxima tarefa:** C.2 - Métricas e Monitoramento
