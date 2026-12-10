from datetime import date, datetime, time, timedelta

from app.config import CLOSING_TIME, OPENING_TIME, SLOT_STEP_MINUTES
from app.exceptions import (
    AlreadyCancelledError,
    AppointmentNotFoundError,
    OutsideBusinessHoursError,
    PastDateError,
    ServiceNotFoundError,
    TimeSlotConflictError,
)
from app.models import AppointmentModel, AppointmentStatus, ServiceModel
from app.repositories import AppointmentRepository, ServiceRepository
from app.schemas import (
    AppointmentCreateRequest,
    AppointmentResponse,
    AvailabilityResponse,
    AvailabilitySlot,
    ServiceResponse,
)


def _to_appointment_response(model: AppointmentModel) -> AppointmentResponse:
    return AppointmentResponse(
        id=model.id,
        service_id=model.service_id,
        service_name=model.service.name if model.service else "",
        client_name=model.client_name,
        client_contact=model.client_contact,
        appointment_date=model.appointment_date,
        start_time=model.start_time,
        end_time=model.end_time,
        status=model.status,
        created_at=model.created_at,
        cancelled_at=model.cancelled_at,
    )


def _intervals_overlap(start_a: time, end_a: time, start_b: time, end_b: time) -> bool:
    """Retorna True se dois intervalos [start_a, end_a) e [start_b, end_b) se sobrepõem."""
    return start_a < end_b and end_a > start_b


class AgendaFacilService:
    """Regras de negócio do sistema AgendaFácil (RF01-RF05, RN01-RN07)."""

    def __init__(
        self,
        service_repo: ServiceRepository,
        appointment_repo: AppointmentRepository,
    ):
        self.service_repo = service_repo
        self.appointment_repo = appointment_repo

    # RF01 - Consultar serviços disponíveis
    def list_services(self) -> list[ServiceResponse]:
        services = self.service_repo.list_all()
        return [ServiceResponse.model_validate(s) for s in services]

    def get_service(self, service_id: int) -> ServiceResponse:
        service = self.service_repo.get_by_id(service_id)
        if not service:
            raise ServiceNotFoundError(service_id)
        return ServiceResponse.model_validate(service)

    # RF02 - Realizar agendamento (RN01, RN02, RN03, RN04, RN07)
    def create_appointment(
        self,
        payload: AppointmentCreateRequest,
        now: datetime | None = None,
    ) -> AppointmentResponse:
        current_dt = now or datetime.now()

        # RN02: Somente serviços previamente cadastrados podem ser agendados
        service: ServiceModel | None = self.service_repo.get_by_id(payload.service_id)
        if not service:
            raise ServiceNotFoundError(payload.service_id)

        # RN03: Não devem ser permitidos agendamentos para datas/horários passados
        requested_start_dt = datetime.combine(payload.appointment_date, payload.start_time)
        if requested_start_dt < current_dt:
            raise PastDateError()

        # Cálculo de término considerando a duração do serviço + validação de expediente
        requested_end_dt = requested_start_dt + timedelta(minutes=service.duration_minutes)
        opening_dt = datetime.combine(payload.appointment_date, OPENING_TIME)
        closing_dt = datetime.combine(payload.appointment_date, CLOSING_TIME)
        if requested_start_dt < opening_dt or requested_end_dt > closing_dt:
            raise OutsideBusinessHoursError(
                OPENING_TIME.strftime("%H:%M"), CLOSING_TIME.strftime("%H:%M")
            )

        end_time = requested_end_dt.time()

        # RN04 / RF05: Verificar conflitos entre agendamentos ativos considerando duração
        active_appointments = self.appointment_repo.find_active_by_date(payload.appointment_date)
        for existing in active_appointments:
            if _intervals_overlap(
                payload.start_time, end_time, existing.start_time, existing.end_time
            ):
                raise TimeSlotConflictError()

        # RN07: Confirmar somente após todas as validações concluídas
        new_appointment = AppointmentModel(
            service_id=service.id,
            client_name=payload.client_name,
            client_contact=payload.client_contact,
            appointment_date=payload.appointment_date,
            start_time=payload.start_time,
            end_time=end_time,
            status=AppointmentStatus.CONFIRMED.value,
        )
        new_appointment.service = service
        persisted = self.appointment_repo.create(new_appointment)
        return _to_appointment_response(persisted)

    # RF03 - Consultar agendamentos cadastrados
    def list_appointments(
        self,
        status: str | None = None,
        appointment_date: date | None = None,
    ) -> list[AppointmentResponse]:
        items = self.appointment_repo.list_all(status=status, appointment_date=appointment_date)
        return [_to_appointment_response(item) for item in items]

    def get_appointment(self, appointment_id: int) -> AppointmentResponse:
        item = self.appointment_repo.get_by_id(appointment_id)
        if not item:
            raise AppointmentNotFoundError(appointment_id)
        return _to_appointment_response(item)

    # RF04 - Cancelar agendamento existente (RN05, RN06)
    def cancel_appointment(self, appointment_id: int) -> AppointmentResponse:
        appointment = self.appointment_repo.get_by_id(appointment_id)
        if not appointment:
            raise AppointmentNotFoundError(appointment_id)

        # RN05: Somente agendamentos existentes e ainda não cancelados podem ser cancelados
        if appointment.status == AppointmentStatus.CANCELLED.value:
            raise AlreadyCancelledError(appointment_id)

        # RN06: Ao atualizar status para CANCELLED, o horário volta a ficar disponível
        cancelled = self.appointment_repo.cancel(appointment)
        return _to_appointment_response(cancelled)

    # RF05 - Verificar disponibilidade de horários
    def check_availability(self, service_id: int, target_date: date) -> AvailabilityResponse:
        service = self.service_repo.get_by_id(service_id)
        if not service:
            raise ServiceNotFoundError(service_id)

        active_appointments = self.appointment_repo.find_active_by_date(target_date)

        slots: list[AvailabilitySlot] = []
        available_slots: list[time] = []
        occupied_slots: list[time] = []

        cursor = datetime.combine(target_date, OPENING_TIME)
        closing_dt = datetime.combine(target_date, CLOSING_TIME)
        duration = timedelta(minutes=service.duration_minutes)
        step = timedelta(minutes=SLOT_STEP_MINUTES)

        while cursor + duration <= closing_dt:
            slot_start = cursor.time()
            slot_end = (cursor + duration).time()
            has_conflict = any(
                _intervals_overlap(slot_start, slot_end, existing.start_time, existing.end_time)
                for existing in active_appointments
            )
            slots.append(
                AvailabilitySlot(
                    start_time=slot_start,
                    end_time=slot_end,
                    available=not has_conflict,
                )
            )
            if has_conflict:
                occupied_slots.append(slot_start)
            else:
                available_slots.append(slot_start)
            cursor += step

        return AvailabilityResponse(
            service_id=service.id,
            service_name=service.name,
            duration_minutes=service.duration_minutes,
            date=target_date,
            available_slots=available_slots,
            occupied_slots=occupied_slots,
            slots=slots,
        )
