"""
Testes de integração para endpoints de autenticação.

Cobre: logout, refresh token, get_me.
"""

import pytest
from fastapi import status


def _register_and_login(client):
    """Helper: registra e faz login, retorna cookies + dados."""
    import uuid
    uid = str(uuid.uuid4())[:8]
    email = f"auth-{uid}@test.com"
    phone_digits = str(abs(hash(uid)))[:4].zfill(4)

    reg = client.post("/api/v1/auth/register", json={
        "email": email,
        "name": "Auth Test User",
        "password": "senha12345678",
        "salon_name": f"Salão Auth {uid}",
        "salon_address": "Rua Auth, 1",
        "salon_phone": f"(41) 98888-{phone_digits}"
    })
    assert reg.status_code == status.HTTP_201_CREATED

    login = client.post("/api/v1/auth/login", json={
        "email": email, "password": "senha12345678"
    })
    assert login.status_code == status.HTTP_200_OK

    token = login.cookies["access_token"]
    refresh = login.cookies.get("refresh_token")
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "access_token": token,
        "refresh_token": refresh,
        "user": reg.json()["user"],
        "email": email,
    }


# ============================================
# GET /auth/me
# ============================================

def test_get_me(client, test_db):
    """GET /auth/me retorna dados do usuário autenticado."""
    auth = _register_and_login(client)
    resp = client.get("/api/v1/auth/me", headers=auth["headers"])
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert "user" in data
    assert data["user"]["email"] == auth["email"]


def test_get_me_without_token(client, test_db):
    """GET /auth/me sem token retorna 401."""
    client.cookies.clear()
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# ============================================
# POST /auth/logout
# ============================================

def test_logout(client, test_db):
    """POST /auth/logout limpa cookies."""
    auth = _register_and_login(client)
    resp = client.post("/api/v1/auth/logout", headers=auth["headers"])
    assert resp.status_code == status.HTTP_200_OK
    assert "Logout" in resp.json()["message"] or "logout" in resp.json()["message"].lower()


def test_logout_without_refresh_token(client, test_db):
    """POST /auth/logout sem refresh token ainda retorna 200."""
    client.cookies.clear()
    resp = client.post("/api/v1/auth/logout")
    assert resp.status_code == status.HTTP_200_OK


# ============================================
# POST /auth/refresh
# ============================================

def test_refresh_token(client, test_db):
    """POST /auth/refresh renova access token."""
    auth = _register_and_login(client)

    # O refresh token é setado como cookie pelo login
    resp = client.post("/api/v1/auth/refresh")
    assert resp.status_code == status.HTTP_200_OK
    assert "user" in resp.json()


def test_refresh_token_missing(client, test_db):
    """POST /auth/refresh sem refresh token retorna 401."""
    client.cookies.clear()
    resp = client.post("/api/v1/auth/refresh")
    assert resp.status_code == status.HTTP_401_UNAUTHORIZED
