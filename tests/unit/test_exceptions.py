"""
Testes unitários para app/core/exceptions.py.

Cobre construtores de exceções que não são cobertos pelos testes de integração.
"""

import pytest
from fastapi import status

from app.core.exceptions import (
    SalonAPIException,
    SalonInactiveException,
    WrongSalonAccessException,
    NoActiveLinksException,
    InsufficientPermissionsException,
    WorkScheduleNotFoundException,
    InvalidScheduleTimeException,
    ScheduleConflictException,
    RateLimitExceededException,
    CustomerNotFoundException,
    PermissionDeniedException,
    InvalidOperationException,
    EmailAlreadyExistsException,
    ConflictException,
    ActiveOwnerExistsException,
)


class TestSalonInactiveException:
    def test_includes_salon_name(self):
        exc = SalonInactiveException("Salão Teste")
        assert "Salão Teste" in exc.detail
        assert exc.status_code == status.HTTP_403_FORBIDDEN


class TestWrongSalonAccessException:
    def test_default_message(self):
        exc = WrongSalonAccessException()
        assert exc.status_code == status.HTTP_403_FORBIDDEN
        assert "permissão" in exc.detail.lower()


class TestNoActiveLinksException:
    def test_default_message(self):
        exc = NoActiveLinksException()
        assert exc.status_code == status.HTTP_403_FORBIDDEN
        assert "vínculos" in exc.detail.lower()


class TestInsufficientPermissionsException:
    def test_with_role(self):
        exc = InsufficientPermissionsException(required_role="OWNER")
        assert "OWNER" in exc.detail
        assert exc.status_code == status.HTTP_403_FORBIDDEN

    def test_without_role(self):
        exc = InsufficientPermissionsException()
        assert "permissão" in exc.detail.lower()
        assert exc.status_code == status.HTTP_403_FORBIDDEN


class TestWorkScheduleNotFoundException:
    def test_default_message(self):
        exc = WorkScheduleNotFoundException()
        assert exc.detail == "Horário de trabalho não encontrado"
        assert exc.status_code == 404

    def test_custom_message(self):
        exc = WorkScheduleNotFoundException("Custom msg")
        assert exc.detail == "Custom msg"


class TestInvalidScheduleTimeException:
    def test_default_message(self):
        exc = InvalidScheduleTimeException()
        assert exc.status_code == 400
        assert exc.error_code == "INVALID_SCHEDULE_TIME"

    def test_custom_message(self):
        exc = InvalidScheduleTimeException("Horário inválido")
        assert exc.message == "Horário inválido"


class TestScheduleConflictException:
    def test_default_message(self):
        exc = ScheduleConflictException()
        assert exc.status_code == 409
        assert exc.error_code == "SCHEDULE_CONFLICT"

    def test_custom_message(self):
        exc = ScheduleConflictException("Conflito encontrado")
        assert exc.message == "Conflito encontrado"


class TestRateLimitExceededException:
    def test_default_message(self):
        exc = RateLimitExceededException()
        assert exc.status_code == 429
        assert "Limite" in exc.detail

    def test_custom_message(self):
        exc = RateLimitExceededException(detail="Too many requests")
        assert exc.detail == "Too many requests"


class TestCustomerNotFoundException:
    def test_default(self):
        exc = CustomerNotFoundException()
        assert exc.status_code == status.HTTP_404_NOT_FOUND
        assert "Cliente" in exc.detail


class TestPermissionDeniedException:
    def test_default_message(self):
        exc = PermissionDeniedException()
        assert exc.status_code == status.HTTP_403_FORBIDDEN

    def test_custom_message(self):
        exc = PermissionDeniedException("Sem acesso")
        assert exc.detail == "Sem acesso"


class TestEmailAlreadyExistsException:
    def test_default(self):
        exc = EmailAlreadyExistsException()
        assert "email" in exc.detail.lower()

    def test_with_context(self):
        exc = EmailAlreadyExistsException(context="neste salão")
        assert "neste salão" in exc.detail


class TestConflictException:
    def test_default(self):
        exc = ConflictException()
        assert exc.status_code == status.HTTP_409_CONFLICT

    def test_custom(self):
        exc = ConflictException("Dados duplicados")
        assert exc.detail == "Dados duplicados"


class TestActiveOwnerExistsException:
    def test_includes_salon_name(self):
        exc = ActiveOwnerExistsException("Meu Salão")
        assert "Meu Salão" in exc.detail
        assert exc.status_code == status.HTTP_400_BAD_REQUEST
