"""
Testes unitários para app/core/error_handlers.py.

Cobre: integrity_error_handler, operational_error_handler, generic_exception_handler.
"""

import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch
from sqlalchemy.exc import IntegrityError, OperationalError

from app.core.error_handlers import (
    integrity_error_handler,
    operational_error_handler,
    generic_exception_handler,
    salon_api_exception_handler,
    validation_exception_handler,
)
from app.core.exceptions import SalonAPIException


def _make_request(path="/test"):
    request = MagicMock()
    request.url.path = path
    request.method = "POST"
    request.state = MagicMock(spec=[])  # No view_rate_limit attr
    return request


# ============================================
# integrity_error_handler
# ============================================

class TestIntegrityErrorHandler:

    def test_unique_phone_constraint(self):
        request = _make_request()
        orig = Exception("UNIQUE CONSTRAINT violated: phone already exists")
        exc = IntegrityError(statement="INSERT", params={}, orig=orig)

        result = asyncio.get_event_loop().run_until_complete(
            integrity_error_handler(request, exc)
        )
        assert result.status_code == 409
        body = result.body.decode()
        assert "telefone" in body.lower()

    def test_unique_email_constraint(self):
        request = _make_request()
        orig = Exception("unique constraint on email duplicate key")
        exc = IntegrityError(statement="INSERT", params={}, orig=orig)

        result = asyncio.get_event_loop().run_until_complete(
            integrity_error_handler(request, exc)
        )
        assert result.status_code == 409
        body = result.body.decode()
        assert "email" in body.lower()

    def test_unique_slug_constraint(self):
        request = _make_request()
        orig = Exception("UNIQUE CONSTRAINT on slug duplicate value")
        exc = IntegrityError(statement="INSERT", params={}, orig=orig)

        result = asyncio.get_event_loop().run_until_complete(
            integrity_error_handler(request, exc)
        )
        assert result.status_code == 409
        body = result.body.decode()
        assert "identificador" in body.lower()

    def test_generic_unique_constraint(self):
        request = _make_request()
        orig = Exception("unique constraint violated on some_field")
        exc = IntegrityError(statement="INSERT", params={}, orig=orig)

        result = asyncio.get_event_loop().run_until_complete(
            integrity_error_handler(request, exc)
        )
        assert result.status_code == 409
        body = result.body.decode()
        assert "duplicado" in body.lower()

    def test_foreign_key_violation(self):
        request = _make_request()
        orig = Exception("FOREIGN KEY constraint failed")
        exc = IntegrityError(statement="INSERT", params={}, orig=orig)

        result = asyncio.get_event_loop().run_until_complete(
            integrity_error_handler(request, exc)
        )
        assert result.status_code == 409
        body = result.body.decode()
        assert "referência" in body.lower() or "ids" in body.lower()

    def test_other_integrity_error(self):
        request = _make_request()
        orig = Exception("some other integrity error")
        exc = IntegrityError(statement="INSERT", params={}, orig=orig)

        result = asyncio.get_event_loop().run_until_complete(
            integrity_error_handler(request, exc)
        )
        assert result.status_code == 409


# ============================================
# operational_error_handler
# ============================================

class TestOperationalErrorHandler:

    def test_returns_503(self):
        request = _make_request()
        orig = Exception("connection refused")
        exc = OperationalError(statement="SELECT 1", params={}, orig=orig)

        result = asyncio.get_event_loop().run_until_complete(
            operational_error_handler(request, exc)
        )
        assert result.status_code == 503
        body = result.body.decode()
        assert "banco de dados" in body.lower() or "database" in body.lower()


# ============================================
# generic_exception_handler
# ============================================

class TestGenericExceptionHandler:

    def test_returns_500(self):
        request = _make_request()
        exc = RuntimeError("unexpected error")

        result = asyncio.get_event_loop().run_until_complete(
            generic_exception_handler(request, exc)
        )
        assert result.status_code == 500
        body = result.body.decode()
        assert "interno" in body.lower() or "internal" in body.lower()


# ============================================
# salon_api_exception_handler
# ============================================

class TestSalonApiExceptionHandler:

    def test_returns_correct_status(self):
        request = _make_request()
        exc = SalonAPIException(status_code=403, detail="Forbidden action")

        result = asyncio.get_event_loop().run_until_complete(
            salon_api_exception_handler(request, exc)
        )
        assert result.status_code == 403
        body = result.body.decode()
        assert "Forbidden action" in body
