"""
Benchmark de Performance para Algoritmo de Disponibilidade.

Este script estabelece métricas baseline ANTES das modificações da Fase 3.

Métricas Medidas:
- Tempo de resposta do endpoint /availability
- Número de queries ao banco de dados
- Performance com diferentes volumes de agendamentos
- Cache hit rate (se aplicável)

IMPORTANTE: Execute ANTES de modificar is_slot_available() ou AvailabilityService!
"""

import time
import uuid
from datetime import date, time as dt_time, timedelta
from typing import Dict, List, Tuple
from fastapi import status
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.core.logging_config import get_logger

logger = get_logger(__name__)


# ============================================
# CONTADOR DE QUERIES
# ============================================

class QueryCounter:
    """Contador de queries SQL executadas."""

    def __init__(self):
        self.count = 0
        self.queries = []

    def reset(self):
        """Reseta contador."""
        self.count = 0
        self.queries = []

    def increment(self, statement):
        """Incrementa contador."""
        self.count += 1
        self.queries.append(str(statement))


# Contador global
query_counter = QueryCounter()


@event.listens_for(Engine, "before_cursor_execute")
def receive_before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    """Event listener para contar queries."""
    query_counter.increment(statement)


# ============================================
# HELPER: SETUP DE DADOS
# ============================================

