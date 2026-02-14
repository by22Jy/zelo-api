"""
Testes de integração para endpoints de Serviços.

Cenário 1.2: Cadastro de Serviços (ROTEIRO_TESTES_V1.md)

Testa o fluxo completo:
- Criar salão (via registro)
- Login como OWNER
- Criar serviço
- Validações de negócio
"""

from fastapi import status
from decimal import Decimal
from app.core.logging_config import get_logger

logger = get_logger(__name__)


# ============================================
# CENÁRIO 1.2: CADASTRO DE SERVIÇOS
# ============================================

def test_create_service(client, test_db):
    """
    Testa cadastro de novo serviço.

    Fluxo:
    1. Registrar salão + professional OWNER
    2. Fazer login
    3. POST /api/v1/services
    4. Verificar resposta 201 Created
    5. Verificar dados retornados
    6. Verificar se salvou no banco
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
    # ARRANGE - Preparar dados do serviço
    # ============================================
    service_data = {
        "name": "Corte Masculino",
        "description": "Corte tradicional com máquina e tesoura",
        "price": "30.00",
        "duration_minutes": 30
    }

    # ============================================
    # ACT - Fazer requisição
    # ============================================

    # 🔍 DEBUG: Ver URL completa
    logger.debug("\n🔍 Fazendo POST para: /api/v1/services")
    logger.debug(f"🔍 Dados enviados: {service_data}")

    response = client.post(
        "/api/v1/services",
        json=service_data,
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
    assert "name" in response_data
    assert "description" in response_data
    assert "price" in response_data
    assert "duration_minutes" in response_data
    assert "is_active" in response_data
    assert "salon_id" in response_data
    assert "created_at" in response_data
    assert "updated_at" in response_data

    # 3. Dados devem corresponder ao enviado
    assert response_data["name"] == service_data["name"]
    assert response_data["description"] == service_data["description"]
    assert Decimal(response_data["price"]) == Decimal(service_data["price"])
    assert response_data["duration_minutes"] == service_data["duration_minutes"]
    assert response_data["is_active"] is True
    assert response_data["salon_id"] == salon_id

    # 4. ID deve ser número positivo
    assert response_data["id"] > 0

    # ============================================
    # VERIFICAR NO BANCO DE DADOS
    # ============================================

    from app.models import Service

    # Verificar se serviço foi criado
    service = test_db.query(Service).filter(
        Service.id == response_data["id"]
    ).first()

    assert service is not None
    assert service.name == service_data["name"]
    assert service.description == service_data["description"]
    assert service.price == Decimal(service_data["price"])
    assert service.duration_minutes == service_data["duration_minutes"]
    assert service.is_active is True
    assert service.salon_id == salon_id


def test_create_duplicate_service_name(client, test_db):
    """
    Testa que não permite criar serviço com nome duplicado no mesmo salão.

    Fluxo:
    1. Criar primeiro serviço
    2. Tentar criar segundo com mesmo nome
    3. Deve retornar erro 400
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
    # ARRANGE - Criar primeiro serviço
    # ============================================
    first_service = {
        "name": "Corte Masculino",
        "description": "Corte tradicional",
        "price": "30.00",
        "duration_minutes": 30
    }

    response1 = client.post("/api/v1/services", json=first_service, headers=headers)
    assert response1.status_code == status.HTTP_201_CREATED

    # ============================================
    # ACT - Tentar criar serviço com nome duplicado
    # ============================================
    duplicate_service = {
        "name": "Corte Masculino",  # ← MESMO NOME!
        "description": "Descrição diferente",
        "price": "40.00",
        "duration_minutes": 45
    }

    response2 = client.post("/api/v1/services", json=duplicate_service, headers=headers)

    # ============================================
    # ASSERT - Deve retornar erro
    # ============================================
    assert response2.status_code == status.HTTP_400_BAD_REQUEST

    response_data = response2.json()
    assert "detail" in response_data
    # Verificar se mensagem menciona serviço ou nome
    detail_lower = response_data["detail"].lower()
    assert "serviço" in detail_lower or "service" in detail_lower or "nome" in detail_lower or "name" in detail_lower


