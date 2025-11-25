"""
Testes de integração para endpoints de Salões.

Testa o fluxo completo:
- Registro (criar salão + profissional OWNER)
- Login
- Buscar dados do salão
- Atualizar salão
"""

from fastapi import status
from app.core.logging_config import get_logger

logger = get_logger(__name__)


# ============================================
# CENÁRIO 1: REGISTRO DE NOVO SALÃO
# ============================================

def test_register_new_salon(client, test_db):
    """
    Testa registro de novo salão + profissional OWNER.
    
    Fluxo:
    1. POST /api/v1/auth/register
    2. Verificar resposta 201 Created
    3. Verificar dados retornados
    4. Verificar se salvou no banco
    """
    
    # ============================================
    # ARRANGE - Preparar dados de entrada
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Beleza Total",
        "salon_address": "Rua das Flores, 123",
        "salon_phone": "(41) 99999-9999"
    }
    
    # ============================================
    # ACT - Fazer requisição
    # ============================================

    # 🔍 DEBUG: Ver URL completa
    logger.debug("\n🔍 Fazendo POST para: /api/v1/auth/register")
    logger.debug(f"🔍 Dados enviados: {register_data}")

    response = client.post(
        "/api/v1/auth/register",
        json=register_data
    )

    # 🔍 DEBUG: Ver resposta
    logger.debug(f"🔍 Status Code: {response.status_code}")
    logger.debug(f"🔍 Resposta: {response.json()}")

    # ============================================
    # ASSERT - Verificar resultados
    # ============================================
    
    # 1. Status code deve ser 201 (Created)
    assert response.status_code == status.HTTP_201_CREATED
    
    # 2. Resposta deve ter estrutura correta
    response_data = response.json()
    assert "access_token" in response_data
    assert "token_type" in response_data
    assert response_data["token_type"] == "bearer"
    assert "professional_id" in response_data
    assert "salon_id" in response_data
    assert "message" in response_data
    
    # 3. IDs devem ser números positivos
    assert response_data["professional_id"] > 0
    assert response_data["salon_id"] > 0
    
    # 4. Token não deve estar vazio
    assert len(response_data["access_token"]) > 20
    
    # ============================================
    # VERIFICAR NO BANCO DE DADOS
    # ============================================
    
    from app.models import Salon, Professional
    
    # Verificar se salão foi criado
    salon = test_db.query(Salon).filter(
        Salon.id == response_data["salon_id"]
    ).first()
    
    assert salon is not None
    assert salon.name == register_data["salon_name"]
    assert salon.address == register_data["salon_address"]
    assert salon.phone == register_data["salon_phone"]
    assert salon.is_active is True
    
    # Verificar se profissional foi criado
    professional = test_db.query(Professional).filter(
        Professional.id == response_data["professional_id"]
    ).first()
    
    assert professional is not None
    assert professional.email == register_data["email"]
    assert professional.name == register_data["name"]
    assert professional.role.value == "OWNER"
    assert professional.salon_id == salon.id
    assert professional.is_active is True
    
    # Verificar se senha foi hasheada (não salva senha em texto)
    assert professional.password_hash != register_data["password"]
    assert professional.password_hash.startswith("$2b$")
    
    salon = test_db.query(Salon).first()
    assert salon is not None
    assert salon.slug == "salao-beleza-total"  # ← Verificar slug gerado


def test_register_duplicate_email(client, test_db):
    """
    Testa que não permite registrar email duplicado.
    
    Fluxo:
    1. Criar primeiro salão
    2. Tentar criar segundo com mesmo email
    3. Deve retornar erro 400
    """
    
    # ============================================
    # ARRANGE - Criar primeiro registro
    # ============================================
    first_register = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Beleza Total",
        "salon_address": "Rua das Flores, 123",
        "salon_phone": "(41) 99999-9999"
    }
    
    response1 = client.post("/api/v1/auth/register", json=first_register)
    assert response1.status_code == status.HTTP_201_CREATED
    
    # ============================================
    # ACT - Tentar registrar email duplicado
    # ============================================
    second_register = {
        "email": "dono@salaoteste.com",  # ← MESMO EMAIL!
        "name": "Maria Santos",
        "password": "outrasenha123",
        "salon_name": "Outro Salão",
        "salon_address": "Outra Rua, 456",
        "salon_phone": "(41) 98888-8888"
    }
    
    response2 = client.post("/api/v1/auth/register", json=second_register)
    
    # ============================================
    # ASSERT - Deve retornar erro
    # ============================================
    assert response2.status_code == status.HTTP_400_BAD_REQUEST
    
    response_data = response2.json()
    assert "detail" in response_data
    # Verificar se mensagem menciona email
    assert "email" in response_data["detail"].lower()


