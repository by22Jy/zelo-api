"""
Testes unitários para app/dependencies/auth.py.

Cobre: _extract_token, get_current_active_professional, role checks, require_role,
get_optional_current_professional.
"""

import pytest
from unittest.mock import MagicMock, patch
from fastapi.security import HTTPAuthorizationCredentials

from app.dependencies.auth import (
    _extract_token,
    get_current_active_professional,
    get_current_active_owner,
    get_current_active_admin_or_owner,
    require_role,
    get_optional_current_professional,
)
from app.core.exceptions import (
    InvalidTokenException,
    ProfessionalInactiveException,
    InsufficientPermissionsException,
)
from app.models import ProfessionalRole


# ============================================
# _extract_token
# ============================================

class TestExtractToken:

    def test_from_authorization_header(self):
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="my-token")
        request = MagicMock()
        assert _extract_token(creds, request) == "my-token"

    def test_from_cookie(self):
        request = MagicMock()
        request.cookies = {"access_token": "cookie-token"}
        assert _extract_token(None, request) == "cookie-token"

    def test_no_token_raises(self):
        request = MagicMock()
        request.cookies = {}
        with pytest.raises(InvalidTokenException):
            _extract_token(None, request)

    def test_header_takes_priority_over_cookie(self):
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="header-token")
        request = MagicMock()
        request.cookies = {"access_token": "cookie-token"}
        assert _extract_token(creds, request) == "header-token"


# ============================================
# get_current_active_professional
# ============================================

class TestGetCurrentActiveProfessional:

    def test_active_user_passes(self):
        user = MagicMock()
        user.is_active = True
        result = get_current_active_professional(user)
        assert result == user

    def test_inactive_user_raises(self):
        user = MagicMock()
        user.is_active = False
        with pytest.raises(ProfessionalInactiveException):
            get_current_active_professional(user)


# ============================================
# get_current_active_owner
# ============================================

class TestGetCurrentActiveOwner:

    def test_owner_passes(self):
        user = MagicMock()
        user.role = ProfessionalRole.OWNER
        result = get_current_active_owner(user)
        assert result == user

    def test_non_owner_raises(self):
        user = MagicMock()
        user.role = ProfessionalRole.PROFESSIONAL
        with pytest.raises(InsufficientPermissionsException):
            get_current_active_owner(user)

    def test_admin_raises(self):
        user = MagicMock()
        user.role = ProfessionalRole.ADMIN
        with pytest.raises(InsufficientPermissionsException):
            get_current_active_owner(user)


# ============================================
# get_current_active_admin_or_owner
# ============================================

class TestGetCurrentActiveAdminOrOwner:

    def test_owner_passes(self):
        user = MagicMock()
        user.role = ProfessionalRole.OWNER
        assert get_current_active_admin_or_owner(user) == user

    def test_admin_passes(self):
        user = MagicMock()
        user.role = ProfessionalRole.ADMIN
        assert get_current_active_admin_or_owner(user) == user

    def test_professional_raises(self):
        user = MagicMock()
        user.role = ProfessionalRole.PROFESSIONAL
        with pytest.raises(InsufficientPermissionsException):
            get_current_active_admin_or_owner(user)


# ============================================
# require_role factory
# ============================================

class TestRequireRole:

    def test_factory_returns_callable(self):
        checker = require_role(ProfessionalRole.OWNER, ProfessionalRole.ADMIN)
        assert callable(checker)

    def test_factory_with_single_role(self):
        checker = require_role(ProfessionalRole.OWNER)
        assert callable(checker)


# ============================================
# get_optional_current_professional
# ============================================

class TestGetOptionalCurrentProfessional:

    def test_no_token_returns_none(self):
        request = MagicMock()
        request.cookies = {}
        db = MagicMock()
        result = get_optional_current_professional(request, authorization=None, db=db)
        assert result is None

    def test_invalid_token_returns_none(self):
        request = MagicMock()
        request.cookies = {}
        db = MagicMock()
        result = get_optional_current_professional(
            request, authorization="Bearer invalid-token", db=db
        )
        assert result is None

    def test_token_from_cookie_invalid_returns_none(self):
        request = MagicMock()
        request.cookies = {"access_token": "bad-cookie-token"}
        db = MagicMock()
        result = get_optional_current_professional(request, authorization=None, db=db)
        assert result is None
