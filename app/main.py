from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db, init_db, seed_default_services
from app.exceptions import AgendaFacilException
from app.repositories import AppointmentRepository, ServiceRepository
from app.schemas import (
    AppointmentCreateRequest,
    AppointmentResponse,
    AvailabilityResponse,
    ErrorResponse,
    ServiceResponse,
)
from app.services import AgendaFacilService


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_default_services(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="AgendaFácil API",
    description=(
        "API REST para gerenciamento simplificado de agendamentos de serviços — "
        "Trabalho Final de Teste de Software (BDD, Fault Injection e Teste de Desempenho)."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


def get_service_repository(db: Session = Depends(get_db)) -> ServiceRepository:
    return ServiceRepository(db)


def get_appointment_repository(db: Session = Depends(get_db)) -> AppointmentRepository:
    return AppointmentRepository(db)


def get_agenda_service(
    service_repo: ServiceRepository = Depends(get_service_repository),
    appointment_repo: AppointmentRepository = Depends(get_appointment_repository),
) -> AgendaFacilService:
    return AgendaFacilService(service_repo=service_repo, appointment_repo=appointment_repo)


@app.exception_handler(AgendaFacilException)
async def agendafacil_exception_handler(_: Request, exc: AgendaFacilException):
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(error_code=exc.error_code, message=exc.message).model_dump(),
    )


@app.exception_handler(TimeoutError)
async def timeout_exception_handler(_: Request, __: TimeoutError):
    return JSONResponse(
        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        content=ErrorResponse(
            error_code="SERVICE_TIMEOUT",
            message="Tempo limite excedido ao processar a solicitação. Tente novamente.",
        ).model_dump(),
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(_: Request, __: SQLAlchemyError):
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content=ErrorResponse(
            error_code="PERSISTENCE_FAILURE",
            message="Serviço de persistência temporariamente indisponível. Tente novamente.",
        ).model_dump(),
    )


@app.exception_handler(Exception)
async def generic_exception_handler(_: Request, __: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            error_code="INTERNAL_SERVER_ERROR",
            message="Ocorreu um erro interno inesperado ao processar a solicitação.",
        ).model_dump(),
    )


@app.get("/health", tags=["Saúde"])
def health_check():
    """Verifica se a API está operacional."""
    return {"status": "ok", "service": "AgendaFácil API"}


@app.get(
    "/services",
    response_model=list[ServiceResponse],
    tags=["Serviços (RF01)"],
    summary="Consultar serviços disponíveis",
)
def list_services(service: AgendaFacilService = Depends(get_agenda_service)):
    return service.list_services()


@app.get(
    "/services/{service_id}",
    response_model=ServiceResponse,
    responses={404: {"model": ErrorResponse}},
    tags=["Serviços (RF01)"],
    summary="Consultar um serviço específico",
)
def get_service(service_id: int, service: AgendaFacilService = Depends(get_agenda_service)):
    return service.get_service(service_id)


@app.post(
    "/appointments",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    tags=["Agendamentos (RF02-RF05)"],
    summary="Realizar um novo agendamento",
)
def create_appointment(
    payload: AppointmentCreateRequest,
    service: AgendaFacilService = Depends(get_agenda_service),
):
    return service.create_appointment(payload)


@app.get(
    "/appointments",
    response_model=list[AppointmentResponse],
    tags=["Agendamentos (RF02-RF05)"],
    summary="Consultar agendamentos cadastrados",
)
def list_appointments(
    status_filter: str | None = Query(default=None, alias="status", description="Filtrar por status (CONFIRMED ou CANCELLED)."),
    appointment_date: date | None = Query(default=None, alias="date", description="Filtrar por data (YYYY-MM-DD)."),
    service: AgendaFacilService = Depends(get_agenda_service),
):
    return service.list_appointments(status=status_filter, appointment_date=appointment_date)


@app.get(
    "/appointments/availability",
    response_model=AvailabilityResponse,
    responses={404: {"model": ErrorResponse}},
    tags=["Agendamentos (RF02-RF05)"],
    summary="Consultar disponibilidade de horários",
)
def check_availability(
    service_id: int = Query(..., gt=0, description="ID do serviço desejado."),
    target_date: date = Query(..., alias="date", description="Data para verificação (YYYY-MM-DD)."),
    service: AgendaFacilService = Depends(get_agenda_service),
):
    return service.check_availability(service_id=service_id, target_date=target_date)


@app.get(
    "/appointments/{appointment_id}",
    response_model=AppointmentResponse,
    responses={404: {"model": ErrorResponse}},
    tags=["Agendamentos (RF02-RF05)"],
    summary="Consultar um agendamento específico",
)
def get_appointment(
    appointment_id: int,
    service: AgendaFacilService = Depends(get_agenda_service),
):
    return service.get_appointment(appointment_id)


@app.patch(
    "/appointments/{appointment_id}/cancel",
    response_model=AppointmentResponse,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    tags=["Agendamentos (RF02-RF05)"],
    summary="Cancelar um agendamento existente",
)
def cancel_appointment(
    appointment_id: int,
    service: AgendaFacilService = Depends(get_agenda_service),
):
    return service.cancel_appointment(appointment_id)
