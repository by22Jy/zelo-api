# Guia Completo: Gerenciamento de Migrations com Alembic

Este documento serve como referência definitiva para trabalhar com migrations no seu projeto. Ele foi criado a partir de experiências reais e erros que já cometemos, transformados em aprendizado. Mantenha este guia sempre à mão durante o desenvolvimento.

---

## Entendendo o Fluxo Correto de Trabalho

Antes de mergulharmos nos passos práticos, é fundamental entender como o Alembic funciona internamente. O Alembic mantém três estados que precisam estar sempre sincronizados:

1. **Seus arquivos de código Python** que definem os modelos
2. **Os arquivos de migration** que descrevem as mudanças no banco de dados
3. **O próprio banco de dados** com suas tabelas e uma tabela especial chamada `alembic_version` que rastreia qual migration foi aplicada por último

Quando você gera uma migration com `alembic revision --autogenerate`, o Alembic compara o estado dos seus modelos Python com o estado atual do banco de dados e cria um arquivo que descreve as diferenças encontradas. Quando você aplica essa migration com `alembic upgrade head`, o Alembic executa as instruções SQL geradas e atualiza a tabela `alembic_version` para registrar que aquela migration foi aplicada.

**É crucial manter esses três estados sempre alinhados**, e este guia vai te mostrar como fazer isso.

---

## Passo 1: Criando um Novo Modelo (O Caminho Correto)

Quando você está criando um novo modelo no seu projeto, existe uma sequência específica de passos que garante que tudo funcionará corretamente.

### 1.1 Criar o Arquivo do Modelo

Primeiro, você cria o arquivo do modelo no diretório `app/models/`. Vamos usar um exemplo concreto para ilustrar. Imagine que você está criando um modelo chamado `Service`. Você criaria o arquivo `app/models/service.py` com o seguinte conteúdo estrutural, sempre lembrando de incluir a linha mágica `from __future__ import annotations` no topo:

```python
from __future__ import annotations

from typing import TYPE_CHECKING
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, Integer, ForeignKey
from datetime import datetime

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.salon import Salon

class Service(Base):
    __tablename__ = 'services'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    salon_id: Mapped[int] = mapped_column(ForeignKey('salons.id'), nullable=False)

    # Use string no relationship para evitar importações circulares
    salon: Mapped[Salon] = relationship("Salon", back_populates="services")
```

**Observe que você está usando strings no `relationship()` e importando as classes dependentes dentro de `if TYPE_CHECKING:`**. Isso é fundamental para evitar importações circulares, que são um dos problemas mais comuns ao trabalhar com relacionamentos bidirecionais no SQLAlchemy.

---

### 1.2 Atualizar o Arquivo `__init__.py` (⚠️ PASSO CRÍTICO)

**Este é o passo que você deve SEMPRE lembrar** e que, se esquecido, causa o problema da tabela não ser criada. Imediatamente após criar o novo modelo, você precisa abrir o arquivo `app/models/__init__.py` e adicionar a importação explícita do seu novo modelo.

Este arquivo funciona como um **registro central de todos os modelos do projeto**, e é através dele que o Alembic descobre quais tabelas existem.

A estrutura do seu `__init__.py` deve seguir uma ordem lógica:

1. Importa a `Base` primeiro
2. Modelos principais que não dependem de outros
3. Modelos que têm dependências
4. Tabelas associativas por último

```python
# ============================================
# app/models/__init__.py
# ============================================
"""
Registro central de todos os modelos do projeto.

⚠️ REGRA DE OURO: Todo novo modelo DEVE ser importado aqui
para que o Alembic possa detectá-lo durante autogenerate.

A ordem de importação segue a hierarquia de dependências:
1. Base (sempre primeiro)
2. Modelos independentes (Salon)
3. Modelos dependentes (Professional, Service)
4. Tabelas associativas (ProfessionalService)
"""

from app.models.base import Base
from app.models.salon import Salon
from app.models.professional import Professional, ProfessionalRole
from app.models.service import Service  # ← SEU NOVO MODELO AQUI
from app.models.professional_service import ProfessionalService

__all__ = [
    "Base",
    "Salon",
    "Professional",
    "ProfessionalRole",
    "Service",  # ← E AQUI NA LISTA __all__
    "ProfessionalService",
]
```

A lista `__all__` não é estritamente necessária para o funcionamento do Alembic, mas é uma boa prática porque deixa explícito quais classes são parte da API pública do módulo e ajuda ferramentas de análise estática a entenderem melhor seu código.

---

### 1.3 Gerar a Migration

Agora que seu modelo está criado e devidamente registrado no `__init__.py`, você pode gerar a migration. Abra o terminal e execute:

```bash
alembic revision --autogenerate -m "add services table"
```

O Alembic vai comparar seus modelos com o estado atual do banco de dados e gerar um arquivo em `alembic/versions/` com um nome como `2024xxxx_add_services_table.py`.

**⚠️ IMPORTANTE: Sempre inspecione o arquivo gerado antes de aplicar!**

