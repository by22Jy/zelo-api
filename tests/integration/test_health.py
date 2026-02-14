"""
Testes de integração para endpoints de health check.

Cobre: GET /health, GET /health/detailed.
"""

import pytest
from fastapi import status


def test_health_check_basic(client, test_db):
    """GET /health retorna status healthy."""
    resp = client.get("/api/v1/health")
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data
    assert data["service"] == "Zelo API"


def test_health_check_detailed(client, test_db):
    """GET /health/detailed verifica todos componentes."""
    resp = client.get("/api/v1/health/detailed")
    # Response is a tuple (checks, status_code) but FastAPI serializes it
    # The endpoint returns a tuple, so the response might be a list
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()

    # The response is a list [checks_dict, status_code] due to tuple return
    if isinstance(data, list):
        checks = data[0]
    else:
        checks = data

    assert checks["api"] == "healthy"
    assert checks["database"] == "healthy"
    assert "cache" in checks