def test_create_service_with_invalid_price(client, test_db):
    """
    Testa validação de preço inválido.

    O sistema exige preço positivo e com no máximo 2 casas decimais.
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
    # ACT & ASSERT: Testar preço negativo
    # ============================================
    service_data_negative = {
        "name": "Corte Masculino",
        "description": "Corte tradicional",
        "price": "-10.00",  # ← Preço negativo
        "duration_minutes": 30
    }

    response_negative = client.post("/api/v1/services", json=service_data_negative, headers=headers)
    assert response_negative.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    # ============================================
    # ACT & ASSERT: Testar preço zero
    # ============================================
    service_data_zero = {
        "name": "Corte Masculino",
        "description": "Corte tradicional",
        "price": "0",  # ← Preço zero
        "duration_minutes": 30
    }

    response_zero = client.post("/api/v1/services", json=service_data_zero, headers=headers)
    assert response_zero.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    # ============================================
    # ACT & ASSERT: Testar preço com 3 casas decimais
    # ============================================
    service_data_decimals = {
        "name": "Corte Masculino",
        "description": "Corte tradicional",
        "price": "30.555",  # ← 3 casas decimais
        "duration_minutes": 30
    }

    response_decimals = client.post("/api/v1/services", json=service_data_decimals, headers=headers)
    assert response_decimals.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_create_service_without_authentication(client, test_db):
    """
    Testa que não é possível criar serviço sem autenticação.

    Endpoint protegido deve retornar 401 Unauthorized.
    """

    # ============================================
    # ARRANGE - Dados do serviço
    # ============================================
    service_data = {
        "name": "Corte Masculino",
        "description": "Corte tradicional",
        "price": "30.00",
        "duration_minutes": 30
    }

    # ============================================
    # ACT - Tentar criar sem token
    # ============================================
    response = client.post("/api/v1/services", json=service_data)

    # ============================================
    # ASSERT - Deve retornar não autorizado
    # ============================================
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_create_service_with_different_salons(client, test_db):
    """
    Testa que dois salões podem ter serviços com o mesmo nome.

    A validação de nome duplicado é por salão, não global.

    Fluxo:
    1. Criar Salão A e serviço "Corte Masculino"
    2. Criar Salão B e serviço "Corte Masculino"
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
    # ACT: Criar mesmo serviço em ambos os salões
    # ============================================
    service_data = {
        "name": "Corte Masculino",
        "description": "Corte tradicional",
        "price": "30.00",
        "duration_minutes": 30
    }

    # Criar no Salão A
    response_a = client.post("/api/v1/services", json=service_data, headers=headers_a)

    # Criar no Salão B (mesmo nome!)
    response_b = client.post("/api/v1/services", json=service_data, headers=headers_b)

    # ============================================
    # ASSERT: Ambos devem ser criados com sucesso
    # ============================================
    assert response_a.status_code == status.HTTP_201_CREATED
    assert response_b.status_code == status.HTTP_201_CREATED

    # Verificar que pertencem a salões diferentes
    service_a_data = response_a.json()
    service_b_data = response_b.json()

    assert service_a_data["salon_id"] == salon_a_id
    assert service_b_data["salon_id"] == salon_b_id
    assert service_a_data["id"] != service_b_data["id"]  # IDs diferentes
    assert service_a_data["name"] == service_b_data["name"]  # Mesmo nome

    # ============================================
    # VERIFICAR NO BANCO: Dois serviços distintos
    # ============================================
    from app.models import Service

    services = test_db.query(Service).filter(
        Service.name == "Corte Masculino"
    ).all()

    assert len(services) == 2  # Dois serviços com mesmo nome

    salon_ids = [s.salon_id for s in services]
    assert salon_a_id in salon_ids
    assert salon_b_id in salon_ids


# ============================================
# GRUPO ADICIONAL: LIST, GET, DEACTIVATE, ASSIGN
# ============================================

def _svc_setup(client):
    """Helper: registra, loga, retorna headers + ids."""
    import uuid
    uid = str(uuid.uuid4())[:8]
    email = f"svc-{uid}@test.com"
    phone_digits = str(abs(hash(uid)))[:4].zfill(4)

    reg = client.post("/api/v1/auth/register", json={
        "email": email, "name": "Svc Owner",
        "password": "senha12345678",
        "salon_name": f"Salão Svc {uid}",
        "salon_address": "Rua Svc, 1",
        "salon_phone": f"(41) 95555-{phone_digits}"
    })
    assert reg.status_code == status.HTTP_201_CREATED

    login = client.post("/api/v1/auth/login", json={
        "email": email, "password": "senha12345678"
    })
    token = login.cookies["access_token"]
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "salon_id": reg.json()["user"]["salon_id"],
        "professional_id": reg.json()["user"]["id"],
    }


