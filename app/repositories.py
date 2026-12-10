from datetime import date, datetime, timezone

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.exceptions import PersistenceFailureError, ServiceTimeoutError
from app.models import AppointmentModel, AppointmentStatus, ServiceModel


class ServiceRepository:
    """Camada de acesso a dados para serviços."""

    def __init__(self, db: Session):
        self.db = db

    def list_all(self) -> list[ServiceModel]:
        try:
            return self.db.query(ServiceModel).order_by(ServiceModel.id.asc()).all()
        except TimeoutError as exc:
            raise ServiceTimeoutError("consulta de serviços") from exc
        except SQLAlchemyError as exc:
            self.db.rollback()
            raise PersistenceFailureError("consulta de serviços") from exc

    def get_by_id(self, service_id: int) -> ServiceModel | None:
        try:
            return self.db.query(ServiceModel).filter(ServiceModel.id == service_id).first()
        except TimeoutError as exc:
            raise ServiceTimeoutError("consulta de serviço") from exc
        except SQLAlchemyError as exc:
            self.db.rollback()
            raise PersistenceFailureError("consulta de serviço") from exc


class AppointmentRepository:
    """Camada de acesso a dados para agendamentos."""

    def __init__(self, db: Session):
        self.db = db

    def list_all(
        self,
        status: str | None = None,
        appointment_date: date | None = None,
    ) -> list[AppointmentModel]:
        try:
            query = self.db.query(AppointmentModel).options(joinedload(AppointmentModel.service))
            if status:
                query = query.filter(AppointmentModel.status == status)
            if appointment_date:
                query = query.filter(AppointmentModel.appointment_date == appointment_date)
            return query.order_by(
                AppointmentModel.appointment_date.asc(),
                AppointmentModel.start_time.asc(),
            ).all()
        except TimeoutError as exc:
            raise ServiceTimeoutError("consulta de agendamentos") from exc
        except SQLAlchemyError as exc:
            self.db.rollback()
            raise PersistenceFailureError("consulta de agendamentos") from exc

    def get_by_id(self, appointment_id: int) -> AppointmentModel | None:
        try:
            return (
                self.db.query(AppointmentModel)
                .options(joinedload(AppointmentModel.service))
                .filter(AppointmentModel.id == appointment_id)
                .first()
            )
        except TimeoutError as exc:
            raise ServiceTimeoutError("consulta de agendamento") from exc
        except SQLAlchemyError as exc:
            self.db.rollback()
            raise PersistenceFailureError("consulta de agendamento") from exc

    def find_active_by_date(self, appointment_date: date) -> list[AppointmentModel]:
        try:
            return (
                self.db.query(AppointmentModel)
                .filter(
                    AppointmentModel.appointment_date == appointment_date,
                    AppointmentModel.status == AppointmentStatus.CONFIRMED.value,
                )
                .order_by(AppointmentModel.start_time.asc())
                .all()
            )
        except TimeoutError as exc:
            raise ServiceTimeoutError("verificação de conflitos de horário") from exc
        except SQLAlchemyError as exc:
            self.db.rollback()
            raise PersistenceFailureError("verificação de conflitos de horário") from exc

    def create(self, appointment: AppointmentModel) -> AppointmentModel:
        try:
            self.db.add(appointment)
            self.db.commit()
            self.db.refresh(appointment)
            return appointment
        except TimeoutError as exc:
            self.db.rollback()
            raise ServiceTimeoutError("persistência do agendamento") from exc
        except SQLAlchemyError as exc:
            self.db.rollback()
            raise PersistenceFailureError("persistência do agendamento") from exc

    def cancel(self, appointment: AppointmentModel) -> AppointmentModel:
        try:
            appointment.status = AppointmentStatus.CANCELLED.value
            appointment.cancelled_at = datetime.now(timezone.utc)
            self.db.add(appointment)
            self.db.commit()
            self.db.refresh(appointment)
            return appointment
        except TimeoutError as exc:
            self.db.rollback()
            raise ServiceTimeoutError("cancelamento do agendamento") from exc
        except SQLAlchemyError as exc:
            self.db.rollback()
            raise PersistenceFailureError("atualização de status no cancelamento") from exc
