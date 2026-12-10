from behave import given, then, when


def _load_services(context):
    resp = context.client.get("/services")
    assert resp.status_code == 200, f"Erro ao consultar serviços: {resp.text}"
    context.services_by_name = {item["name"]: item for item in resp.json()}


@given("que existem serviços cadastrados no sistema")
def step_services_exist(context):
    _load_services(context)
    assert len(context.services_by_name) >= 1


@given('que o serviço "{service_name}" está disponível na data futura padrão às "{hour}"')
def step_service_slot_available(context, service_name, hour):
    _load_services(context)
    service = context.services_by_name[service_name]
    resp = context.client.get(
        "/appointments/availability",
        params={"service_id": service["id"], "date": context.future_date},
    )
    assert resp.status_code == 200
    available = [slot[:5] for slot in resp.json()["available_slots"]]
    assert hour in available, f"Horário {hour} não está disponível: {available}"


@given('que existe um agendamento ativo para o serviço "{service_name}" na data futura padrão às "{hour}"')
def step_existing_active_appointment(context, service_name, hour):
    _load_services(context)
    service = context.services_by_name[service_name]
    resp = context.client.post(
        "/appointments",
        json={
            "service_id": service["id"],
            "client_name": "Cliente Inicial",
            "client_contact": "(11) 90000-0000",
            "appointment_date": context.future_date,
            "start_time": hour,
        },
    )
    assert resp.status_code == 201, f"Falha ao criar agendamento inicial: {resp.text}"
    context.last_appointment_id = resp.json()["id"]


@given('que existe um agendamento já cancelado para o serviço "{service_name}" na data futura padrão às "{hour}"')
def step_existing_cancelled_appointment(context, service_name, hour):
    step_existing_active_appointment(context, service_name, hour)
    resp = context.client.patch(f"/appointments/{context.last_appointment_id}/cancel")
    assert resp.status_code == 200
    assert resp.json()["status"] == "CANCELLED"


@when('o cliente "{client_name}" com contato "{contact}" solicita um agendamento para "{service_name}" na data futura padrão às "{hour}"')
def step_request_appointment_future(context, client_name, contact, service_name, hour):
    _load_services(context)
    service = context.services_by_name[service_name]
    context.last_response = context.client.post(
        "/appointments",
        json={
            "service_id": service["id"],
            "client_name": client_name,
            "client_contact": contact,
            "appointment_date": context.future_date,
            "start_time": hour,
        },
    )
    if context.last_response.status_code == 201:
        context.last_appointment_id = context.last_response.json()["id"]


@when('o cliente "{client_name}" com contato "{contact}" solicita um agendamento para "{service_name}" em uma data passada às "{hour}"')
def step_request_appointment_past(context, client_name, contact, service_name, hour):
    _load_services(context)
    service = context.services_by_name[service_name]
    context.last_response = context.client.post(
        "/appointments",
        json={
            "service_id": service["id"],
            "client_name": client_name,
            "client_contact": contact,
            "appointment_date": context.past_date,
            "start_time": hour,
        },
    )


@when('o cliente "{client_name}" com contato "{contact}" solicita um agendamento para o serviço de ID {service_id:d} na data futura padrão às "{hour}"')
def step_request_appointment_by_id(context, client_name, contact, service_id, hour):
    context.last_response = context.client.post(
        "/appointments",
        json={
            "service_id": service_id,
            "client_name": client_name,
            "client_contact": contact,
            "appointment_date": context.future_date,
            "start_time": hour,
        },
    )


@when("o cliente solicita o cancelamento desse agendamento")
def step_request_cancel(context):
    assert context.last_appointment_id is not None
    context.last_response = context.client.patch(
        f"/appointments/{context.last_appointment_id}/cancel"
    )


@then("o sistema deve responder com status HTTP {status_code:d}")
def step_verify_status_code(context, status_code):
    assert context.last_response.status_code == status_code, (
        f"Esperado HTTP {status_code}, obtido {context.last_response.status_code}: "
        f"{context.last_response.text}"
    )


@then('o agendamento deve ser confirmado com status "{expected_status}"')
@then('o agendamento deve ter o status atualizado para "{expected_status}"')
def step_verify_appointment_status(context, expected_status):
    body = context.last_response.json()
    assert body["status"] == expected_status, f"Status obtido: {body['status']}"


@then('o horário das "{hour}" não deve mais constar como disponível para "{service_name}" na data futura padrão')
def step_verify_slot_unavailable(context, hour, service_name):
    service = context.services_by_name[service_name]
    resp = context.client.get(
        "/appointments/availability",
        params={"service_id": service["id"], "date": context.future_date},
    )
    assert resp.status_code == 200
    available = [slot[:5] for slot in resp.json()["available_slots"]]
    assert hour not in available, f"Horário {hour} ainda consta como disponível!"


@then('o horário das "{hour}" deve voltar a ficar disponível para "{service_name}" na data futura padrão')
def step_verify_slot_available_again(context, hour, service_name):
    service = context.services_by_name[service_name]
    resp = context.client.get(
        "/appointments/availability",
        params={"service_id": service["id"], "date": context.future_date},
    )
    assert resp.status_code == 200
    available = [slot[:5] for slot in resp.json()["available_slots"]]
    assert hour in available, f"Horário {hour} não foi liberado: {available}"


@then('o código de erro retornado deve ser "{error_code}"')
def step_verify_error_code(context, error_code):
    body = context.last_response.json()
    assert body["error_code"] == error_code, f"Corpo retornado: {body}"


@then("a mensagem de erro deve informar que o horário não está disponível")
def step_verify_conflict_message(context):
    message = context.last_response.json()["message"].lower()
    assert "não está disponível" in message, f"Mensagem inesperada: {message}"


@then('outro cliente deve conseguir realizar um novo agendamento às "{hour}" na data futura padrão')
def step_verify_rebooking_succeeds(context, hour):
    service = context.services_by_name["Corte de Cabelo"]
    resp = context.client.post(
        "/appointments",
        json={
            "service_id": service["id"],
            "client_name": "Novo Cliente",
            "client_contact": "novo@email.com",
            "appointment_date": context.future_date,
            "start_time": hour,
        },
    )
    assert resp.status_code == 201, f"Falha ao reagendar horário liberado: {resp.text}"
    assert resp.json()["status"] == "CONFIRMED"