def test_list_services(client, test_db):
    """GET /services lista serviços do salão com paginação."""
    auth = _svc_setup(client)
    h = auth["headers"]

    # Criar serviço
    client.post("/api/v1/services", json={
        "name": "Corte List", "description": "Desc", "price": "30.00", "duration_minutes": 30
    }, headers=h)

    resp = client.get("/api/v1/services/", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert "data" in data
    assert "metadata" in data
    assert len(data["data"]) >= 1


def test_get_service_by_id(client, test_db):
    """GET /services/{id} retorna dados do serviço."""
    auth = _svc_setup(client)
    h = auth["headers"]

    r = client.post("/api/v1/services", json={
        "name": "Corte Get", "description": "Desc", "price": "30.00", "duration_minutes": 30
    }, headers=h)
    svc_id = r.json()["id"]

    resp = client.get(f"/api/v1/services/{svc_id}", headers=h)
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["id"] == svc_id


def test_deactivate_service(client, test_db):
    """POST /services/{id}/deactivate desativa serviço."""
    auth = _svc_setup(client)
    h = auth["headers"]

    r = client.post("/api/v1/services", json={
        "name": "Corte Deact", "description": "Desc", "price": "30.00", "duration_minutes": 30
    }, headers=h)
    svc_id = r.json()["id"]

    resp = client.post(f"/api/v1/services/{svc_id}/deactivate", headers=h)
    assert resp.status_code == status.HTTP_204_NO_CONTENT


def test_assign_service_to_professional(client, test_db):
    """POST /services/assign-to-professional/{id} atribui serviços."""
    auth = _svc_setup(client)
    h = auth["headers"]

    r = client.post("/api/v1/services", json={
        "name": "Corte Assign", "description": "Desc", "price": "30.00", "duration_minutes": 30
    }, headers=h)
    svc_id = r.json()["id"]

    resp = client.post(
        f"/api/v1/services/assign-to-professional/{auth['professional_id']}",
        json={"service_ids": [svc_id]},
        headers=h
    )
    assert resp.status_code == status.HTTP_200_OK
    assert len(resp.json()) >= 1


# ============================================
# TESTES DE PAGINAÇÃO
# ============================================


def test_list_services_paginated_response_format(client, test_db):
    """GET /services retorna formato paginado { data, metadata }."""
    auth = _svc_setup(client)

    resp = client.get("/api/v1/services/", headers=auth["headers"])
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()

    assert "data" in data
    assert "metadata" in data
    meta = data["metadata"]
    assert meta["page"] == 1
    assert meta["page_size"] == 20
    assert "total" in meta
    assert "total_pages" in meta


def test_list_services_page_size_max_validation(client, test_db):
    """GET /services?page_size=101 retorna 422."""
    auth = _svc_setup(client)
    resp = client.get("/api/v1/services/?page_size=101", headers=auth["headers"])
    assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_list_services_pagination_pages(client, test_db):
    """Paginação funcional: page 1 e page 2 retornam dados diferentes."""
    auth = _svc_setup(client)
    h = auth["headers"]

    # Criar 3 serviços
    for i in range(3):
        client.post("/api/v1/services", json={
            "name": f"Serviço Pag {i}",
            "description": "Desc",
            "price": "30.00",
            "duration_minutes": 30
        }, headers=h)

    # Página 1 com page_size=2
    resp1 = client.get("/api/v1/services/?page=1&page_size=2", headers=h)
    data1 = resp1.json()
    assert len(data1["data"]) == 2
    assert data1["metadata"]["total"] == 3
    assert data1["metadata"]["total_pages"] == 2

    # Página 2 com page_size=2
    resp2 = client.get("/api/v1/services/?page=2&page_size=2", headers=h)
    data2 = resp2.json()
    assert len(data2["data"]) == 1

    # IDs devem ser diferentes
    ids1 = {s["id"] for s in data1["data"]}
    ids2 = {s["id"] for s in data2["data"]}
    assert ids1.isdisjoint(ids2)
