"""
Testes de integração para Multi-Salão de Profissionais.

Cenário 1.4: Associação de profissionais a mais de um salão (ROTEIRO_TESTES_V1.md)

Testa:
- Criação de múltiplos vínculos (mesmo email, salões diferentes)
- Isolamento de dados por salão (multi-tenancy)
- Roles e status independentes por vínculo
- Login e autenticação multi-salão
- Segurança e permissões
"""

from fastapi import status
from app.core.logging_config import get_logger

logger = get_logger(__name__)


# ============================================
# HELPER FUNCTIONS
# ============================================

def create_salon_and_login(client, owner_email, owner_name, salon_name, salon_address, salon_phone):
    """
    Helper para criar salão e retornar token + IDs.

    Returns:
        dict com: token, salon_id, owner_id
    """
    register_data = {
        "email": owner_email,
        "name": owner_name,
        "password": "senha12345678",
        "salon_name": salon_name,
        "salon_address": salon_address,
        "salon_phone": salon_phone
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED

    login_response = client.post("/api/v1/auth/login", json={
        "email": owner_email,
        "password": "senha12345678"
    })
    assert login_response.status_code == status.HTTP_200_OK

    register_json = register_response.json()

    return {
        "token": login_response.cookies["access_token"],
        "salon_id": register_json["user"]["salon_id"],
        "owner_id": register_json["user"]["id"]
    }


# ============================================
# CENÁRIO 1.4: PROFISSIONAIS EM MÚLTIPLOS SALÕES
# ============================================

def test_professional_can_work_in_multiple_salons(client, test_db):
    """
    TESTE PRINCIPAL DO CENÁRIO 1.4

    Testa que um profissional pode trabalhar em múltiplos salões.

    Fluxo:
    1. Cadastrar dois salões (A e B)
    2. OWNER do Salão A cria profissional "maria@email.com"
    3. OWNER do Salão B cria profissional "maria@email.com" (mesmo email)
    4. Verificar que existem 2 vínculos distintos no banco
    5. Verificar que cada vínculo tem salon_id e id diferentes
    """

    # ============================================
    # SETUP: Criar Salão A
    # ============================================
    salon_a = create_salon_and_login(
        client,
        owner_email="donoa@salaoa.com",
        owner_name="Dono A",
        salon_name="Salão A",
        salon_address="Rua A, 123",
        salon_phone="(41) 99999-1111"
    )

    headers_a = {"Authorization": f"Bearer {salon_a['token']}"}

    # ============================================
    # SETUP: Criar Salão B
    # ============================================
    salon_b = create_salon_and_login(
        client,
        owner_email="donob@salaob.com",
        owner_name="Dono B",
        salon_name="Salão B",
        salon_address="Rua B, 456",
        salon_phone="(41) 99999-2222"
    )

    headers_b = {"Authorization": f"Bearer {salon_b['token']}"}

    # ============================================
    # ARRANGE - Dados do profissional (mesmo email)
    # ============================================
    professional_data = {
        "email": "maria@trabalhadora.com",
        "name": "Maria Santos",
        "password": "senha12345678"
    }

    # ============================================
    # ACT - Criar profissional em ambos os salões
    # ============================================

    # 🔍 DEBUG
    logger.debug("\n🔍 Criando profissional no Salão A")
    response_a = client.post("/api/v1/professionals", json=professional_data, headers=headers_a)
    logger.debug(f"🔍 Salão A - Status: {response_a.status_code}")

    logger.debug("🔍 Criando MESMO profissional no Salão B")
    response_b = client.post("/api/v1/professionals", json=professional_data, headers=headers_b)
    logger.debug(f"🔍 Salão B - Status: {response_b.status_code}")

    # ============================================
    # ASSERT - Ambos devem ser criados com sucesso
    # ============================================
    assert response_a.status_code == status.HTTP_201_CREATED
    assert response_b.status_code == status.HTTP_201_CREATED

    prof_a_data = response_a.json()
    prof_b_data = response_b.json()

    # Verificar que são registros DIFERENTES
    assert prof_a_data["id"] != prof_b_data["id"]  # IDs diferentes
    assert prof_a_data["salon_id"] == salon_a["salon_id"]
    assert prof_b_data["salon_id"] == salon_b["salon_id"]

    # Mas com mesmo email
    assert prof_a_data["email"] == prof_b_data["email"]
    assert prof_a_data["email"] == "maria@trabalhadora.com"

    # ============================================
    # VERIFICAR NO BANCO - Dois vínculos distintos
    # ============================================
    from app.models import Professional

    all_links = test_db.query(Professional).filter(
        Professional.email == "maria@trabalhadora.com"
    ).all()

    assert len(all_links) == 2  # ✅ 2 vínculos com mesmo email

    # Verificar que pertencem a salões diferentes
    salon_ids = {link.salon_id for link in all_links}
    assert salon_a["salon_id"] in salon_ids
    assert salon_b["salon_id"] in salon_ids

    # Verificar que têm IDs únicos
    link_ids = {link.id for link in all_links}
    assert len(link_ids) == 2  # IDs únicos

    logger.info("✅ Profissional pode trabalhar em múltiplos salões!")


def test_professional_login_shows_multiple_salons(client, test_db):
    """
    Testa que login de profissional com múltiplos vínculos retorna opções.

    Fluxo:
    1. Criar profissional em 2 salões
    2. Fazer login
    3. Verificar resposta (deve incluir informação dos salões)
    """

    # ============================================
    # SETUP: Criar 2 salões e profissional em ambos
    # ============================================
    salon_a = create_salon_and_login(
        client, "donoa@salaoa.com", "Dono A", "Salão A", "Rua A, 123", "(41) 99999-1111"
    )
    salon_b = create_salon_and_login(
        client, "donob@salaob.com", "Dono B", "Salão B", "Rua B, 456", "(41) 99999-2222"
    )

    professional_data = {
        "email": "maria@trabalhadora.com",
        "name": "Maria Santos",
        "password": "senha_maria_123"
    }

    # Criar nos dois salões
    client.post("/api/v1/professionals", json=professional_data, headers={"Authorization": f"Bearer {salon_a['token']}"})
    client.post("/api/v1/professionals", json=professional_data, headers={"Authorization": f"Bearer {salon_b['token']}"})

    # ============================================
    # ACT - Fazer login (sem especificar salão)
    # ============================================
    login_response = client.post("/api/v1/auth/login", json={
        "email": "maria@trabalhadora.com",
        "password": "senha_maria_123"
    })

    # ============================================
    # ASSERT - Login deve retornar lista de salões
    # ============================================

    # 🔍 DEBUG
    logger.debug(f"\n🔍 Login response status: {login_response.status_code}")
    logger.debug(f"🔍 Login response: {login_response.json()}")

    assert login_response.status_code == status.HTTP_200_OK

    login_data = login_response.json()

    # Quando profissional tem múltiplos vínculos, API retorna lista de salões
    assert "multiple_salons" in login_data
    assert login_data["multiple_salons"] is True
    assert "salons" in login_data

    salons_list = login_data["salons"]
    assert len(salons_list) == 2  # 2 salões disponíveis

    # Verificar que ambos os salões estão na lista
    salon_ids_in_response = {s["salon_id"] for s in salons_list}
    assert salon_a["salon_id"] in salon_ids_in_response
    assert salon_b["salon_id"] in salon_ids_in_response

    logger.info("✅ Login multi-salão retorna lista de opções!")


def test_professional_can_have_different_roles_in_different_salons(client, test_db):
    """
    Testa que profissional pode ter roles diferentes em cada salão.

    Fluxo:
    1. Criar profissional como ADMIN no Salão A
    2. Criar mesmo profissional como PROFESSIONAL no Salão B
    3. Verificar que roles são independentes
    """

    # ============================================
    # SETUP: Criar 2 salões
    # ============================================
    salon_a = create_salon_and_login(
        client, "donoa@salaoa.com", "Dono A", "Salão A", "Rua A, 123", "(41) 99999-1111"
    )
    salon_b = create_salon_and_login(
        client, "donob@salaob.com", "Dono B", "Salão B", "Rua B, 456", "(41) 99999-2222"
    )

    # ============================================
    # ACT - Criar profissional com roles diferentes
    # ============================================

    # No Salão A: ADMIN
    prof_admin = {
        "email": "joao@profissional.com",
        "name": "João Silva",
        "password": "senha12345678",
        "role": "ADMIN"
    }

    response_a = client.post(
        "/api/v1/professionals",
        json=prof_admin,
        headers={"Authorization": f"Bearer {salon_a['token']}"}
    )

    # No Salão B: PROFESSIONAL (padrão)
    prof_regular = {
        "email": "joao@profissional.com",  # ← MESMO EMAIL
        "name": "João Silva",
        "password": "senha12345678"
        # role omitido = PROFESSIONAL (padrão)
    }

    response_b = client.post(
        "/api/v1/professionals",
        json=prof_regular,
        headers={"Authorization": f"Bearer {salon_b['token']}"}
    )

    # ============================================
    # ASSERT - Roles devem ser independentes
    # ============================================
    assert response_a.status_code == status.HTTP_201_CREATED
    assert response_b.status_code == status.HTTP_201_CREATED

    prof_a_data = response_a.json()
    prof_b_data = response_b.json()

    assert prof_a_data["role"] == "ADMIN"
    assert prof_b_data["role"] == "PROFESSIONAL"

    # Mesmo email, roles diferentes
    assert prof_a_data["email"] == prof_b_data["email"]

    # ============================================
    # VERIFICAR NO BANCO
    # ============================================
    from app.models import Professional

    links = test_db.query(Professional).filter(
        Professional.email == "joao@profissional.com"
    ).all()

    assert len(links) == 2

    roles = {link.role.value for link in links}
    assert "ADMIN" in roles
    assert "PROFESSIONAL" in roles

    logger.info("✅ Roles são independentes por salão!")


def test_professional_can_be_active_in_one_salon_and_inactive_in_another(client, test_db):
    """
    Testa que profissional pode estar ativo em um salão e inativo em outro.

    Fluxo:
    1. Criar profissional em 2 salões (ambos ativos)
    2. Desativar no Salão A
    3. Verificar que continua ativo no Salão B
    """

    # ============================================
    # SETUP: Criar 2 salões e profissional
    # ============================================
    salon_a = create_salon_and_login(
        client, "donoa@salaoa.com", "Dono A", "Salão A", "Rua A, 123", "(41) 99999-1111"
    )
    salon_b = create_salon_and_login(
        client, "donob@salaob.com", "Dono B", "Salão B", "Rua B, 456", "(41) 99999-2222"
    )

    professional_data = {
        "email": "carlos@profissional.com",
        "name": "Carlos Santos",
        "password": "senha12345678"
    }

    # Criar nos dois salões
    resp_a = client.post("/api/v1/professionals", json=professional_data, headers={"Authorization": f"Bearer {salon_a['token']}"})
    resp_b = client.post("/api/v1/professionals", json=professional_data, headers={"Authorization": f"Bearer {salon_b['token']}"})

    prof_a_id = resp_a.json()["id"]
    prof_b_id = resp_b.json()["id"]

    # ============================================
    # ACT - Desativar no Salão A
    # ============================================
    deactivate_response = client.post(
        f"/api/v1/professionals/{prof_a_id}/deactivate",
        headers={"Authorization": f"Bearer {salon_a['token']}"}
    )

    assert deactivate_response.status_code == status.HTTP_204_NO_CONTENT

    # ============================================
    # ASSERT - Status independentes
    # ============================================
    from app.models import Professional

    prof_a = test_db.query(Professional).filter(Professional.id == prof_a_id).first()
    prof_b = test_db.query(Professional).filter(Professional.id == prof_b_id).first()

    assert prof_a.is_active is False  # ❌ Inativo no Salão A
    assert prof_b.is_active is True   # ✅ Ativo no Salão B

    logger.info("✅ Status is_active é independente por salão!")


def test_list_professionals_shows_only_current_salon(client, test_db):
    """
    Testa isolamento: listar profissionais mostra apenas do salão atual.

    Fluxo:
    1. Criar profissional em 2 salões
    2. OWNER do Salão A lista profissionais
    3. OWNER do Salão B lista profissionais
    4. Verificar que cada um vê apenas seus profissionais
    """

    # ============================================
    # SETUP: Criar 2 salões
    # ============================================
    salon_a = create_salon_and_login(
        client, "donoa@salaoa.com", "Dono A", "Salão A", "Rua A, 123", "(41) 99999-1111"
    )
    salon_b = create_salon_and_login(
        client, "donob@salaob.com", "Dono B", "Salão B", "Rua B, 456", "(41) 99999-2222"
    )

    # ============================================
    # ARRANGE - Criar profissional que trabalha em ambos
    # ============================================
    shared_professional = {
        "email": "ana@profissional.com",
        "name": "Ana Lima",
        "password": "senha12345678"
    }

    client.post("/api/v1/professionals", json=shared_professional, headers={"Authorization": f"Bearer {salon_a['token']}"})
    client.post("/api/v1/professionals", json=shared_professional, headers={"Authorization": f"Bearer {salon_b['token']}"})

    # Criar profissional exclusivo do Salão A
    exclusive_a = {
        "email": "exclusivoa@salaoa.com",
        "name": "Exclusivo A",
        "password": "senha12345678"
    }
    client.post("/api/v1/professionals", json=exclusive_a, headers={"Authorization": f"Bearer {salon_a['token']}"})

    # Criar profissional exclusivo do Salão B
    exclusive_b = {
        "email": "exclusivob@salaob.com",
        "name": "Exclusivo B",
        "password": "senha12345678"
    }
    client.post("/api/v1/professionals", json=exclusive_b, headers={"Authorization": f"Bearer {salon_b['token']}"})

    # ============================================
    # ACT - Listar profissionais de cada salão
    # ============================================
    list_a = client.get("/api/v1/professionals", headers={"Authorization": f"Bearer {salon_a['token']}"})
    list_b = client.get("/api/v1/professionals", headers={"Authorization": f"Bearer {salon_b['token']}"})

    # ============================================
    # ASSERT - Isolamento de dados
    # ============================================
    assert list_a.status_code == status.HTTP_200_OK
    assert list_b.status_code == status.HTTP_200_OK

    professionals_a = list_a.json()["data"]
    professionals_b = list_b.json()["data"]

    # Salão A deve ter: OWNER A + Ana + Exclusivo A = 3
    emails_a = {p["email"] for p in professionals_a}
    assert "donoa@salaoa.com" in emails_a  # OWNER
    assert "ana@profissional.com" in emails_a  # Compartilhado
    assert "exclusivoa@salaoa.com" in emails_a  # Exclusivo A
    assert "exclusivob@salaob.com" not in emails_a  # ❌ NÃO deve aparecer

    # Salão B deve ter: OWNER B + Ana + Exclusivo B = 3
    emails_b = {p["email"] for p in professionals_b}
    assert "donob@salaob.com" in emails_b  # OWNER
    assert "ana@profissional.com" in emails_b  # Compartilhado
    assert "exclusivob@salaob.com" in emails_b  # Exclusivo B
    assert "exclusivoa@salaoa.com" not in emails_b  # ❌ NÃO deve aparecer

    logger.info("✅ Isolamento de listagem funcionando!")


def test_professional_cannot_access_data_from_different_salon(client, test_db):
    """
    TESTE DE SEGURANÇA: Token de um salão não acessa dados de outro salão.

    Fluxo:
    1. Criar profissional compartilhado em Salão A e B
    2. Criar profissional exclusivo do Salão B
    3. Usar token do Salão A para listar profissionais
    4. Verificar que NÃO vê profissional exclusivo do Salão B
    """

    # ============================================
    # SETUP: Criar 2 salões
    # ============================================
    salon_a = create_salon_and_login(
        client, "donoa@salaoa.com", "Dono A", "Salão A", "Rua A, 123", "(41) 99999-1111"
    )
    salon_b = create_salon_and_login(
        client, "donob@salaob.com", "Dono B", "Salão B", "Rua B, 456", "(41) 99999-2222"
    )

    # ============================================
    # ARRANGE - Criar profissional compartilhado
    # ============================================
    shared_professional = {
        "email": "pedro@profissional.com",
        "name": "Pedro Santos",
        "password": "senha_pedro_123"
    }

    client.post("/api/v1/professionals", json=shared_professional, headers={"Authorization": f"Bearer {salon_a['token']}"})
    client.post("/api/v1/professionals", json=shared_professional, headers={"Authorization": f"Bearer {salon_b['token']}"})

    # Criar profissional EXCLUSIVO do Salão B
    exclusive_b = {
        "email": "exclusive@salaob.com",
        "name": "Exclusivo B",
        "password": "senha12345678"
    }
    client.post("/api/v1/professionals", json=exclusive_b, headers={"Authorization": f"Bearer {salon_b['token']}"})

    # ============================================
    # ACT - Usar token do Salão A para listar profissionais
    # ============================================
    professionals_a = client.get(
        "/api/v1/professionals",
        headers={"Authorization": f"Bearer {salon_a['token']}"}
    )

    # 🔍 DEBUG
    logger.debug(f"\n🔍 Profissionais do Salão A: {[p['email'] for p in professionals_a.json()['data']]}")

    # ============================================
    # ASSERT - Isolamento multi-tenant
    # ============================================
    assert professionals_a.status_code == status.HTTP_200_OK

    professionals_a_list = professionals_a.json()["data"]
    emails_a = {p["email"] for p in professionals_a_list}

    # Deve ver: OWNER A + Pedro (compartilhado)
    assert "donoa@salaoa.com" in emails_a
    assert "pedro@profissional.com" in emails_a

    # NÃO deve ver: profissional exclusivo do Salão B
    assert "exclusive@salaob.com" not in emails_a

    # ============================================
    # ACT - Usar token do Salão B para listar profissionais
    # ============================================
    professionals_b = client.get(
        "/api/v1/professionals",
        headers={"Authorization": f"Bearer {salon_b['token']}"}
    )

    logger.debug(f"🔍 Profissionais do Salão B: {[p['email'] for p in professionals_b.json()['data']]}")

    assert professionals_b.status_code == status.HTTP_200_OK

    professionals_b_list = professionals_b.json()["data"]
    emails_b = {p["email"] for p in professionals_b_list}

    # Deve ver: OWNER B + Pedro (compartilhado) + Exclusivo B
    assert "donob@salaob.com" in emails_b
    assert "pedro@profissional.com" in emails_b
    assert "exclusive@salaob.com" in emails_b

    # NÃO deve ver: OWNER A
    assert "donoa@salaoa.com" not in emails_b

    logger.info("✅ Segurança multi-tenant funcionando!")


def test_professional_updates_are_salon_specific(client, test_db):
    """
    Testa que updates em um vínculo não afetam outros vínculos.

    Fluxo:
    1. Criar profissional em 2 salões
    2. Atualizar nome no vínculo do Salão A
    3. Verificar que vínculo do Salão B não foi alterado
    """

    # ============================================
    # SETUP: Criar 2 salões e profissional
    # ============================================
    salon_a = create_salon_and_login(
        client, "donoa@salaoa.com", "Dono A", "Salão A", "Rua A, 123", "(41) 99999-1111"
    )
    salon_b = create_salon_and_login(
        client, "donob@salaob.com", "Dono B", "Salão B", "Rua B, 456", "(41) 99999-2222"
    )

    professional_data = {
        "email": "lucia@profissional.com",
        "name": "Lucia Ferreira",
        "password": "senha12345678"
    }

    resp_a = client.post("/api/v1/professionals", json=professional_data, headers={"Authorization": f"Bearer {salon_a['token']}"})
    resp_b = client.post("/api/v1/professionals", json=professional_data, headers={"Authorization": f"Bearer {salon_b['token']}"})

    prof_a_id = resp_a.json()["id"]
    prof_b_id = resp_b.json()["id"]

    # ============================================
    # ACT - Atualizar nome APENAS no Salão A
    # ============================================
    update_data = {
        "name": "Lucia Ferreira Silva"  # ← Nome atualizado
    }

    update_response = client.put(
        f"/api/v1/professionals/{prof_a_id}",
        json=update_data,
        headers={"Authorization": f"Bearer {salon_a['token']}"}
    )

    assert update_response.status_code == status.HTTP_200_OK

    # ============================================
    # ASSERT - Update afeta apenas vínculo do Salão A
    # ============================================
    from app.models import Professional

    prof_a = test_db.query(Professional).filter(Professional.id == prof_a_id).first()
    prof_b = test_db.query(Professional).filter(Professional.id == prof_b_id).first()

    assert prof_a.name == "Lucia Ferreira Silva"  # ✅ Atualizado
    assert prof_b.name == "Lucia Ferreira"        # ✅ Nome original preservado

    # Mesmo email, nomes diferentes
    assert prof_a.email == prof_b.email

    logger.info("✅ Updates são específicos por vínculo!")