def test_register_invalid_phone_format(client, test_db):
    """
    Testa validação de formato de telefone.
    
    O sistema exige formato: (XX) XXXXX-XXXX
    """
    
    # ============================================
    # ARRANGE - Dados com telefone inválido
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Teste",
        "salon_address": "Rua Teste, 123",
        "salon_phone": "41999999999"  # ← Formato errado (sem parênteses e hífen)
    }
    
    # ============================================
    # ACT - Fazer requisição
    # ============================================
    response = client.post("/api/v1/auth/register", json=register_data)
    
    # ============================================
    # ASSERT - Deve retornar erro de validação
    # ============================================
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    
    response_data = response.json()
    assert "detail" in response_data


def test_register_weak_password(client, test_db):
    """
    Testa validação de senha fraca.
    
    O sistema exige mínimo de 8 caracteres.
    """
    
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "123",  # ← Senha muito curta
        "salon_name": "Salão Teste",
        "salon_address": "Rua Teste, 123",
        "salon_phone": "(41) 99999-9999"
    }
    
    response = client.post("/api/v1/auth/register", json=register_data)
    
    # Deve retornar erro de validação
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


# ============================================
# CENÁRIO 2: LOGIN E ACESSO AO SALÃO
# ============================================

def test_login_and_get_salon_info(client, test_db):
    """
    Testa fluxo completo: Registro → Login → Buscar dados do salão.
    
    Este teste simula um usuário real:
    1. Se cadastra
    2. Faz login
    3. Acessa informações do seu salão
    """
    
    # ============================================
    # PASSO 1: REGISTRAR
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Beleza Total",
        "salon_address": "Rua das Flores, 123",
        "salon_phone": "(41) 99999-9999"
    }
    
    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED
    
    # ============================================
    # PASSO 2: FAZER LOGIN
    # ============================================
    login_data = {
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    }
    
    login_response = client.post("/api/v1/auth/login", json=login_data)
    assert login_response.status_code == status.HTTP_200_OK
    
    login_result = login_response.json()
    assert "access_token" in login_result
    
    # Extrair token para usar nas próximas requisições
    token = login_result["access_token"]
    
    # ============================================
    # PASSO 3: BUSCAR DADOS DO SALÃO (autenticado)
    # ============================================
    headers = {
        "Authorization": f"Bearer {token}"
    }
    
    salon_response = client.get("/api/v1/salons/my-salon", headers=headers)
    assert salon_response.status_code == status.HTTP_200_OK
    
    salon_data = salon_response.json()
    assert salon_data["name"] == register_data["salon_name"]
    assert salon_data["address"] == register_data["salon_address"]
    assert salon_data["phone"] == register_data["salon_phone"]
    assert salon_data["is_active"] is True


def test_access_salon_without_authentication(client, test_db):
    """
    Testa que não é possível acessar dados do salão sem autenticação.
    
    Endpoint protegido deve retornar 401 Unauthorized.
    """
    
    # Tentar acessar sem token
    response = client.get("/api/v1/salons/my-salon")
    
    # Deve retornar não autorizado
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


# ============================================
# CENÁRIO 3: ATUALIZAÇÃO DO SALÃO
# ============================================

def test_update_salon_info(client, test_db):
    """
    Testa atualização de dados do salão.
    
    Fluxo:
    1. Registrar
    2. Login
    3. Atualizar dados do salão
    4. Verificar se foi atualizado
    """
    
    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Original",
        "salon_address": "Endereço Original",
        "salon_phone": "(41) 99999-9999"
    }
    
    client.post("/api/v1/auth/register", json=register_data)
    
    login_response = client.post("/api/v1/auth/login", json={
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    })
    
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # ============================================
    # ACT: Atualizar dados do salão
    # ============================================
    update_data = {
        "address": "Novo Endereço, 456",
        "phone": "(41) 98888-8888"
    }

    update_response = client.put(
        "/api/v1/salons/my-salon",
        json=update_data,
        headers=headers
    )

    # ============================================
    # ASSERT: Verificar atualização
    # ============================================
    assert update_response.status_code == status.HTTP_200_OK

    updated_salon = update_response.json()
    assert updated_salon["name"] == "Salão Original"  # Nome NÃO muda
    assert updated_salon["address"] == "Novo Endereço, 456"
    assert updated_salon["phone"] == "(41) 98888-8888"

