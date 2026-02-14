"""
Testes unitários para app/schemas/customer.py.

Cobre: normalize_phone_format, CustomerCreate validators, CustomerUpdate validators.
"""

import pytest
from pydantic import ValidationError

from app.schemas.customer import normalize_phone_format, CustomerCreate, CustomerUpdate


# ============================================
# normalize_phone_format
# ============================================

class TestNormalizePhoneFormat:

    def test_11_digits_mobile(self):
        assert normalize_phone_format("41999998888") == "(41) 99999-8888"

    def test_10_digits_landline(self):
        assert normalize_phone_format("4133338888") == "(41) 3333-8888"

    def test_formatted_input_stays_same(self):
        assert normalize_phone_format("(41) 99999-8888") == "(41) 99999-8888"

    def test_with_dashes_and_spaces(self):
        assert normalize_phone_format("41 99999-8888") == "(41) 99999-8888"

    def test_too_short_raises(self):
        with pytest.raises(ValueError, match="DDD"):
            normalize_phone_format("12345")

    def test_too_long_raises(self):
        with pytest.raises(ValueError, match="DDD"):
            normalize_phone_format("123456789012")

    def test_invalid_ddd_low(self):
        with pytest.raises(ValueError, match="DDD"):
            normalize_phone_format("01999998888")

    def test_invalid_ddd_10(self):
        with pytest.raises(ValueError, match="DDD"):
            normalize_phone_format("10999998888")


# ============================================
# CustomerCreate validators
# ============================================

class TestCustomerCreate:

    def test_valid_creation(self):
        c = CustomerCreate(name="João Silva", phone="(41) 99999-8888")
        assert c.name == "João Silva"
        assert c.phone == "(41) 99999-8888"

    def test_phone_normalized(self):
        c = CustomerCreate(name="Test", phone="41999998888")
        assert c.phone == "(41) 99999-8888"

    def test_invalid_phone_raises(self):
        with pytest.raises(ValidationError):
            CustomerCreate(name="Test", phone="123")

    def test_name_too_short_raises(self):
        with pytest.raises(ValidationError):
            CustomerCreate(name="A", phone="(41) 99999-8888")

    def test_optional_email(self):
        c = CustomerCreate(name="Test User", phone="(41) 99999-8888", email="test@email.com")
        assert c.email == "test@email.com"

    def test_optional_birth_date(self):
        c = CustomerCreate(name="Test User", phone="(41) 99999-8888")
        assert c.birth_date is None


# ============================================
# CustomerUpdate validators
# ============================================

class TestCustomerUpdate:

    def test_all_optional(self):
        u = CustomerUpdate()
        assert u.name is None
        assert u.phone is None

    def test_phone_normalized_on_update(self):
        u = CustomerUpdate(phone="41999998888")
        assert u.phone == "(41) 99999-8888"

    def test_phone_none_stays_none(self):
        u = CustomerUpdate(phone=None)
        assert u.phone is None

    def test_partial_update(self):
        u = CustomerUpdate(name="Novo Nome")
        assert u.name == "Novo Nome"
        assert u.phone is None