def create_benchmark_setup(client, test_db) -> Dict:
    """
    Cria estrutura completa para benchmarks de disponibilidade.

    Cria:
    - Salão com slug
    - Profissional OWNER
    - Serviço de 30 minutos
    - WorkSchedule de Segunda (08:00-18:00) com break (12:00-13:00)

    Returns:
        dict com salon_id, salon_slug, service_id, professional_id, token, target_date
    """
    # Registrar salão
    unique_id = str(uuid.uuid4())[:8]
    email = f"benchmark-{unique_id}@teste.com"

    register_data = {
        "email": email,
        "name": "Benchmark Test",
        "password": "senha12345678",
        "salon_name": "Benchmark Salon",
        "salon_address": "Rua Teste, 123",
        "salon_phone": "(41) 99999-9999"
    }

    register_response = client.post("/api/v1/auth/register", json=register_data)
    assert register_response.status_code == status.HTTP_201_CREATED

    result = register_response.json()
    salon_id = result["user"]["salon_id"]
    professional_id = result["user"]["id"]

    # Login
    login_response = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "senha12345678"
    })
    token = login_response.cookies["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Buscar slug
    salon_response = client.get("/api/v1/salons/my-salon", headers=headers)
    salon_slug = salon_response.json()["slug"]

    # Criar serviço
    service_response = client.post("/api/v1/services", headers=headers, json={
        "name": "Benchmark Service",
        "description": "Serviço de teste",
        "duration_minutes": 30,
        "price": 50.00
    })
    service_id = service_response.json()["id"]

    # Associar profissional ao serviço (direto no banco)
    from app.models import ProfessionalService

    prof_service_link = ProfessionalService(
        professional_id=professional_id,
        service_id=service_id
    )
    test_db.add(prof_service_link)
    test_db.commit()

    # Criar work schedule para Segunda-feira (day_of_week=0)
    client.post("/api/v1/work-schedules", headers=headers, json={
        "professional_id": professional_id,
        "day_of_week": 0,
        "start_time": "08:00:00",
        "end_time": "18:00:00",
        "is_available": True
    })

    # Criar break recorrente 12:00-13:00 (direto no banco)
    from app.models import ProfessionalBreak
    from app.models.professional_break import BreakType

    professional_break = ProfessionalBreak(
        professional_id=professional_id,
        break_type=BreakType.RECURRING,
        day_of_week=0,  # Segunda-feira
        start_time=dt_time(12, 0),
        end_time=dt_time(13, 0),
        reason="Almoço",
        is_active=True
    )
    test_db.add(professional_break)
    test_db.commit()

    # Calcular próxima segunda-feira
    today = date.today()
    days_ahead = 0 - today.weekday()
    if days_ahead <= 0:
        days_ahead += 7
    target_date = today + timedelta(days=days_ahead)

    return {
        "salon_id": salon_id,
        "salon_slug": salon_slug,
        "service_id": service_id,
        "professional_id": professional_id,
        "token": token,
        "target_date": target_date
    }


def create_appointments(
    client,
    headers: Dict,
    professional_id: int,
    service_id: int,
    target_date: date,
    num_appointments: int
) -> List[int]:
    """
    Cria N agendamentos para ocupar slots.

    Args:
        num_appointments: Número de agendamentos a criar

    Returns:
        Lista de IDs de agendamentos criados
    """
    appointment_ids = []

    # Horários para agendamentos (08:00, 08:30, 09:00, ...)
    base_hour = 8
    base_minute = 0

    for i in range(num_appointments):
        # Calcular horário
        total_minutes = base_minute + (i * 30)
        hour = base_hour + (total_minutes // 60)
        minute = total_minutes % 60

        # Pular break (12:00-13:00)
        if hour == 12:
            hour = 13
            minute = 0

        # Criar customer único
        unique_id = str(uuid.uuid4())[:8]
        customer_response = client.post("/api/v1/customers", headers=headers, json={
            "name": f"Customer {i}",
            "email": f"customer-{unique_id}@test.com",
            "phone": f"(41) 9999-{i:04d}"
        })
        customer_id = customer_response.json()["id"]

        # Criar agendamento
        appointment_time = f"{hour:02d}:{minute:02d}:00"
        appointment_response = client.post("/api/v1/appointments", headers=headers, json={
            "customer_id": customer_id,
            "professional_id": professional_id,
            "service_id": service_id,
            "appointment_date": str(target_date),
            "appointment_time": appointment_time
        })

        if appointment_response.status_code == status.HTTP_201_CREATED:
            appointment_ids.append(appointment_response.json()["id"])

    return appointment_ids


# ============================================
# BENCHMARKS
# ============================================

def benchmark_availability_request(
    client,
    salon_slug: str,
    service_id: int,
    target_date: date,
    num_requests: int = 5
) -> Tuple[float, int, int]:
    """
    Executa benchmark de uma requisição de availability.

    Args:
        num_requests: Número de requisições para média

    Returns:
        (tempo_medio_ms, num_queries_medio, num_slots)
    """
    times = []
    query_counts = []
    num_slots = 0

    for _ in range(num_requests):
        # Reset contador de queries
        query_counter.reset()

        # Medir tempo
        start_time = time.time()

        response = client.post(
            f"/api/v1/public/salon/{salon_slug}/availability",
            json={
                "service_id": service_id,
                "appointment_date": str(target_date)
            }
        )

        elapsed_time = (time.time() - start_time) * 1000  # converter para ms

        # Coletar métricas
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        num_slots = len(result["available_slots"])

        times.append(elapsed_time)
        query_counts.append(query_counter.count)

    # Calcular médias
    avg_time = sum(times) / len(times)
    avg_queries = sum(query_counts) / len(query_counts)

    return avg_time, avg_queries, num_slots


# ============================================
# TESTES DE BENCHMARK
# ============================================

def test_benchmark_availability_no_appointments(client, test_db):
    """
    Benchmark: Disponibilidade sem agendamentos.

    Cenário: Dia totalmente livre
    Expectativa: Máximo de slots disponíveis
    """
    logger.info("\n" + "="*80)
    logger.info("BENCHMARK 1: Availability - Sem Agendamentos")
    logger.info("="*80)

    # Setup
    setup = create_benchmark_setup(client, test_db)
    headers = {"Authorization": f"Bearer {setup['token']}"}

    # Benchmark
    avg_time, avg_queries, num_slots = benchmark_availability_request(
        client,
        setup["salon_slug"],
        setup["service_id"],
        setup["target_date"],
        num_requests=10
    )

    # Resultados
    logger.info(f"\n📊 RESULTADOS:")
    logger.info(f"  ⏱️  Tempo médio de resposta: {avg_time:.2f} ms")
    logger.info(f"  🔍 Queries médias ao DB: {avg_queries:.1f}")
    logger.info(f"  📅 Slots disponíveis: {num_slots}")
    logger.info(f"  💾 Cache: Endpoint tem cache de 300s")

    # Baseline esperado
    logger.info(f"\n✅ BASELINE ESTABELECIDO (0 agendamentos)")

    # Assertions básicas
    assert avg_time < 5000, "Tempo de resposta muito alto (> 5s)"
    assert num_slots > 0, "Deve ter slots disponíveis"


def test_benchmark_availability_with_5_appointments(client, test_db):
    """
    Benchmark: Disponibilidade com 5 agendamentos.

    Cenário: Dia parcialmente ocupado
    """
    logger.info("\n" + "="*80)
    logger.info("BENCHMARK 2: Availability - Com 5 Agendamentos")
    logger.info("="*80)

    # Setup
    setup = create_benchmark_setup(client, test_db)
    headers = {"Authorization": f"Bearer {setup['token']}"}

    # Criar 5 agendamentos
    logger.info("\n⏳ Criando 5 agendamentos...")
    appointment_ids = create_appointments(
        client,
        headers,
        setup["professional_id"],
        setup["service_id"],
        setup["target_date"],
        num_appointments=5
    )
    logger.info(f"✅ {len(appointment_ids)} agendamentos criados")

    # Benchmark
    avg_time, avg_queries, num_slots = benchmark_availability_request(
        client,
        setup["salon_slug"],
        setup["service_id"],
        setup["target_date"],
        num_requests=10
    )

    # Resultados
    logger.info(f"\n📊 RESULTADOS:")
    logger.info(f"  ⏱️  Tempo médio de resposta: {avg_time:.2f} ms")
    logger.info(f"  🔍 Queries médias ao DB: {avg_queries:.1f}")
    logger.info(f"  📅 Slots disponíveis: {num_slots}")
    logger.info(f"  🚫 Slots ocupados: 5")

    logger.info(f"\n✅ BASELINE ESTABELECIDO (5 agendamentos)")

    assert avg_time < 5000, "Tempo de resposta muito alto (> 5s)"


def test_benchmark_availability_with_10_appointments(client, test_db):
    """
    Benchmark: Disponibilidade com 10 agendamentos.

    Cenário: Dia bastante ocupado
    """
    logger.info("\n" + "="*80)
    logger.info("BENCHMARK 3: Availability - Com 10 Agendamentos")
    logger.info("="*80)

    # Setup
    setup = create_benchmark_setup(client, test_db)
    headers = {"Authorization": f"Bearer {setup['token']}"}

    # Criar 10 agendamentos
    logger.info("\n⏳ Criando 10 agendamentos...")
    appointment_ids = create_appointments(
        client,
        headers,
        setup["professional_id"],
        setup["service_id"],
        setup["target_date"],
        num_appointments=10
    )
    logger.info(f"✅ {len(appointment_ids)} agendamentos criados")

    # Benchmark
    avg_time, avg_queries, num_slots = benchmark_availability_request(
        client,
        setup["salon_slug"],
        setup["service_id"],
        setup["target_date"],
        num_requests=10
    )

    # Resultados
    logger.info(f"\n📊 RESULTADOS:")
    logger.info(f"  ⏱️  Tempo médio de resposta: {avg_time:.2f} ms")
    logger.info(f"  🔍 Queries médias ao DB: {avg_queries:.1f}")
    logger.info(f"  📅 Slots disponíveis: {num_slots}")
    logger.info(f"  🚫 Slots ocupados: 10")

    logger.info(f"\n✅ BASELINE ESTABELECIDO (10 agendamentos)")

    assert avg_time < 5000, "Tempo de resposta muito alto (> 5s)"


def test_benchmark_summary(client, test_db):
    """
    Resumo e comparação de todos os benchmarks.
    """
    logger.info("\n" + "="*80)
    logger.info("RESUMO DOS BENCHMARKS")
    logger.info("="*80)

    logger.info("\n📋 Cenários Testados:")
    logger.info("  1. Availability sem agendamentos (dia livre)")
    logger.info("  2. Availability com 5 agendamentos (parcialmente ocupado)")
    logger.info("  3. Availability com 10 agendamentos (bastante ocupado)")

    logger.info("\n📝 Métricas Coletadas:")
    logger.info("  - Tempo de resposta (ms)")
    logger.info("  - Número de queries ao banco")
    logger.info("  - Número de slots disponíveis")

    logger.info("\n💡 Próximos Passos:")
    logger.info("  1. Documentar métricas em docs/performance_baseline.md")
    logger.info("  2. Após Fase 3, re-executar benchmarks")
    logger.info("  3. Comparar resultados (deve ter ≤ 10% degradação)")
    logger.info("  4. Verificar cache hit rate em get_active_breaks_for_date()")

    logger.info("\n" + "="*80)


# ============================================
# COMO EXECUTAR
# ============================================
"""
Para executar os benchmarks:

1. Garantir que banco de teste está rodando:
   docker ps | grep postgres

2. Executar benchmarks:
   pytest tests/performance/benchmark_availability.py -v -s

3. A flag -s mostra os prints no terminal
4. A flag -v mostra detalhes dos testes

5. Após execução, documentar resultados em:
   docs/performance_baseline.md

IMPORTANTE:
- Execute ANTES de modificar o código (Fase 3)
- Salve os resultados para comparação
- Re-execute APÓS Fase 3 para validar performance
"""
