# Roteiro de Testes V1: Zelo API

Este roteiro de testes descreve os cenários para validar a API Zelo, com foco em processos de ponta a ponta que simulam a jornada de usuários do sistema, como administradores de salão, profissionais e clientes.

## Estratégia de Testes

Os testes serão orientados por processos de negócio, cobrindo o ciclo de vida completo das operações de um salão de beleza. A estratégia inclui:

- **Testes de Integração:** Foco na interação entre os diferentes componentes da API (endpoints, serviços, modelos).
- **Testes de Cenário:** Simulação de fluxos de trabalho realistas para garantir que a lógica de negócio seja implementada corretamente.
- **Testes de Validação de Dados:** Garantir que a API lida corretamente com dados de entrada válidos e inválidos.
- **Testes de Segurança:** Verificar se os mecanismos de autenticação e autorização estão funcionando como esperado.

## Cenários de Teste

### Fase 1: Configuração Inicial do Salão

O objetivo desta fase é garantir que um novo salão possa ser configurado corretamente no sistema.

- **Cenário 1.1: Cadastro de um novo salão**
  - **Descrição:** Um administrador cadastra um novo salão.
  - **Passos:**
    1. Fazer uma requisição `POST` para `/api/v1/salons` com os dados do salão.
    2. Verificar se a resposta é `201 Created` e se os dados do salão retornado estão corretos.
    3. Verificar se o salão foi salvo no banco de dados.

- **Cenário 1.2: Cadastro de serviços**
  - **Descrição:** Um administrador cadastra os serviços oferecidos pelo salão.
  - **Passos:**
    1. Fazer uma requisição `POST` para `/api/v1/services` com os dados do serviço.
    2. Verificar se a resposta é `201 Created` e se os dados do serviço retornado estão corretos.
    3. Verificar se o serviço foi salvo no banco de dados.

- **Cenário 1.3: Cadastro de profissionais**
  - **Descrição:** Um administrador cadastra os profissionais que trabalham no salão.
  - **Passos:**
    1. Fazer uma requisição `POST` para `/api/v1/professionals` com os dados do profissional.
    2. Verificar se a resposta é `201 Created` e se os dados do profissional retornado estão corretos.
    3. Verificar se o profissional foi salvo no banco de dados.

- **Cenário 1.4: Associação de profissionais a mais de um salão**
  - **Descrição:** Um administrador associa um profissional a mais de um salão.
  - **Passos:**
    1. Cadastrar dois salões.
    2. Cadastrar um profissional.
    3. Associar o profissional aos dois salões.
    4. Verificar se o profissional está corretamente associado a ambos os salões.

- **Cenário 1.5: Definição de horários de trabalho**
  - **Descrição:** Um administrador define os horários de trabalho de um profissional.
  - **Passos:**
    1. Fazer uma requisição `POST` para `/api/v1/work-schedules` com os dados de horário de trabalho.
    2. Verificar se a resposta é `201 Created` e se os dados retornados estão corretos.
    3. Verificar se os horários foram salvos no banco de dados.

### Fase 2: Jornada do Cliente

O objetivo desta fase é testar a experiência do cliente, desde o cadastro até o gerenciamento de seus agendamentos.

- **Cenário 2.1: Auto-cadastro de cliente**
  - **Descrição:** Um cliente se cadastra no sistema.
  - **Passos:**
    1. Fazer uma requisição `POST` para `/api/v1/customers` com os dados do cliente.
    2. Verificar se a resposta é `201 Created` e se os dados do cliente retornado estão corretos.
    3. Verificar se o cliente foi salvo no banco de dados.

- **Cenário 2.2: Busca por disponibilidade de horários**
  - **Descrição:** Um cliente busca por horários disponíveis para um determinado serviço e profissional.
  - **Passos:**
    1. Fazer uma requisição `GET` para `/api/v1/availability` com os parâmetros de busca (serviço, profissional, data).
    2. Verificar se a resposta é `200 OK` e se a lista de horários disponíveis está correta.

- **Cenário 2.3: Agendamento de um serviço**
  - **Descrição:** Um cliente faz um novo agendamento.
  - **Passos:**
    1. Fazer uma requisição `POST` para `/api/v1/appointments` com os dados do agendamento.
    2. Verificar se a resposta é `201 Created` e se os dados do agendamento retornado estão corretos.
    3. Verificar se o agendamento foi salvo no banco de dados.
    4. Verificar se o horário agendado não está mais disponível para outros clientes.

- **Cenário 2.4: Cancelamento de um agendamento**
  - **Descrição:** Um cliente cancela um agendamento existente.
  - **Passos:**
    1. Fazer uma requisição `DELETE` para `/api/v1/appointments/{appointment_id}`.
    2. Verificar se a resposta é `204 No Content`.
    3. Verificar se o status do agendamento foi atualizado para "cancelado" no banco de dados.
    4. Verificar se o horário do agendamento cancelado voltou a ficar disponível.

### Fase 3: Gerenciamento de Agendamentos

O objetivo desta fase é testar o gerenciamento dos agendamentos pelo salão.

- **Cenário 3.1: Confirmação de comparecimento (check-in)**
  - **Descrição:** O salão confirma que o cliente compareceu ao agendamento.
  - **Passos:**
    1. Fazer uma requisição `PATCH` para `/api/v1/appointments/{appointment_id}/check-in`.
    2. Verificar se a resposta é `200 OK`.
    3. Verificar se o status do agendamento foi atualizado para "concluído" no banco de dados.

- **Cenário 3.2: Registro de não comparecimento (no-show)**
  - **Descrição:** O salão registra que o cliente não compareceu ao agendamento.
  - **Passos:**
    1. Fazer uma requisição `PATCH` para `/api/v1/appointments/{appointment_id}/no-show`.
    2. Verificar se a resposta é `200 OK`.
    3. Verificar se o status do agendamento foi atualizado para "não compareceu" no banco de dados.

## Próximos Passos

- Implementar os testes de acordo com os cenários descritos acima, utilizando `pytest`.
- Configurar um ambiente de teste com um banco de dados separado para não interferir com os dados de desenvolvimento ou produção.
- Integrar a execução dos testes em um pipeline de CI/CD para garantir a qualidade contínua do código.