def test_cannot_update_salon_name(client, test_db):
    """
    Testa que não é possível alterar o nome do salão.
    
    Regra de negócio: Nome é imutável após criação para
    manter consistência do link público.
    """
    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Original",
        "salon_address": "Endereço Original",
        "salon_phone": "(41) 99999-9999"
    }
    
    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED
    
    login_response = client.post("/api/v1/auth/login", json={
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    })
    
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # ============================================
    # ACT: Tentar atualizar nome do salão
    # ============================================
    update_data = {
        "name": "Salão Novo Nome",  # ← Tentando mudar nome!
        "address": "Novo Endereço, 456"
    }
    
    response = client.put(
        "/api/v1/salons/my-salon",
        json=update_data,
        headers=headers
    )
    
    # ============================================
    # ASSERT: Deve retornar erro 400
    # ============================================
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    
    response_data = response.json()
    assert "detail" in response_data
    
    # Verificar mensagem de erro
    detail = response_data["detail"].lower()
    assert "nome" in detail
    assert "não pode ser alterado" in detail or "imutável" in detail
    
    # ============================================
    # VERIFICAR: Nome permanece o original
    # ============================================
    salon_response = client.get("/api/v1/salons/my-salon", headers=headers)
    assert salon_response.status_code == status.HTTP_200_OK
    
    salon_data = salon_response.json()
    assert salon_data["name"] == "Salão Original"  # ✅ Nome NÃO mudou
    
    # Mas outros campos podem ter mudado
    # (Nota: endereço não mudou porque deu erro antes)


def test_can_update_salon_address_and_phone(client, test_db):
    """
    Testa que é possível atualizar endereço e telefone do salão.
    
    Apenas campos permitidos: address, phone, is_active.
    """
    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Teste",
        "salon_address": "Endereço Original, 123",
        "salon_phone": "(41) 99999-9999"
    }
    
    client.post("/api/v1/auth/register", json=register_data)
    
    login_response = client.post("/api/v1/auth/login", json={
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    })
    
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # ============================================
    # ACT: Atualizar campos permitidos
    # ============================================
    update_data = {
        "address": "Novo Endereço, 456",
        "phone": "(41) 98888-8888"
    }
    
    response = client.put(
        "/api/v1/salons/my-salon",
        json=update_data,
        headers=headers
    )
    
    # ============================================
    # ASSERT: Deve atualizar com sucesso
    # ============================================
    assert response.status_code == status.HTTP_200_OK
    
    salon_data = response.json()
    assert salon_data["name"] == "Salão Teste"  # Nome permanece
    assert salon_data["address"] == "Novo Endereço, 456"  # ✅ Endereço mudou
    assert salon_data["phone"] == "(41) 98888-8888"  # ✅ Telefone mudou


def test_update_salon_with_same_name_is_allowed(client, test_db):
    """
    Testa que enviar o mesmo nome não gera erro.
    
    Se o usuário envia o nome atual (sem mudar), deve funcionar.
    """
    # ============================================
    # SETUP
    # ============================================
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Teste",
        "salon_address": "Endereço Original",
        "salon_phone": "(41) 99999-9999"
    }
    
    client.post("/api/v1/auth/register", json=register_data)
    
    login_response = client.post("/api/v1/auth/login", json={
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    })
    
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # ============================================
    # ACT: Enviar o mesmo nome + novo endereço
    # ============================================
    update_data = {
        "name": "Salão Teste",  # ← Mesmo nome (deve ser ignorado)
        "address": "Novo Endereço"
    }
    
    response = client.put(
        "/api/v1/salons/my-salon",
        json=update_data,
        headers=headers
    )
    
    # ============================================
    # ASSERT: Deve funcionar normalmente
    # ============================================
    assert response.status_code == status.HTTP_200_OK
    
    salon_data = response.json()
    assert salon_data["name"] == "Salão Teste"  # Nome continua igual
    assert salon_data["address"] == "Novo Endereço"  # Endereço mudou

def test_get_salon_returns_slug(client, test_db):
    """Testa que o endpoint de salão retorna o slug."""
    
    # Setup: registrar e fazer login
    register_data = {
        "email": "dono@salaoteste.com",
        "name": "João Silva",
        "password": "senha12345678",
        "salon_name": "Salão Teste",
        "salon_address": "Rua Teste, 123",
        "salon_phone": "(41) 99999-9999"
    }
    
    client.post("/api/v1/auth/register", json=register_data)
    
    login_response = client.post("/api/v1/auth/login", json={
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    })
    
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # Act: Buscar dados do salão
    response = client.get("/api/v1/salons/my-salon", headers=headers)
    
    # Assert: Deve retornar slug
    assert response.status_code == status.HTTP_200_OK
    
    salon_data = response.json()
    assert "slug" in salon_data  # ← Verificar que slug existe
    assert salon_data["slug"] == "salao-teste"  # ← Verificar valor
    assert salon_data["name"] == "Salão Teste"