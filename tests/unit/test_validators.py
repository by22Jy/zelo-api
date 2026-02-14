"""
Testes unitários para app/core/validators.py.

Cobre: AppointmentValidators e SalonValidators.
"""

import pytest
from datetime import date, time, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from app.core.validators import AppointmentValidators, SalonValidators
from app.core.exceptions import InvalidOperationException


# ============================================
# AppointmentValidators.validate_appointment_date_range
# ============================================

class TestValidateAppointmentDateRange:

    def test_valid_future_date(self):
        future = date.today() + timedelta(days=5)
        AppointmentValidators.validate_appointment_date_range(future, 30)

    def test_today_is_valid(self):
        AppointmentValidators.validate_appointment_date_range(date.today(), 30)

    def test_past_date_raises(self):
        past = date.today() - timedelta(days=1)
        with pytest.raises(InvalidOperationException, match="passado"):
            AppointmentValidators.validate_appointment_date_range(past, 30)

    def test_too_far_future_raises(self):
        far_future = date.today() + timedelta(days=31)
        with pytest.raises(InvalidOperationException, match="antecedência"):
            AppointmentValidators.validate_appointment_date_range(far_future, 30)

    def test_exactly_max_days_is_valid(self):
        exact = date.today() + timedelta(days=30)
        AppointmentValidators.validate_appointment_date_range(exact, 30)


# ============================================
# AppointmentValidators.validate_business_hours
# ============================================

class TestValidateBusinessHours:

    def test_valid_within_hours(self):
        AppointmentValidators.validate_business_hours(
            appointment_time=time(10, 0),
            start_time=time(8, 0),
            end_time=time(18, 0),
            service_duration_minutes=30
        )

    def test_before_start_raises(self):
        with pytest.raises(InvalidOperationException, match="antes do expediente"):
            AppointmentValidators.validate_business_hours(
                appointment_time=time(7, 0),
                start_time=time(8, 0),
                end_time=time(18, 0),
                service_duration_minutes=30
            )

    def test_service_exceeds_end_raises(self):
        with pytest.raises(InvalidOperationException, match="expediente"):
            AppointmentValidators.validate_business_hours(
                appointment_time=time(17, 45),
                start_time=time(8, 0),
                end_time=time(18, 0),
                service_duration_minutes=30
            )

    def test_at_start_time_is_valid(self):
        AppointmentValidators.validate_business_hours(
            appointment_time=time(8, 0),
            start_time=time(8, 0),
            end_time=time(18, 0),
            service_duration_minutes=30
        )


# ============================================
# AppointmentValidators.validate_minimum_advance_notice
# ============================================

class TestValidateMinimumAdvanceNotice:

    def test_far_future_passes(self):
        future_date = date.today() + timedelta(days=10)
        AppointmentValidators.validate_minimum_advance_notice(
            appointment_date=future_date,
            appointment_time=time(10, 0),
            min_booking_minutes=60
        )

    def test_too_soon_raises(self):
        with pytest.raises(InvalidOperationException, match="antecedência"):
            AppointmentValidators.validate_minimum_advance_notice(
                appointment_date=date.today(),
                appointment_time=time(0, 1),
                min_booking_minutes=999999
            )


# ============================================
# AppointmentValidators.validate_service_price
# ============================================

class TestValidateServicePrice:

    def test_valid_price(self):
        AppointmentValidators.validate_service_price(Decimal("50.00"))

    def test_negative_price_raises(self):
        with pytest.raises(InvalidOperationException, match="negativo"):
            AppointmentValidators.validate_service_price(Decimal("-1.00"))

    def test_exceeds_max_raises(self):
        with pytest.raises(InvalidOperationException, match="limite máximo"):
            AppointmentValidators.validate_service_price(Decimal("10000.00"))

    def test_zero_price_is_valid(self):
        AppointmentValidators.validate_service_price(Decimal("0.00"))

    def test_max_price_is_valid(self):
        AppointmentValidators.validate_service_price(Decimal("9999.99"))


# ============================================
# AppointmentValidators.validate_service_duration
# ============================================

class TestValidateServiceDuration:

    def test_valid_duration(self):
        AppointmentValidators.validate_service_duration(60)

    def test_too_short_raises(self):
        with pytest.raises(InvalidOperationException, match="5 minutos"):
            AppointmentValidators.validate_service_duration(4)

    def test_too_long_raises(self):
        with pytest.raises(InvalidOperationException, match="480 minutos"):
            AppointmentValidators.validate_service_duration(481)

    def test_minimum_valid(self):
        AppointmentValidators.validate_service_duration(5)

    def test_maximum_valid(self):
        AppointmentValidators.validate_service_duration(480)


# ============================================
# AppointmentValidators.validate_phone_format
# ============================================

class TestValidatePhoneFormat:

    def test_valid_mobile(self):
        assert AppointmentValidators.validate_phone_format("(41) 99999-8888") is True

    def test_valid_landline(self):
        assert AppointmentValidators.validate_phone_format("(41) 3333-8888") is True

    def test_invalid_format_raises(self):
        with pytest.raises(InvalidOperationException, match="(?i)formato"):
            AppointmentValidators.validate_phone_format("41999998888")

    def test_invalid_short_raises(self):
        with pytest.raises(InvalidOperationException, match="(?i)formato"):
            AppointmentValidators.validate_phone_format("(41) 999-8888")


# ============================================
# SalonValidators.validate_salon_config
# ============================================

class TestValidateSalonConfig:

    def test_valid_config(self):
        SalonValidators.validate_salon_config(60, 30)

    def test_negative_min_booking_raises(self):
        with pytest.raises(InvalidOperationException, match="negativa"):
            SalonValidators.validate_salon_config(-1, 30)

    def test_excessive_min_booking_raises(self):
        with pytest.raises(InvalidOperationException, match="1 semana"):
            SalonValidators.validate_salon_config(10081, 30)

    def test_max_booking_days_zero_raises(self):
        with pytest.raises(InvalidOperationException, match="pelo menos 1"):
            SalonValidators.validate_salon_config(60, 0)

    def test_max_booking_days_exceeds_year_raises(self):
        with pytest.raises(InvalidOperationException, match="365"):
            SalonValidators.validate_salon_config(60, 366)

    def test_boundary_values_valid(self):
        SalonValidators.validate_salon_config(0, 1)
        SalonValidators.validate_salon_config(10080, 365)
