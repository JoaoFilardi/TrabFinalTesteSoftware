"""
Desafio 2 – Fault Injection (Injeção de Falhas)

Testes automatizados que injetam falhas reais em pontos críticos de processamento
do AgendaFácil e verificam:
1. Resposta HTTP adequada e segura (sem vazamento de stack traces ou SQL).
2. Preservação das regras de negócio (RN04, RN05, RN07).
3. Consistência dos dados no banco SQLite após rollback da operação com falha.
"""

from unittest.mock import patch

from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import AppointmentModel, AppointmentStatus
from app.repositories import AppointmentRepository, ServiceRepository


def test_fi01_database_failure_during_appointment_persistence(
    client, db_session_factory, future_date
):
    """
    FI-01 | Funcionalidade: RF02 (Realizar agendamento)
    Ponto de injeção: Commit no banco de dados (Session.commit) durante POST /appointments.
    Falha introduzida: OperationalError simulando queda/bloqueio de escrita no banco.
    Comportamento esperado:
      - API responde HTTP 503 com erro estruturado (PERSISTENCE_FAILURE), sem vazar detalhes internos.
      - Rollback executado: nenhum agendamento parcial ou inconsistente persiste no banco (RN07).
      - O horário permanece disponível para agendamentos futuros.
    """
    payload = {
        "service_id": 1,
        "client_name": "Fernanda Costa",
        "client_contact": "(11) 97777-6666",
        "appointment_date": future_date,
        "start_time": "11:00",
    }

    with patch.object(
        Session,
        "commit",
        side_effect=OperationalError("INSERT INTO appointments ...", {}, Exception("database is locked")),
    ):
        response = client.post("/appointments", json=payload)

    assert response.status_code == 503
    body = response.json()
    assert body["error_code"] == "PERSISTENCE_FAILURE"
    assert "traceback" not in response.text.lower()
    assert "insert into" not in response.text.lower()

    # Verificar consistência diretamente no banco de dados
    with db_session_factory() as verify_db:
        total_appointments = verify_db.query(AppointmentModel).count()
        assert total_appointments == 0, "Nenhum registro deveria ter sido persistido após falha no commit."

    # Verificar que o horário continua livre via API
    avail = client.get(
        "/appointments/availability",
        params={"service_id": 1, "date": future_date},
    )
    assert avail.status_code == 200
    assert "11:00" in [s[:5] for s in avail.json()["available_slots"]]


def test_fi02_database_failure_during_cancellation_update(
    client, db_session_factory, future_date
):
    """
    FI-02 | Funcionalidade: RF04 (Cancelar agendamento)
    Ponto de injeção: Commit na atualização de status (Session.commit) durante PATCH /appointments/{id}/cancel.
    Falha introduzida: SQLAlchemyError simulando erro de I/O durante o UPDATE.
    Comportamento esperado:
      - API responde HTTP 503 (PERSISTENCE_FAILURE).
      - Rollback preserva o agendamento como CONFIRMED (cancelled_at = None).
      - O horário NÃO é liberado indevidamente (RN04/RN05 preservadas).
    """
    created = client.post(
        "/appointments",
        json={
            "service_id": 1,
            "client_name": "Ricardo Alves",
            "client_contact": "ricardo@email.com",
            "appointment_date": future_date,
            "start_time": "13:00",
        },
    )
    assert created.status_code == 201
    appointment_id = created.json()["id"]

    # Injeta falha exatamente no commit da atualização de cancelamento
    with patch.object(
        Session,
        "commit",
        side_effect=SQLAlchemyError("Simulated I/O error during status update"),
    ):
        cancel_resp = client.patch(f"/appointments/{appointment_id}/cancel")

    assert cancel_resp.status_code == 503
    assert cancel_resp.json()["error_code"] == "PERSISTENCE_FAILURE"

    # Verificar consistência no banco: agendamento deve continuar CONFIRMED
    with db_session_factory() as verify_db:
        record = verify_db.query(AppointmentModel).filter(AppointmentModel.id == appointment_id).first()
        assert record is not None
        assert record.status == AppointmentStatus.CONFIRMED.value
        assert record.cancelled_at is None

    # Verificar que o horário 13:00 continua protegido contra conflito
    conflict_attempt = client.post(
        "/appointments",
        json={
            "service_id": 1,
            "client_name": "Outro Cliente",
            "client_contact": "outro@email.com",
            "appointment_date": future_date,
            "start_time": "13:00",
        },
    )
    assert conflict_attempt.status_code == 409
    assert conflict_attempt.json()["error_code"] == "TIME_SLOT_CONFLICT"


