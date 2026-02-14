"""
Testes de integração para endpoints de Profissionais.

Cenário 1.3: Cadastro de Profissionais (ROTEIRO_TESTES_V1.md)

Testa o fluxo completo:
- Criar salão (via registro)
- Login como OWNER
- Criar profissional
- Validações de negócio
"""

from fastapi import status
from app.core.logging_config import get_logger

logger = get_logger(__name__)


# ============================================
# CENÁRIO 1.3: CADASTRO DE PROFISSIONAIS
# ============================================

def test_create_professional(client, test_db):
    """
    Testa cadastro de novo profissional.

    Fluxo:
    1. Registrar salão + professional OWNER
    2. Fazer login
    3. POST /api/v1/professionals
    4. Verificar resposta 201 Created
    5. Verificar dados retornados
    6. Verificar se salvou no banco
    7. Verificar senha hasheada
    """

    # ============================================
    # SETUP: Registrar e fazer login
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

    login_data = {
        "email": "dono@salaoteste.com",
        "password": "senha12345678"
    }

    login_response = client.post("/api/v1/auth/login", json=login_data)
    assert login_response.status_code == status.HTTP_200_OK

    token = login_response.cookies["access_token"]
    salon_id = register_response.json()["user"]["salon_id"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ARRANGE - Preparar dados do profissional
    # ============================================
    professional_data = {
        "email": "maria@salaoteste.com",
        "name": "Maria Santos",
        "password": "senha12345678"
    }

    # ============================================
    # ACT - Fazer requisição
    # ============================================

    # 🔍 DEBUG: Ver URL completa
    logger.debug("\n🔍 Fazendo POST para: /api/v1/professionals")
    logger.debug(f"🔍 Dados enviados: {professional_data}")

    response = client.post(
        "/api/v1/professionals",
        json=professional_data,
        headers=headers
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
    assert "id" in response_data
    assert "email" in response_data
    assert "name" in response_data
    assert "role" in response_data
    assert "is_active" in response_data
    assert "salon_id" in response_data
    assert "created_at" in response_data
    assert "updated_at" in response_data

    # 3. Dados devem corresponder ao enviado
    assert response_data["email"] == professional_data["email"]
    assert response_data["name"] == professional_data["name"]
    assert response_data["is_active"] is True
    assert response_data["salon_id"] == salon_id

    # 4. Role padrão deve ser PROFESSIONAL
    assert response_data["role"] == "PROFESSIONAL"

    # 5. ID deve ser número positivo
    assert response_data["id"] > 0

    # 6. Não deve retornar senha
    assert "password" not in response_data
    assert "password_hash" not in response_data

    # ============================================
    # VERIFICAR NO BANCO DE DADOS
    # ============================================

    from app.models import Professional

    # Verificar se profissional foi criado
    professional = test_db.query(Professional).filter(
        Professional.id == response_data["id"]
    ).first()

    assert professional is not None
    assert professional.email == professional_data["email"]
    assert professional.name == professional_data["name"]
    assert professional.role.value == "PROFESSIONAL"
    assert professional.is_active is True
    assert professional.salon_id == salon_id

    # Verificar se senha foi hasheada (bcrypt)
    assert professional.password_hash != professional_data["password"]
    assert professional.password_hash.startswith("$2b$")


def test_create_professional_with_custom_role(client, test_db):
    """
    Testa criação de profissional com role customizado (ADMIN).

    OWNER pode definir o role ao criar profissional.
    """

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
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

    token = login_response.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ARRANGE - Profissional com role ADMIN
    # ============================================
    professional_data = {
        "email": "admin@salaoteste.com",
        "name": "Carlos Admin",
        "password": "senha12345678",
        "role": "ADMIN"  # ← Role customizado
    }

    # ============================================
    # ACT - Criar profissional
    # ============================================
    response = client.post("/api/v1/professionals", json=professional_data, headers=headers)

    # ============================================
    # ASSERT - Verificar role correto
    # ============================================
    assert response.status_code == status.HTTP_201_CREATED

    response_data = response.json()
    assert response_data["role"] == "ADMIN"  # ✅ Role foi aplicado
    assert response_data["email"] == professional_data["email"]

    # Verificar no banco
    from app.models import Professional

    professional = test_db.query(Professional).filter(
        Professional.id == response_data["id"]
    ).first()

    assert professional.role.value == "ADMIN"


def test_create_duplicate_professional_in_same_salon(client, test_db):
    """
    Testa que não permite criar profissional com email duplicado no mesmo salão.

    Fluxo:
    1. Criar primeiro profissional
    2. Tentar criar segundo com mesmo email
    3. Deve retornar erro 409 Conflict
    """

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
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

    token = login_response.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ARRANGE - Criar primeiro profissional
    # ============================================
    first_professional = {
        "email": "maria@salaoteste.com",
        "name": "Maria Santos",
        "password": "senha12345678"
    }

    response1 = client.post("/api/v1/professionals", json=first_professional, headers=headers)
    assert response1.status_code == status.HTTP_201_CREATED

    # ============================================
    # ACT - Tentar criar profissional com email duplicado
    # ============================================
    duplicate_professional = {
        "email": "maria@salaoteste.com",  # ← MESMO EMAIL!
        "name": "Outra Maria",
        "password": "outrasenha123"
    }

    response2 = client.post("/api/v1/professionals", json=duplicate_professional, headers=headers)

    # ============================================
    # ASSERT - Deve retornar erro
    # ============================================
    assert response2.status_code == status.HTTP_409_CONFLICT

    response_data = response2.json()
    assert "detail" in response_data
    # Verificar se mensagem menciona vínculo ou email
    detail_lower = response_data["detail"].lower()
    assert "vínculo" in detail_lower or "vinculo" in detail_lower or "email" in detail_lower


def test_create_professional_in_different_salons(client, test_db):
    """
    Testa que MESMO email pode ser usado em salões diferentes.

    A validação de email único é por salão, não global.

    Fluxo:
    1. Criar Salão A e adicionar profissional "maria@email.com"
    2. Criar Salão B e adicionar profissional "maria@email.com"
    3. Ambos devem ser criados com sucesso
    """

    # ============================================
    # SETUP: Criar Salão A
    # ============================================
    salon_a_register = {
        "email": "donoa@salaoa.com",
        "name": "Dono A",
        "password": "senha12345678",
        "salon_name": "Salão A",
        "salon_address": "Rua A, 123",
        "salon_phone": "(41) 99999-1111"
    }

    register_a = client.post("/api/v1/auth/register", json=salon_a_register)
    assert register_a.status_code == status.HTTP_201_CREATED

    login_a = client.post("/api/v1/auth/login", json={
        "email": "donoa@salaoa.com",
        "password": "senha12345678"
    })

    token_a = login_a.cookies["access_token"]
    salon_a_id = register_a.json()["user"]["salon_id"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # ============================================
    # SETUP: Criar Salão B
    # ============================================
    salon_b_register = {
        "email": "donob@salaob.com",
        "name": "Dono B",
        "password": "senha12345678",
        "salon_name": "Salão B",
        "salon_address": "Rua B, 456",
        "salon_phone": "(41) 99999-2222"
    }

    register_b = client.post("/api/v1/auth/register", json=salon_b_register)
    assert register_b.status_code == status.HTTP_201_CREATED

    login_b = client.post("/api/v1/auth/login", json={
        "email": "donob@salaob.com",
        "password": "senha12345678"
    })

    token_b = login_b.cookies["access_token"]
    salon_b_id = register_b.json()["user"]["salon_id"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # ============================================
    # ACT: Criar profissional com MESMO email em ambos os salões
    # ============================================
    professional_data = {
        "email": "maria@trabalhadora.com",  # ← Mesmo email
        "name": "Maria Santos",
        "password": "senha12345678"
    }

    # Criar no Salão A
    response_a = client.post("/api/v1/professionals", json=professional_data, headers=headers_a)

    # Criar no Salão B (mesmo email!)
    response_b = client.post("/api/v1/professionals", json=professional_data, headers=headers_b)

    # ============================================
    # ASSERT: Ambos devem ser criados com sucesso
    # ============================================
    assert response_a.status_code == status.HTTP_201_CREATED
    assert response_b.status_code == status.HTTP_201_CREATED

    # Verificar que pertencem a salões diferentes
    professional_a_data = response_a.json()
    professional_b_data = response_b.json()

    assert professional_a_data["salon_id"] == salon_a_id
    assert professional_b_data["salon_id"] == salon_b_id
    assert professional_a_data["id"] != professional_b_data["id"]  # IDs diferentes
    assert professional_a_data["email"] == professional_b_data["email"]  # Mesmo email

    # ============================================
    # VERIFICAR NO BANCO: Dois profissionais distintos
    # ============================================
    from app.models import Professional

    professionals = test_db.query(Professional).filter(
        Professional.email == "maria@trabalhadora.com"
    ).all()

    assert len(professionals) == 2  # Dois vínculos com mesmo email

    salon_ids = [p.salon_id for p in professionals]
    assert salon_a_id in salon_ids
    assert salon_b_id in salon_ids


def test_create_professional_without_authentication(client, test_db):
    """
    Testa que não é possível criar profissional sem autenticação.

    Endpoint protegido deve retornar 401 Unauthorized.
    """

    # ============================================
    # ARRANGE - Dados do profissional
    # ============================================
    professional_data = {
        "email": "maria@salaoteste.com",
        "name": "Maria Santos",
        "password": "senha12345678"
    }

    # ============================================
    # ACT - Tentar criar sem token
    # ============================================
    response = client.post("/api/v1/professionals", json=professional_data)

    # ============================================
    # ASSERT - Deve retornar não autorizado
    # ============================================
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_create_professional_with_invalid_email(client, test_db):
    """
    Testa validação de email inválido.

    O sistema exige formato de email válido.
    """

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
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

    token = login_response.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ACT & ASSERT: Testar email inválido
    # ============================================
    professional_data_invalid = {
        "email": "emailinvalido",  # ← Email sem @
        "name": "Maria Santos",
        "password": "senha12345678"
    }

    response = client.post("/api/v1/professionals", json=professional_data_invalid, headers=headers)
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_create_professional_with_weak_password(client, test_db):
    """
    Testa validação de senha fraca.

    O sistema exige mínimo de 8 caracteres.
    """

    # ============================================
    # SETUP: Registrar e fazer login
    # ============================================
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

    token = login_response.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ============================================
    # ACT & ASSERT: Testar senha fraca
    # ============================================
    professional_data_weak = {
        "email": "maria@salaoteste.com",
        "name": "Maria Santos",
        "password": "123"  # ← Senha muito curta
    }

    response = client.post("/api/v1/professionals", json=professional_data_weak, headers=headers)
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


# ============================================
# TESTES DE PAGINAÇÃO
# ============================================


def _prof_setup(client):
    """Helper: registra salão, loga, retorna headers."""
    import uuid
    uid = str(uuid.uuid4())[:8]
    email = f"prof-{uid}@test.com"
    phone_digits = str(abs(hash(uid)))[:4].zfill(4)

    reg = client.post("/api/v1/auth/register", json={
        "email": email, "name": "Prof Owner",
        "password": "senha12345678",
        "salon_name": f"Salão Prof {uid}",
        "salon_address": "Rua Prof, 1",
        "salon_phone": f"(41) 95555-{phone_digits}"
    })
    assert reg.status_code == status.HTTP_201_CREATED

    login = client.post("/api/v1/auth/login", json={
        "email": email, "password": "senha12345678"
    })
    token = login.cookies["access_token"]
    return {"headers": {"Authorization": f"Bearer {token}"}}


def test_list_professionals_paginated_response_format(client, test_db):
    """GET /professionals retorna formato paginado { data, metadata }."""
    auth = _prof_setup(client)

    resp = client.get("/api/v1/professionals/", headers=auth["headers"])
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()

    assert "data" in data
    assert "metadata" in data
    meta = data["metadata"]
    assert meta["page"] == 1
    assert meta["page_size"] == 20
    assert "total" in meta
    assert "total_pages" in meta
    # OWNER é criado automaticamente
    assert meta["total"] >= 1


def test_list_professionals_page_size_max_validation(client, test_db):
    """GET /professionals?page_size=101 retorna 422."""
    auth = _prof_setup(client)
    resp = client.get("/api/v1/professionals/?page_size=101", headers=auth["headers"])
    assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_list_professionals_pagination_pages(client, test_db):
    """Paginação funcional: page 1 e page 2 retornam dados diferentes."""
    auth = _prof_setup(client)
    h = auth["headers"]

    # Criar 2 profissionais adicionais (OWNER já existe = 3 total)
    for i in range(2):
        import uuid
        uid = str(uuid.uuid4())[:8]
        client.post("/api/v1/professionals", json={
            "email": f"p-{uid}@test.com",
            "name": f"Prof {i}",
            "password": "senha12345678"
        }, headers=h)

    # Página 1 com page_size=2
    resp1 = client.get("/api/v1/professionals/?page=1&page_size=2", headers=h)
    data1 = resp1.json()
    assert len(data1["data"]) == 2
    assert data1["metadata"]["total"] == 3
    assert data1["metadata"]["total_pages"] == 2

    # Página 2 com page_size=2
    resp2 = client.get("/api/v1/professionals/?page=2&page_size=2", headers=h)
    data2 = resp2.json()
    assert len(data2["data"]) == 1

    # IDs devem ser diferentes
    ids1 = {p["id"] for p in data1["data"]}
    ids2 = {p["id"] for p in data2["data"]}
    assert ids1.isdisjoint(ids2)