Abra o arquivo e verifique:

- A tabela está sendo criada com todas as colunas esperadas?
- Os tipos de dados estão corretos?
- As foreign keys estão apontando para as tabelas certas?
- Os índices e constraints estão todos presentes?

---

### 1.4 Aplicar a Migration

Se tudo estiver correto no arquivo gerado, você pode aplicar a migration ao banco de dados:

```bash
alembic upgrade head
```

Neste momento, o Alembic vai:

1. Executar as instruções SQL para criar a nova tabela
2. Atualizar a tabela `alembic_version` para registrar que essa migration foi aplicada

Você pode verificar que tudo funcionou:

```bash
# Ver o estado atual das migrations
alembic current

# Ou conectar no banco e listar as tabelas
psql -d seu_banco -c "\dt"
```

---

## Passo 2: Quando Você Esquece de Importar no `__init__.py`

Inevitavelmente, você vai esquecer de adicionar um modelo ao `__init__.py` em algum momento. Isso é completamente normal e acontece com todo mundo. O importante é saber como identificar e corrigir o problema sem causar inconsistências no sistema.

### 2.1 Identificando o Problema

Você vai perceber que esqueceu a importação quando:

- Executar `alembic revision --autogenerate` e o Alembic não gerar a criação da nova tabela esperada
- Abrir o arquivo de migration gerado e não encontrar a tabela que deveria estar lá
- A tabela está faltando no banco de dados após aplicar a migration

---

### 2.2 A Tentação Perigosa: Deletar a Migration

Quando você percebe que a migration está incompleta, a primeira reação pode ser simplesmente deletar o arquivo de migration e gerar um novo.

**⚠️ ATENÇÃO: Resista a essa tentação se você já executou `alembic upgrade head`!**

**Cenários:**

- ✅ **SEGURO**: Se você apenas gerou a migration mas NÃO aplicou, então é seguro deletar o arquivo e gerar um novo após adicionar a importação no `__init__.py`

- ❌ **PERIGOSO**: Se você já aplicou a migration no banco de dados, deletar o arquivo diretamente cria uma inconsistência grave

**O problema:** O banco de dados tem a tabela `alembic_version` apontando para uma migration que não existe mais nos seus arquivos. Quando você tentar fazer qualquer operação com o Alembic depois disso, ele vai ficar confuso e dar erro de **"Can't locate revision"**.

---

### 2.3 O Caminho Correto: Downgrade Primeiro

Se você já aplicou a migration incompleta no banco de dados, o procedimento correto envolve primeiro reverter as mudanças no banco antes de deletar o arquivo.

**Sequência de comandos:**

```bash
# 1. Primeiro, faça o downgrade para voltar o banco ao estado anterior
alembic downgrade -1

# 2. Somente depois, delete o arquivo de migration
rm alembic/versions/xxxx_nome_da_migration_incompleta.py

# 3. Adicione a importação que estava faltando no __init__.py
# (edite o arquivo app/models/__init__.py)

# 4. Gere uma nova migration completa
alembic revision --autogenerate -m "add complete tables with all models"

# 5. Verifique o arquivo gerado
cat alembic/versions/xxxx_add_complete_tables_with_all_models.py

# 6. Aplique a migration
alembic upgrade head
```

**O que acontece no downgrade:**

- O Alembic lê o método `downgrade()` do arquivo de migration
- Executa as instruções que desfazem as mudanças (tipicamente `op.drop_table()`)
- Atualiza a tabela `alembic_version` para apontar para a migration anterior

**Somente depois que o downgrade foi executado com sucesso é que você pode deletar o arquivo de migration com segurança.**

---

## Passo 3: Quando Você Já Deletou o Arquivo (Recuperação de Estado Inconsistente)

Se você já cometeu o erro de deletar a migration antes de fazer o downgrade e está com o erro **"Can't locate revision"**, você tem algumas opções de recuperação. A escolha depende do contexto em que você está trabalhando.

### 3.1 Em Ambiente de Desenvolvimento (Sem Dados Importantes)

**✅ RECOMENDADO:** Se você está em desenvolvimento inicial e não tem dados críticos no banco de dados, a solução mais limpa é **resetar completamente**.

Isso significa dropar o banco de dados inteiro e começar do zero com uma migration inicial limpa. Isso elimina qualquer possibilidade de inconsistências persistirem e te dá um ponto de partida sólido.

**Os passos detalhados para resetar o banco estão descritos na próxima seção deste documento.**

---

### 3.2 Em Ambiente com Dados Importantes

Se você tem dados no banco que não pode perder, você precisa editar manualmente a tabela `alembic_version` para sincronizá-la com uma migration que ainda existe nos seus arquivos.

**Passo a passo:**

```bash
# 1. Conecte no banco e veja qual revision está registrada
psql -d seu_banco -c "SELECT * FROM alembic_version;"
```

```bash
# 2. Liste os arquivos de migration que ainda existem
ls alembic/versions/
```