def test_fi03_timeout_during_service_listing(client):
    """
    FI-03 | Funcionalidade: RF01 (Consultar serviços)
    Ponto de injeção: ServiceRepository.list_all durante GET /services.
    Falha introduzida: TimeoutError simulando lentidão extrema / timeout na consulta ao banco.
    Comportamento esperado:
      - API responde HTTP 504 (SERVICE_TIMEOUT) de forma controlada.
      - Mensagem amigável e estruturada é retornada ao cliente.
      - Após a falha transiente, consultas subsequentes voltam a funcionar normalmente.
    """
    with patch.object(
        ServiceRepository,
        "list_all",
        side_effect=TimeoutError("Database query exceeded deadline"),
    ):
        response = client.get("/services")

    assert response.status_code == 504
    body = response.json()
    assert body["error_code"] == "SERVICE_TIMEOUT"
    assert "tempo limite" in body["message"].lower()

    # Verificar recuperação após falha transiente
    recovered = client.get("/services")
    assert recovered.status_code == 200
    assert len(recovered.json()) == 5


def test_fi04_failure_during_conflict_verification_fails_closed(
    client, db_session_factory, future_date
):
    """
    FI-04 | Funcionalidade: RF05 / RF02 (Verificação de disponibilidade e conflitos)
    Ponto de injeção: AppointmentRepository.find_active_by_date.
    Falha introduzida: SQLAlchemyError durante a verificação de agendamentos ativos.
    Comportamento esperado (Fail-Closed):
      - GET /appointments/availability responde HTTP 503 (não retorna falsos horários livres).
      - POST /appointments responde HTTP 503 e NÃO confirma o agendamento (preserva RN04 e RN07).
      - Nenhum agendamento novo é gravado no banco de dados.
    """
    # Cria um agendamento prévio para garantir estado inicial válido
    initial = client.post(
        "/appointments",
        json={
            "service_id": 1,
            "client_name": "Cliente Existente",
            "client_contact": "existente@email.com",
            "appointment_date": future_date,
            "start_time": "15:00",
        },
    )
    assert initial.status_code == 201

    with patch.object(
        AppointmentRepository,
        "find_active_by_date",
        side_effect=SQLAlchemyError("Connection reset during conflict check"),
    ):
        # 1) Consulta de disponibilidade falha de forma explícita
        avail_resp = client.get(
            "/appointments/availability",
            params={"service_id": 1, "date": future_date},
        )
        assert avail_resp.status_code == 503
        assert avail_resp.json()["error_code"] == "PERSISTENCE_FAILURE"

        # 2) Tentativa de agendamento no mesmo horário 15:00 NÃO pode burlar a verificação de conflito
        create_resp = client.post(
            "/appointments",
            json={
                "service_id": 1,
                "client_name": "Cliente Conflitante",
                "client_contact": "conflito@email.com",
                "appointment_date": future_date,
                "start_time": "15:00",
            },
        )
        assert create_resp.status_code == 503
        assert create_resp.json()["error_code"] == "PERSISTENCE_FAILURE"

    # Consistência garantida: apenas o 1 agendamento original existe no banco
    with db_session_factory() as verify_db:
        all_rows = verify_db.query(AppointmentModel).all()
        assert len(all_rows) == 1
        assert all_rows[0].client_name == "Cliente Existente"
