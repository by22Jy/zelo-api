"""
Testes de integração para Rate Limiting.

Verifica:
- Login tier: 5 req/min
- Public tier: 30 req/min
- Headers X-RateLimit-* presentes
- Health checks são isentos
- Formato da resposta 429
"""

from fastapi import status


# ============================================
# TESTE: Login Rate Limit (5/min)
# ============================================

class TestLoginRateLimit:
    """Testa rate limiting no tier de login (5/min)."""

    def test_login_allows_up_to_limit(self, client):
        """5 requests devem passar normalmente."""
        login_data = {
            "email": "nonexistent@test.com",
            "password": "wrongpassword"
        }

        for i in range(5):
            response = client.post("/api/v1/auth/login", json=login_data)
            # 401 é esperado (credenciais inválidas), mas NÃO 429
            assert response.status_code != 429, f"Request {i+1} foi bloqueada inesperadamente"

    def test_login_blocks_after_limit(self, client):
        """A 6a request deve retornar 429."""
        login_data = {
            "email": "nonexistent@test.com",
            "password": "wrongpassword"
        }

        # Fazer 5 requests (dentro do limite)
        for _ in range(5):
            client.post("/api/v1/auth/login", json=login_data)

        # A 6a deve ser bloqueada
        response = client.post("/api/v1/auth/login", json=login_data)
        assert response.status_code == 429

    def test_register_blocks_after_limit(self, client):
        """Register também usa o tier de login (5/min)."""
        # Usar emails diferentes para evitar conflito de unique constraint
        # O que importa é que o rate limit é por IP, não por email
        for i in range(5):
            register_data = {
                "email": f"test{i}@register.com",
                "name": "Test User",
                "password": "senha12345678",
                "salon_name": f"Salão Test {i}",
                "salon_address": "Rua Test, 1",
                "salon_phone": f"(41) 9999{i}-1111"
            }
            response = client.post("/api/v1/auth/register", json=register_data)
            # Qualquer status exceto 429 (pode ser 201, 500, etc)
            assert response.status_code != 429, f"Request {i+1} foi bloqueada inesperadamente"

        # A 6a deve ser bloqueada por rate limit
        register_data = {
            "email": "test99@register.com",
            "name": "Test User",
            "password": "senha12345678",
            "salon_name": "Salão Test 99",
            "salon_address": "Rua Test, 1",
            "salon_phone": "(41) 99999-1111"
        }
        response = client.post("/api/v1/auth/register", json=register_data)
        assert response.status_code == 429


# ============================================
# TESTE: Public Endpoint Rate Limit (30/min)
# ============================================

class TestPublicEndpointRateLimit:
    """Testa rate limiting no tier público (30/min)."""

    def test_public_endpoint_blocks_after_limit(self, client):
        """A 31a request ao endpoint público deve retornar 429."""
        # slug inexistente retorna 404, mas não 429
        for i in range(30):
            response = client.get("/api/v1/public/salon/nonexistent-slug")
            assert response.status_code != 429, f"Request {i+1} foi bloqueada inesperadamente"

        # A 31a deve ser bloqueada
        response = client.get("/api/v1/public/salon/nonexistent-slug")
        assert response.status_code == 429


# ============================================
# TESTE: Rate Limit Headers
# ============================================

class TestRateLimitHeaders:
    """Testa que headers X-RateLimit-* estão presentes nas respostas."""

    def test_rate_limit_headers_present(self, client):
        """Headers X-RateLimit-* devem estar presentes em respostas de endpoints com rate limit."""
        # Usar endpoint de login (não precisa de auth, tem rate limit)
        login_data = {
            "email": "headers@test.com",
            "password": "wrongpassword"
        }
        response = client.post("/api/v1/auth/login", json=login_data)

        headers = response.headers
        assert "x-ratelimit-limit" in headers, "Header X-RateLimit-Limit ausente"
        assert "x-ratelimit-remaining" in headers, "Header X-RateLimit-Remaining ausente"
        assert "x-ratelimit-reset" in headers, "Header X-RateLimit-Reset ausente"

    def test_rate_limit_remaining_decreases(self, client):
        """X-RateLimit-Remaining deve diminuir a cada request."""
        login_data = {
            "email": "remaining@test.com",
            "password": "wrongpassword"
        }

        response1 = client.post("/api/v1/auth/login", json=login_data)
        remaining1 = int(response1.headers["x-ratelimit-remaining"])

        response2 = client.post("/api/v1/auth/login", json=login_data)
        remaining2 = int(response2.headers["x-ratelimit-remaining"])

        assert remaining2 < remaining1, "X-RateLimit-Remaining não diminuiu"


# ============================================
# TESTE: Formato da Resposta 429
# ============================================

class TestRateLimitResponseFormat:
    """Testa formato JSON da resposta 429."""

    def test_429_response_has_correct_format(self, client):
        """Resposta 429 deve seguir formato padrão de erro."""
        login_data = {
            "email": "format@test.com",
            "password": "wrongpassword"
        }

        # Exceder limite
        for _ in range(5):
            client.post("/api/v1/auth/login", json=login_data)

        response = client.post("/api/v1/auth/login", json=login_data)
        assert response.status_code == 429

        data = response.json()
        assert "error" in data
        assert data["error"] == "RateLimitExceeded"
        assert "detail" in data
        assert "status_code" in data
        assert data["status_code"] == 429


# ============================================
# TESTE: Health Checks Isentos
# ============================================

class TestHealthEndpointsExempt:
    """Testa que health checks são isentos de rate limiting."""

    def test_root_health_exempt(self, client):
        """/ deve funcionar sem limites."""
        for _ in range(50):
            response = client.get("/health")
            assert response.status_code == 200

    def test_api_health_exempt(self, client):
        """Health check da API deve funcionar sem limites."""
        for _ in range(50):
            response = client.get("/api/v1/health")
            assert response.status_code == 200

    def test_api_health_detailed_exempt(self, client):
        """Health check detalhado deve funcionar sem limites."""
        for _ in range(50):
            response = client.get("/api/v1/health/detailed")
            assert response.status_code == 200
