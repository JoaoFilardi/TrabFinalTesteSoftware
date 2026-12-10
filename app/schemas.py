from datetime import date, datetime, time
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Identificador único do serviço.")
    name: str = Field(..., description="Nome do serviço.")
    description: str = Field(..., description="Descrição detalhada do serviço.")
    price: float = Field(..., description="Preço do serviço em reais (R$).")
    duration_minutes: int = Field(..., description="Duração estimada do serviço em minutos.")


class AppointmentCreateRequest(BaseModel):
    service_id: int = Field(..., gt=0, description="ID do serviço previamente cadastrado.", examples=[1])
    client_name: str = Field(..., min_length=2, max_length=120, description="Nome completo do cliente.", examples=["Maria Silva"])
    client_contact: str = Field(..., min_length=5, max_length=120, description="Contato do cliente (telefone ou e-mail).", examples=["(11) 99999-8888"])
    appointment_date: date = Field(..., description="Data desejada para o agendamento (YYYY-MM-DD).", examples=["2026-12-20"])
    start_time: time = Field(..., description="Horário de início desejado (HH:MM).", examples=["10:00"])

    @field_validator("client_name", "client_contact")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("O campo não pode estar vazio ou conter apenas espaços.")
        return cleaned


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    service_name: str
    client_name: str
    client_contact: str
    appointment_date: date
    start_time: time
    end_time: time
    status: str
    created_at: datetime
    cancelled_at: datetime | None = None


class AvailabilitySlot(BaseModel):
    start_time: time
    end_time: time
    available: bool


class AvailabilityResponse(BaseModel):
    service_id: int
    service_name: str
    duration_minutes: int
    date: date
    available_slots: list[time]
    occupied_slots: list[time]
    slots: list[AvailabilitySlot]


class ErrorResponse(BaseModel):
    error_code: str
    message: str
