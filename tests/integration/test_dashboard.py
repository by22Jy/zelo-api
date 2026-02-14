"""
Testes de integração para dashboard endpoints e service.

Cobre: DashboardService, GET /dashboard.
"""

import pytest
from fastapi import status
from datetime import date, time, timedelta
import uuid


def _setup_salon_with_appointment(client, test_db):
    """Helper: cria salão, serviço, schedule, customer e appointment COMPLETED."""
    uid = str(uuid.uuid4())[:8]
    email = f"dash-{uid}@test.com"
    phone_digits = str(abs(hash(uid)))[:4].zfill(4)

    # Register
    reg = client.post("/api/v1/auth/register", json={
        "email": email,
        "name": "Dashboard Owner",
        "password": "senha12345678",
        "salon_name": f"Salão Dashboard {uid}",
        "salon_address": "Rua Dashboard, 1",
        "salon_phone": f"(41) 97777-{phone_digits}"
    })
    assert reg.status_code == status.HTTP_201_CREATED

    login = client.post("/api/v1/auth/login", json={
        "email": email, "password": "senha12345678"
    })
    token = login.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    salon_id = reg.json()["user"]["salon_id"]
    professional_id = reg.json()["user"]["id"]

    # Get slug
    salon_resp = client.get("/api/v1/salons/my-salon", headers=headers)
    salon_slug = salon_resp.json()["slug"]

    # Create service
    svc_resp = client.post("/api/v1/services", json={
        "name": "Corte Dashboard",
        "description": "Corte",
        "price": "50.00",
        "duration_minutes": 30
    }, headers=headers)
    service_id = svc_resp.json()["id"]

    # Associate professional to service
    from app.models import ProfessionalService
    link = ProfessionalService(professional_id=professional_id, service_id=service_id)
    test_db.add(link)
    test_db.commit()

    # Create work schedule for next Monday
    today = date.today()
    days_ahead = (0 - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    next_monday = today + timedelta(days=days_ahead)

    client.post("/api/v1/work-schedules", json={
        "day_of_week": 0,
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "is_available": True
    }, headers=headers)

    return {
        "headers": headers,
        "salon_id": salon_id,
        "salon_slug": salon_slug,
        "service_id": service_id,
        "professional_id": professional_id,
        "next_monday": next_monday,
    }


# ============================================
# GET /dashboard - com período vazio
# ============================================

def test_dashboard_empty_period(client, test_db):
    """Dashboard com período sem dados retorna métricas zeradas."""
    setup = _setup_salon_with_appointment(client, test_db)

    resp = client.get(
        "/api/v1/dashboard?start_date=2020-01-01&end_date=2020-01-31",
        headers=setup["headers"]
    )
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert data["revenue"]["total"] == "0.00" or data["revenue"]["total"] == 0
    assert data["appointments"]["total"] == 0


# ============================================
# GET /dashboard - com appointments
# ============================================

def test_dashboard_with_appointments(client, test_db):
    """Dashboard com dados retorna métricas calculadas."""
    setup = _setup_salon_with_appointment(client, test_db)

    # Create appointment via public
    client.post(
        f"/api/v1/public/salon/{setup['salon_slug']}/appointments",
        json={
            "service_id": setup["service_id"],
            "appointment_date": setup["next_monday"].isoformat(),
            "appointment_time": "10:00:00",
            "customer": {"name": "Dashboard Client", "phone": "(41) 96000-0001"}
        }
    )

    start = (setup["next_monday"] - timedelta(days=1)).isoformat()
    end = (setup["next_monday"] + timedelta(days=1)).isoformat()

    resp = client.get(
        f"/api/v1/dashboard?start_date={start}&end_date={end}",
        headers=setup["headers"]
    )
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert data["appointments"]["total"] >= 1
    assert "period" in data
    assert "revenue" in data
    assert "customers" in data
    assert "operational" in data


# ============================================
# GET /dashboard - invalid dates
# ============================================

def test_dashboard_invalid_dates(client, test_db):
    """Dashboard com end_date < start_date retorna 400."""
    setup = _setup_salon_with_appointment(client, test_db)
    resp = client.get(
        "/api/v1/dashboard?start_date=2025-12-31&end_date=2025-01-01",
        headers=setup["headers"]
    )
    assert resp.status_code == status.HTTP_400_BAD_REQUEST


# ============================================
# GET /dashboard - permission denied
# ============================================

def test_dashboard_permission_denied(client, test_db):
    """Dashboard por PROFESSIONAL retorna 403."""
    setup = _setup_salon_with_appointment(client, test_db)

    from app.models import Professional, ProfessionalRole
    from app.core.security import hash_password

    prof = Professional(
        salon_id=setup["salon_id"],
        name="Prof Dashboard",
        email=f"prof-dash-{uuid.uuid4().hex[:6]}@test.com",
        role=ProfessionalRole.PROFESSIONAL,
        password_hash=hash_password("senha12345678"),
        is_active=True
    )
    test_db.add(prof)
    test_db.commit()

    login_resp = client.post("/api/v1/auth/login", json={
        "email": prof.email, "password": "senha12345678"
    })
    prof_headers = {"Authorization": f"Bearer {login_resp.cookies['access_token']}"}

    resp = client.get(
        "/api/v1/dashboard?start_date=2025-01-01&end_date=2025-12-31",
        headers=prof_headers
    )
    assert resp.status_code == status.HTTP_403_FORBIDDEN
