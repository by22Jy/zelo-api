# Professional Breaks - Exemplos de Uso da API

Documentação completa com exemplos práticos de como usar a API de intervalos customizados.

## 📚 Índice

1. [Autenticação](#autenticação)
2. [Criar Intervalo Recorrente](#criar-intervalo-recorrente)
3. [Criar Intervalo Pontual](#criar-intervalo-pontual)
4. [Listar Intervalos](#listar-intervalos)
5. [Atualizar Intervalo](#atualizar-intervalo)
6. [Deletar Intervalo](#deletar-intervalo)
7. [Casos de Uso Completos](#casos-de-uso-completos)
8. [Tratamento de Erros](#tratamento-de-erros)

---

## Autenticação

Todos os endpoints de Professional Breaks requerem autenticação JWT. Primeiro, obtenha seu token:

### Python (requests)

```python
import requests
from datetime import datetime, time, date, timedelta

# Configuração
BASE_URL = "http://localhost:8000/api/v1"

# Login para obter token
def get_auth_token(email: str, password: str) -> str:
    """Faz login e retorna o token JWT."""
    response = requests.post(
        f"{BASE_URL}/auth/login",
        json={
            "email": email,
            "password": password
        }
    )
    response.raise_for_status()
    return response.json()["access_token"]

# Usar o token
auth_token = get_auth_token("professional@example.com", "password123")
headers = {
    "Authorization": f"Bearer {auth_token}",
    "Content-Type": "application/json"
}
```

### TypeScript (axios)

```typescript
import axios, { AxiosInstance } from 'axios';

// Configuração
const BASE_URL = 'http://localhost:8000/api/v1';

// Criar cliente axios com autenticação
async function createAuthenticatedClient(
  email: string,
  password: string
): Promise<AxiosInstance> {
  // Login para obter token
  const loginResponse = await axios.post(`${BASE_URL}/auth/login`, {
    email,
    password
  });

  const token = loginResponse.data.access_token;

  // Criar cliente com token
  return axios.create({
    baseURL: BASE_URL,
    headers: {
      'Authorization': `Bearer ${token}`,
      'Content-Type': 'application/json'
    }
  });
}

// Usar o cliente
const apiClient = await createAuthenticatedClient(
  'professional@example.com',
  'password123'
);
```

---

## Criar Intervalo Recorrente

Cria um intervalo que se repete semanalmente.

### Python (requests)

```python
def create_recurring_break(
    day_of_week: int,  # 0=segunda, 1=terça, ..., 6=domingo
    start_time: str,   # Formato: "HH:MM:SS"
    end_time: str,     # Formato: "HH:MM:SS"
    reason: str = None
) -> dict:
    """
    Cria um intervalo recorrente (semanal).

    Args:
        day_of_week: Dia da semana (0=segunda, 6=domingo)
        start_time: Horário de início (ex: "12:00:00")
        end_time: Horário de fim (ex: "13:00:00")
        reason: Motivo do intervalo (opcional)

    Returns:
        Dados do intervalo criado

    Raises:
        HTTPError: Se houver erro (403, 409, 422)
    """
    response = requests.post(
        f"{BASE_URL}/professionals/me/breaks/recurring",
        headers=headers,
        json={
            "day_of_week": day_of_week,
            "start_time": start_time,
            "end_time": end_time,
            "reason": reason,
            "is_active": True
        }
    )
    response.raise_for_status()
    return response.json()

# Exemplo de uso
try:
    # Bloquear toda segunda-feira (0) das 12h às 13h para almoço
    break_data = create_recurring_break(
        day_of_week=0,
        start_time="12:00:00",
        end_time="13:00:00",
        reason="Almoço"
    )
    print(f"✅ Intervalo criado com ID: {break_data['id']}")
    print(f"   Tipo: {break_data['break_type']}")
    print(f"   Dia: {break_data['day_of_week']} (segunda-feira)")
    print(f"   Horário: {break_data['start_time']} - {break_data['end_time']}")

except requests.exceptions.HTTPError as e:
    if e.response.status_code == 403:
        print("❌ Erro: Salão não permite intervalos customizados")
    elif e.response.status_code == 409:
        print("❌ Erro: Conflito com outro intervalo ou agendamento")
    elif e.response.status_code == 422:
        print(f"❌ Erro de validação: {e.response.json()}")
    else:
        raise
```

### TypeScript (axios)

```typescript
interface RecurringBreakCreate {
  day_of_week: number;  // 0=segunda, 1=terça, ..., 6=domingo
  start_time: string;   // Formato: "HH:MM:SS"
  end_time: string;     // Formato: "HH:MM:SS"
  reason?: string;
  is_active?: boolean;
}

interface ProfessionalBreak {
  id: number;
  professional_id: number;
  break_type: 'RECURRING' | 'PONCTUAL';
  day_of_week: number | null;
  break_date: string | null;
  start_time: string;
  end_time: string;
  is_active: boolean;
  reason: string | null;
  created_at: string;
  updated_at: string;
}

async function createRecurringBreak(
  data: RecurringBreakCreate
): Promise<ProfessionalBreak> {
  /**
   * Cria um intervalo recorrente (semanal).
   *
   * @throws {AxiosError} Se houver erro (403, 409, 422)
   */
  try {
    const response = await apiClient.post<ProfessionalBreak>(
      '/professionals/me/breaks/recurring',
      {
        ...data,
        is_active: data.is_active ?? true
      }
    );
    return response.data;
  } catch (error) {
    if (axios.isAxiosError(error)) {
      if (error.response?.status === 403) {
        throw new Error('Salão não permite intervalos customizados');
      } else if (error.response?.status === 409) {
        throw new Error('Conflito com outro intervalo ou agendamento');
      } else if (error.response?.status === 422) {
        throw new Error(`Erro de validação: ${JSON.stringify(error.response.data)}`);
      }
    }
    throw error;
  }
}

// Exemplo de uso
const breakData = await createRecurringBreak({
  day_of_week: 0,  // Segunda-feira
  start_time: '12:00:00',
  end_time: '13:00:00',
  reason: 'Almoço'
});

console.log(`✅ Intervalo criado com ID: ${breakData.id}`);
console.log(`   Tipo: ${breakData.break_type}`);
console.log(`   Dia: ${breakData.day_of_week} (segunda-feira)`);
console.log(`   Horário: ${breakData.start_time} - ${breakData.end_time}`);
```

---

## Criar Intervalo Pontual

Cria um intervalo em data específica.

### Python (requests)

```python
def create_ponctual_break(
    break_date: date,  # Data específica
    start_time: str,   # Formato: "HH:MM:SS"
    end_time: str,     # Formato: "HH:MM:SS"
    reason: str = None
) -> dict:
    """
    Cria um intervalo pontual (data específica).

    Args:
        break_date: Data do intervalo
        start_time: Horário de início (ex: "10:00:00")
        end_time: Horário de fim (ex: "12:00:00")
        reason: Motivo do intervalo (opcional)

    Returns:
        Dados do intervalo criado
    """
    response = requests.post(
        f"{BASE_URL}/professionals/me/breaks/ponctual",
        headers=headers,
        json={
            "break_date": break_date.isoformat(),
            "start_time": start_time,
            "end_time": end_time,
            "reason": reason,
            "is_active": True
        }
    )
    response.raise_for_status()
    return response.json()

# Exemplo de uso
try:
    # Bloquear dia 15/12/2025 das 10h às 12h para consulta médica
    break_data = create_ponctual_break(
        break_date=date(2025, 12, 15),
        start_time="10:00:00",
        end_time="12:00:00",
        reason="Consulta médica"
    )
    print(f"✅ Intervalo pontual criado com ID: {break_data['id']}")
    print(f"   Data: {break_data['break_date']}")
    print(f"   Horário: {break_data['start_time']} - {break_data['end_time']}")

except requests.exceptions.HTTPError as e:
    if e.response.status_code == 422:
        errors = e.response.json()['detail']
        for error in errors:
            if 'break_date' in error['loc']:
                print("❌ Erro: Data não pode ser no passado")
    else:
        raise
```

### TypeScript (axios)

```typescript
interface PonctualBreakCreate {
  break_date: string;   // Formato: "YYYY-MM-DD"
  start_time: string;   // Formato: "HH:MM:SS"
  end_time: string;     // Formato: "HH:MM:SS"
  reason?: string;
  is_active?: boolean;
}

async function createPonctualBreak(
  data: PonctualBreakCreate
): Promise<ProfessionalBreak> {
  /**
   * Cria um intervalo pontual (data específica).
   */
  const response = await apiClient.post<ProfessionalBreak>(
    '/professionals/me/breaks/ponctual',
    {
      ...data,
      is_active: data.is_active ?? true
    }
  );
  return response.data;
}

// Exemplo de uso
const breakData = await createPonctualBreak({
  break_date: '2025-12-15',
  start_time: '10:00:00',
  end_time: '12:00:00',
  reason: 'Consulta médica'
});

console.log(`✅ Intervalo pontual criado com ID: ${breakData.id}`);
console.log(`   Data: ${breakData.break_date}`);
console.log(`   Horário: ${breakData.start_time} - ${breakData.end_time}`);
```

---

## Listar Intervalos

Retorna todos os intervalos do profissional autenticado.

### Python (requests)

```python
def list_breaks(include_inactive: bool = False) -> dict:
    """
    Lista intervalos do profissional autenticado.

    Args:
        include_inactive: Se True, inclui intervalos desativados

    Returns:
        Dicionário com professional_id, total e lista de breaks
    """
    params = {"include_inactive": str(include_inactive).lower()}
    response = requests.get(
        f"{BASE_URL}/professionals/me/breaks",
        headers=headers,
        params=params
    )
    response.raise_for_status()
    return response.json()

# Exemplo de uso
result = list_breaks(include_inactive=False)

print(f"📋 Professional ID: {result['professional_id']}")
print(f"📊 Total de intervalos: {result['total']}")
print("\nIntervalos:")

for break_item in result['breaks']:
    if break_item['break_type'] == 'RECURRING':
        days = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']
        day_name = days[break_item['day_of_week']]
        print(f"  • [{break_item['id']}] Recorrente - {day_name} "
              f"{break_item['start_time']} - {break_item['end_time']} "
              f"({break_item['reason'] or 'Sem motivo'})")
    else:
        print(f"  • [{break_item['id']}] Pontual - {break_item['break_date']} "
              f"{break_item['start_time']} - {break_item['end_time']} "
              f"({break_item['reason'] or 'Sem motivo'})")
```

### TypeScript (axios)

```typescript
interface ProfessionalBreakListResponse {
  professional_id: number;
  total: number;
  breaks: ProfessionalBreak[];
}

async function listBreaks(
  includeInactive: boolean = false
): Promise<ProfessionalBreakListResponse> {
  /**
   * Lista intervalos do profissional autenticado.
   */
  const response = await apiClient.get<ProfessionalBreakListResponse>(
    '/professionals/me/breaks',
    {
      params: { include_inactive: includeInactive }
    }
  );
  return response.data;
}

// Exemplo de uso
const result = await listBreaks(false);

console.log(`📋 Professional ID: ${result.professional_id}`);
console.log(`📊 Total de intervalos: ${result.total}`);
console.log('\nIntervalos:');

const days = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'];

result.breaks.forEach(breakItem => {
  if (breakItem.break_type === 'RECURRING') {
    const dayName = days[breakItem.day_of_week!];
    console.log(
      `  • [${breakItem.id}] Recorrente - ${dayName} ` +
      `${breakItem.start_time} - ${breakItem.end_time} ` +
      `(${breakItem.reason || 'Sem motivo'})`
    );
  } else {
    console.log(
      `  • [${breakItem.id}] Pontual - ${breakItem.break_date} ` +
      `${breakItem.start_time} - ${breakItem.end_time} ` +
      `(${breakItem.reason || 'Sem motivo'})`
    );
  }
});
```

---

## Atualizar Intervalo

Modifica horários, motivo ou status de um intervalo existente.

**⚠️ IMPORTANTE:** Não é possível alterar `break_type`, `day_of_week` ou `break_date`. Para isso, delete e crie um novo.

### Python (requests)

```python
def update_break(
    break_id: int,
    start_time: str = None,
    end_time: str = None,
    is_active: bool = None,
    reason: str = None
) -> dict:
    """
    Atualiza um intervalo existente.

    Args:
        break_id: ID do intervalo a atualizar
        start_time: Novo horário de início (opcional)
        end_time: Novo horário de fim (opcional)
        is_active: Ativar/desativar (opcional)
        reason: Novo motivo (opcional)

    Returns:
        Dados do intervalo atualizado
    """
    # Monta payload apenas com campos fornecidos
    payload = {}
    if start_time is not None:
        payload["start_time"] = start_time
    if end_time is not None:
        payload["end_time"] = end_time
    if is_active is not None:
        payload["is_active"] = is_active
    if reason is not None:
        payload["reason"] = reason

    response = requests.put(
        f"{BASE_URL}/professionals/me/breaks/{break_id}",
        headers=headers,
        json=payload
    )
    response.raise_for_status()
    return response.json()

# Exemplo de uso 1: Ajustar horários
updated = update_break(
    break_id=1,
    start_time="12:30:00",
    end_time="13:30:00"
)
print(f"✅ Intervalo {updated['id']} atualizado")
print(f"   Novo horário: {updated['start_time']} - {updated['end_time']}")

# Exemplo de uso 2: Desativar intervalo temporariamente
updated = update_break(break_id=1, is_active=False)
print(f"✅ Intervalo {updated['id']} desativado")

# Exemplo de uso 3: Reativar intervalo
updated = update_break(break_id=1, is_active=True)
print(f"✅ Intervalo {updated['id']} reativado")
```

### TypeScript (axios)

```typescript
interface ProfessionalBreakUpdate {
  start_time?: string;
  end_time?: string;
  is_active?: boolean;
  reason?: string;
}

async function updateBreak(
  breakId: number,
  data: ProfessionalBreakUpdate
): Promise<ProfessionalBreak> {
  /**
   * Atualiza um intervalo existente.
   */
  const response = await apiClient.put<ProfessionalBreak>(
    `/professionals/me/breaks/${breakId}`,
    data
  );
  return response.data;
}

// Exemplo de uso 1: Ajustar horários
let updated = await updateBreak(1, {
  start_time: '12:30:00',
  end_time: '13:30:00'
});
console.log(`✅ Intervalo ${updated.id} atualizado`);
console.log(`   Novo horário: ${updated.start_time} - ${updated.end_time}`);

// Exemplo de uso 2: Desativar intervalo temporariamente
updated = await updateBreak(1, { is_active: false });
console.log(`✅ Intervalo ${updated.id} desativado`);

// Exemplo de uso 3: Reativar intervalo
updated = await updateBreak(1, { is_active: true });
console.log(`✅ Intervalo ${updated.id} reativado`);
```

---

## Deletar Intervalo

Marca o intervalo como inativo (soft delete).

### Python (requests)

```python
def delete_break(break_id: int) -> bool:
    """
    Deleta (desativa) um intervalo.

    Args:
        break_id: ID do intervalo a deletar

    Returns:
        True se deletado com sucesso

    Note:
        Soft delete - o intervalo é marcado como inativo, não removido do banco
    """
    response = requests.delete(
        f"{BASE_URL}/professionals/me/breaks/{break_id}",
        headers=headers
    )
    response.raise_for_status()
    return response.status_code == 204

# Exemplo de uso
if delete_break(break_id=1):
    print("✅ Intervalo deletado com sucesso")
```

### TypeScript (axios)

```typescript
async function deleteBreak(breakId: number): Promise<void> {
  /**
   * Deleta (desativa) um intervalo.
   *
   * Nota: Soft delete - o intervalo é marcado como inativo, não removido do banco
   */
  await apiClient.delete(`/professionals/me/breaks/${breakId}`);
}

// Exemplo de uso
await deleteBreak(1);
console.log('✅ Intervalo deletado com sucesso');
```

---

## Casos de Uso Completos

### Caso 1: Configurar Horários de Almoço Semanais

```python
# Configurar almoço de 12h às 13h de segunda a sexta
days_map = {
    0: "Segunda",
    1: "Terça",
    2: "Quarta",
    3: "Quinta",
    4: "Sexta"
}

for day, name in days_map.items():
    try:
        break_data = create_recurring_break(
            day_of_week=day,
            start_time="12:00:00",
            end_time="13:00:00",
            reason=f"Almoço - {name}"
        )
        print(f"✅ Almoço configurado para {name}")
    except Exception as e:
        print(f"❌ Erro ao configurar {name}: {e}")
```

### Caso 2: Bloquear Férias (Múltiplos Dias)

```python
from datetime import date, timedelta

# Bloquear dias 20/12/2025 a 03/01/2026
start_date = date(2025, 12, 20)
end_date = date(2026, 1, 3)

current_date = start_date
while current_date <= end_date:
    try:
        break_data = create_ponctual_break(
            break_date=current_date,
            start_time="08:00:00",
            end_time="18:00:00",
            reason="Férias"
        )
        print(f"✅ Bloqueado: {current_date.isoformat()}")
    except Exception as e:
        print(f"❌ Erro em {current_date}: {e}")

    current_date += timedelta(days=1)
```

### Caso 3: Relatório de Intervalos Ativos

```python
def generate_breaks_report():
    """Gera relatório de todos os intervalos ativos."""
    result = list_breaks(include_inactive=False)

    recurring_breaks = [b for b in result['breaks'] if b['break_type'] == 'RECURRING']
    ponctual_breaks = [b for b in result['breaks'] if b['break_type'] == 'PONCTUAL']

    print("=" * 60)
    print(f"RELATÓRIO DE INTERVALOS - Professional ID: {result['professional_id']}")
    print("=" * 60)

    print(f"\n📅 INTERVALOS RECORRENTES ({len(recurring_breaks)}):")
    days = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']
    for b in recurring_breaks:
        day_name = days[b['day_of_week']]
        print(f"  • {day_name}: {b['start_time']} - {b['end_time']} ({b['reason']})")

    print(f"\n📆 INTERVALOS PONTUAIS ({len(ponctual_breaks)}):")
    for b in sorted(ponctual_breaks, key=lambda x: x['break_date']):
        print(f"  • {b['break_date']}: {b['start_time']} - {b['end_time']} ({b['reason']})")

    print("\n" + "=" * 60)

# Executar relatório
generate_breaks_report()
```

---

## Tratamento de Erros

### Python (requests)

```python
import requests
from typing import Optional

def safe_create_recurring_break(
    day_of_week: int,
    start_time: str,
    end_time: str,
    reason: Optional[str] = None
) -> Optional[dict]:
    """
    Cria intervalo recorrente com tratamento robusto de erros.

    Returns:
        Dados do intervalo criado ou None se houver erro
    """
    try:
        return create_recurring_break(day_of_week, start_time, end_time, reason)

    except requests.exceptions.HTTPError as e:
        status_code = e.response.status_code

        if status_code == 403:
            print("❌ PERMISSÃO NEGADA:")
            print("   Salão não permite que profissionais criem intervalos customizados.")
            print("   Entre em contato com o administrador do salão.")

        elif status_code == 409:
            detail = e.response.json().get('detail', '')
            print("❌ CONFLITO:")
            if 'agendamento' in detail.lower():
                print("   Já existe agendamento confirmado neste horário.")
                print("   Cancele o agendamento primeiro ou escolha outro horário.")
            else:
                print("   Já existe outro intervalo configurado neste horário.")
                print("   Escolha um horário diferente ou ajuste o intervalo existente.")

        elif status_code == 422:
            errors = e.response.json().get('detail', [])
            print("❌ ERRO DE VALIDAÇÃO:")
            for error in errors:
                field = error['loc'][-1]
                message = error['msg']
                print(f"   • {field}: {message}")

        else:
            print(f"❌ ERRO DESCONHECIDO ({status_code}):")
            print(f"   {e.response.text}")

        return None

    except requests.exceptions.ConnectionError:
        print("❌ ERRO DE CONEXÃO:")
        print("   Não foi possível conectar ao servidor.")
        print("   Verifique sua conexão com a internet.")
        return None

    except requests.exceptions.Timeout:
        print("❌ TIMEOUT:")
        print("   O servidor demorou muito para responder.")
        print("   Tente novamente mais tarde.")
        return None

    except Exception as e:
        print(f"❌ ERRO INESPERADO: {e}")
        return None

# Exemplo de uso
result = safe_create_recurring_break(
    day_of_week=0,
    start_time="12:00:00",
    end_time="13:00:00",
    reason="Almoço"
)

if result:
    print(f"✅ Sucesso! Break criado com ID {result['id']}")
else:
    print("⚠️ Não foi possível criar o intervalo")
```

### TypeScript (axios)

```typescript
import axios, { AxiosError } from 'axios';

async function safeCreateRecurringBreak(
  data: RecurringBreakCreate
): Promise<ProfessionalBreak | null> {
  /**
   * Cria intervalo recorrente com tratamento robusto de erros.
   *
   * Returns:
   *   Dados do intervalo criado ou null se houver erro
   */
  try {
    return await createRecurringBreak(data);
  } catch (error) {
    if (axios.isAxiosError(error)) {
      const axiosError = error as AxiosError;
      const status = axiosError.response?.status;

      if (status === 403) {
        console.error('❌ PERMISSÃO NEGADA:');
        console.error('   Salão não permite que profissionais criem intervalos customizados.');
        console.error('   Entre em contato com o administrador do salão.');
      } else if (status === 409) {
        const detail = (axiosError.response?.data as any)?.detail || '';
        console.error('❌ CONFLITO:');
        if (detail.toLowerCase().includes('agendamento')) {
          console.error('   Já existe agendamento confirmado neste horário.');
          console.error('   Cancele o agendamento primeiro ou escolha outro horário.');
        } else {
          console.error('   Já existe outro intervalo configurado neste horário.');
          console.error('   Escolha um horário diferente ou ajuste o intervalo existente.');
        }
      } else if (status === 422) {
        const errors = (axiosError.response?.data as any)?.detail || [];
        console.error('❌ ERRO DE VALIDAÇÃO:');
        errors.forEach((error: any) => {
          const field = error.loc[error.loc.length - 1];
          const message = error.msg;
          console.error(`   • ${field}: ${message}`);
        });
      } else {
        console.error(`❌ ERRO DESCONHECIDO (${status}):`);
        console.error(`   ${axiosError.response?.data}`);
      }
    } else if (error instanceof Error) {
      if (error.message.includes('Network Error')) {
        console.error('❌ ERRO DE CONEXÃO:');
        console.error('   Não foi possível conectar ao servidor.');
        console.error('   Verifique sua conexão com a internet.');
      } else if (error.message.includes('timeout')) {
        console.error('❌ TIMEOUT:');
        console.error('   O servidor demorou muito para responder.');
        console.error('   Tente novamente mais tarde.');
      } else {
        console.error(`❌ ERRO INESPERADO: ${error.message}`);
      }
    }

    return null;
  }
}

// Exemplo de uso
const result = await safeCreateRecurringBreak({
  day_of_week: 0,
  start_time: '12:00:00',
  end_time: '13:00:00',
  reason: 'Almoço'
});

if (result) {
  console.log(`✅ Sucesso! Break criado com ID ${result.id}`);
} else {
  console.log('⚠️ Não foi possível criar o intervalo');
}
```

---

## 📚 Referências

- **Documentação Swagger:** `http://localhost:8000/docs`
- **Collection Insomnia:** `insomnia_collection_professional_breaks.json`
- **Código Fonte:** `app/api/v1/endpoints/professional_breaks.py`

## 🆘 Suporte

Em caso de dúvidas ou problemas:

1. Consulte a documentação Swagger interativa em `/docs`
2. Verifique os logs do servidor para detalhes de erros
3. Entre em contato com a equipe de desenvolvimento

---

**Última atualização:** 2025-11-21
**Versão da API:** v1
