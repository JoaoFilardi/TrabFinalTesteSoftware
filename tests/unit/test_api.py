from datetime import date, timedelta


def test_health_check(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_rf01_list_services(client):
    resp = client.get("/services")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 5
    first = data[0]
    assert {"id", "name", "description", "price", "duration_minutes"} <= set(first.keys())


def test_rf02_and_rf03_create_and_get_appointment(client, future_date):
    payload = {
        "service_id": 1,
        "client_name": "Ana Paula",
        "client_contact": "ana@email.com",
        "appointment_date": future_date,
        "start_time": "09:00",
    }
    created = client.post("/appointments", json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "CONFIRMED"
    assert body["start_time"].startswith("09:00")
    assert body["end_time"].startswith("09:30")

    fetched = client.get(f"/appointments/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["client_name"] == "Ana Paula"

    listed = client.get("/appointments")
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_rn01_reject_blank_client_fields(client, future_date):
    payload = {
        "service_id": 1,
        "client_name": "   ",
        "client_contact": "(11) 99999-0000",
        "appointment_date": future_date,
        "start_time": "10:00",
    }
    resp = client.post("/appointments", json=payload)
    assert resp.status_code == 422


def test_rn02_reject_unknown_service(client, future_date):
    payload = {
        "service_id": 999,
        "client_name": "Carlos",
        "client_contact": "11999990000",
        "appointment_date": future_date,
        "start_time": "10:00",
    }
    resp = client.post("/appointments", json=payload)
    assert resp.status_code == 404
    assert resp.json()["error_code"] == "SERVICE_NOT_FOUND"


def test_rn03_reject_past_date(client):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    payload = {
        "service_id": 1,
        "client_name": "Carlos",
        "client_contact": "11999990000",
        "appointment_date": yesterday,
        "start_time": "10:00",
    }
    resp = client.post("/appointments", json=payload)
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "PAST_DATE_NOT_ALLOWED"


def test_rn04_and_rf05_conflict_and_availability(client, future_date):
    # Serviço 3 tem duração de 60 minutos (10:00 às 11:00)
    resp1 = client.post(
        "/appointments",
        json={
            "service_id": 3,
            "client_name": "Cliente 1",
            "client_contact": "11911112222",
            "appointment_date": future_date,
            "start_time": "10:00",
        },
    )
    assert resp1.status_code == 201

    # Tentativa conflitante parcial às 10:30 deve falhar (409)
    resp2 = client.post(
        "/appointments",
        json={
            "service_id": 1,
            "client_name": "Cliente 2",
            "client_contact": "11933334444",
            "appointment_date": future_date,
            "start_time": "10:30",
        },
    )
    assert resp2.status_code == 409
    assert resp2.json()["error_code"] == "TIME_SLOT_CONFLICT"

    # Consulta de disponibilidade deve listar 10:00 e 10:30 como ocupados
    avail = client.get(
        "/appointments/availability",
        params={"service_id": 1, "date": future_date},
    )
    assert avail.status_code == 200
    occupied = [slot[:5] for slot in avail.json()["occupied_slots"]]
    assert "10:00" in occupied
    assert "10:30" in occupied


def test_rf04_rn05_rn06_cancel_and_release_slot(client, future_date):
    created = client.post(
        "/appointments",
        json={
            "service_id": 1,
            "client_name": "João",
            "client_contact": "joao@email.com",
            "appointment_date": future_date,
            "start_time": "14:00",
        },
    ).json()

    cancelled = client.patch(f"/appointments/{created['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["cancelled_at"] is not None

    # RN05: segundo cancelamento deve ser rejeitado
    second_cancel = client.patch(f"/appointments/{created['id']}/cancel")
    assert second_cancel.status_code == 409
    assert second_cancel.json()["error_code"] == "APPOINTMENT_ALREADY_CANCELLED"

    # RN06: horário 14:00 deve estar liberado novamente
    rebooked = client.post(
        "/appointments",
        json={
            "service_id": 1,
            "client_name": "Maria",
            "client_contact": "maria@email.com",
            "appointment_date": future_date,
            "start_time": "14:00",
        },
    )
    assert rebooked.status_code == 201
