"""
Testes unitários para app/utils/slug_generator.py.

Cobre: generate_slug, validate_slug.
"""

import pytest
from app.utils.slug_generator import generate_slug, validate_slug


# ============================================
# generate_slug
# ============================================

class TestGenerateSlug:

    def test_basic_text(self):
        assert generate_slug("Salão Beleza Total") == "salao-beleza-total"

    def test_accented_chars(self):
        assert generate_slug("São Paulo - SP") == "sao-paulo-sp"

    def test_special_chars(self):
        assert generate_slug("Maria's Hair & Beauty!") == "marias-hair-beauty"

    def test_multiple_spaces(self):
        assert generate_slug("Espaço   Zen     Spa") == "espaco-zen-spa"

    def test_empty_string(self):
        assert generate_slug("") == ""

    def test_only_special_chars(self):
        result = generate_slug("@#$%")
        assert result == ""

    def test_numbers_preserved(self):
        assert generate_slug("Studio 42") == "studio-42"

    def test_leading_trailing_hyphens_removed(self):
        assert generate_slug("  Test  ") == "test"

    def test_uppercase_to_lowercase(self):
        assert generate_slug("UPPERCASE") == "uppercase"


# ============================================
# validate_slug
# ============================================

class TestValidateSlug:

    def test_valid_slug(self):
        assert validate_slug("salao-beleza-total") is True

    def test_valid_slug_numbers(self):
        assert validate_slug("salao-42") is True

    def test_uppercase_invalid(self):
        assert validate_slug("Salao-Beleza") is False

    def test_starts_with_hyphen_invalid(self):
        assert validate_slug("-salao-beleza") is False

    def test_ends_with_hyphen_invalid(self):
        assert validate_slug("salao-beleza-") is False

    def test_double_hyphen_invalid(self):
        assert validate_slug("salao--beleza") is False

    def test_too_short_invalid(self):
        assert validate_slug("s") is False

    def test_empty_invalid(self):
        assert validate_slug("") is False

    def test_too_long_invalid(self):
        assert validate_slug("a" * 101) is False

    def test_max_length_valid(self):
        assert validate_slug("a" * 100) is True

    def test_min_length_valid(self):
        assert validate_slug("ab") is True

    def test_special_chars_invalid(self):
        assert validate_slug("salão-beleza") is False