```bash
# 3. Escolha a última migration que você sabe que foi aplicada corretamente
# Abra esse arquivo e copie o identificador da revision (algo como abc123def456)
cat alembic/versions/abc123_alguma_migration.py | head -5
```

```sql
-- 4. Atualize manualmente a tabela alembic_version
UPDATE alembic_version SET version_number = 'abc123def456';
```

```bash
# 5. Agora você pode gerar uma nova migration
alembic revision --autogenerate -m "add missing tables"

# 6. Aplique a nova migration
alembic upgrade head
```

---

## Checklist de Boas Práticas

Aqui está uma lista de verificação que você pode consultar antes de gerar e aplicar qualquer migration:

**Antes de gerar a migration:**

- ✅ Todos os novos modelos foram adicionados ao `app/models/__init__.py` com suas importações explícitas
- ✅ Todos os modelos têm `from __future__ import annotations` no topo do arquivo
- ✅ Os relacionamentos usam strings nos argumentos do `relationship()`, não as classes diretamente
- ✅ As importações de tipos estão dentro de `if TYPE_CHECKING:`

**Antes de aplicar a migration:**

- ✅ Inspecione o arquivo de migration gerado
- ✅ Confirme que todas as tabelas esperadas estão sendo criadas
- ✅ Verifique se as foreign keys e constraints estão corretas

**Se precisar desfazer uma migration:**

- ✅ Sempre faça `downgrade` antes de deletar o arquivo
- ✅ Nunca delete um arquivo de migration já aplicado sem fazer downgrade primeiro

**Práticas gerais:**

- ✅ Mantenha backups regulares do banco de dados em ambientes de desenvolvimento
- ✅ Teste suas migrations em um banco de dados de desenvolvimento antes de aplicar em produção

---

## Comandos Úteis do Alembic

Aqui estão alguns comandos que você vai usar frequentemente no dia a dia:

```bash
# Ver qual é a revision atual aplicada no banco de dados
alembic current

# Ver o histórico completo de migrations
alembic history --verbose

# Aplicar todas as migrations pendentes
alembic upgrade head

# Voltar para uma migration específica
alembic downgrade <identificador_da_revision>

# Voltar N migrations
alembic downgrade -N

# Ver o SQL que seria executado sem realmente executar
alembic upgrade head --sql

# Ver informações detalhadas sobre uma revision específica
alembic show <identificador_da_revision>
```

---

## Entendendo Erros Comuns

### Erro: "Can't locate revision identified by 'xxxx'"

**O que significa:** O banco de dados tem uma referência a uma migration que não existe mais nos seus arquivos.

**Solução:** Edite manualmente a `alembic_version` (seção 3.2) ou resete o banco (próxima seção).

---

### Erro: "Target database is not up to date"

**O que significa:** Existem migrations pendentes que não foram aplicadas.

**Solução:** Execute `alembic upgrade head` para resolver.

---

### Migration gerada está vazia ou não contém as tabelas esperadas

**O que significa:** Algum modelo não foi importado no `__init__.py` ou tem algum problema de sintaxe que impediu o Python de carregá-lo.

**Solução:**

1. Verifique se o modelo está importado no `__init__.py`
2. Tente importar o modelo manualmente no Python para ver se há erros de sintaxe:
   ```bash
   python -c "from app.models.seu_modelo import SeuModelo"
   ```

---

### Erro: "TypeError: 'type' object does not support item assignment"

**O que significa:** Você está usando a sintaxe antiga `Column` misturada com a nova sintaxe `Mapped`, ou está usando `=` ao invés de `:` na anotação de tipo.

**Solução:** Use sempre a sintaxe correta do SQLAlchemy 2.0:

```python
# ❌ ERRADO
id = Mapped[int] = mapped_column(primary_key=True)

# ✅ CORRETO
id: Mapped[int] = mapped_column(primary_key=True)
```

---

## Conclusão

O gerenciamento de migrations é uma parte fundamental do desenvolvimento com banco de dados, e dominar esse fluxo de trabalho vai economizar muitas horas de debugging e frustração.

A chave é sempre manter os três estados sincronizados: **código**, **migrations** e **banco de dados**.

Quando você segue o processo correto de:

1. Adicionar importações no `__init__.py`
2. Gerar migrations
3. Inspecioná-las cuidadosamente
4. Aplicá-las com segurança

Tudo flui suavemente. E quando algo dá errado, você agora tem o conhecimento para identificar e corrigir o problema de forma sistemática.

**Mantenha este documento sempre à mão e consulte-o sempre que for trabalhar com migrations.** Com o tempo, esses processos vão se tornar segunda natureza, mas até lá, não hesite em voltar aqui para confirmar que está seguindo os passos corretos.

---

## Próximos Passos

No próximo documento, vamos detalhar o processo completo de **reset do banco de dados**, incluindo como fazer backup, como dropar e recriar o banco, e como gerar uma migration inicial limpa com todos os modelos.
