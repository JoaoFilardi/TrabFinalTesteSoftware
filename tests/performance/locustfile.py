"""
Desafio 3 – Teste de Desempenho com Locust (AgendaFácil API)

Endpoint avaliado:
  GET /appointments/availability?service_id=1&date=<TARGET_DATE>

Experimentos obrigatórios (mesmo endpoint e condições equivalentes):
  - Experimento A: 10 usuários virtuais simultâneos por 1 minuto
  - Experimento B: 30 usuários virtuais simultâneos por 1 minuto

Uso manual (com a API rodando em http://127.0.0.1:8000):
  locust -f tests/performance/locustfile.py --headless -u 10 -r 10 -t 1m --host http://127.0.0.1:8000 --csv evidences/performance/exp_a_10u --html evidences/performance/exp_a_10u.html
  locust -f tests/performance/locustfile.py --headless -u 30 -r 30 -t 1m --host http://127.0.0.1:8000 --csv evidences/performance/exp_b_30u --html evidences/performance/exp_b_30u.html
"""

import os
from datetime import date, timedelta

from locust import HttpUser, between, task

TARGET_DATE = os.getenv(
    "PERF_TARGET_DATE",
    (date.today() + timedelta(days=15)).isoformat(),
)
SERVICE_ID = os.getenv("PERF_SERVICE_ID", "1")


class AgendaFacilUser(HttpUser):
    wait_time = between(0.05, 0.15)

    @task
    def check_availability(self):
        with self.client.get(
            "/appointments/availability",
            params={"service_id": SERVICE_ID, "date": TARGET_DATE},
            name="GET /appointments/availability",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"Status inesperado: {response.status_code}")
            else:
                body = response.json()
                if "available_slots" not in body:
                    response.failure("Resposta sem campo 'available_slots'")
                else:
                    response.success()
