class AgendaFacilException(Exception):
    """Exceção base para erros tratados pela API AgendaFácil."""

    def __init__(self, message: str, status_code: int, error_code: str):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code


class ServiceNotFoundError(AgendaFacilException):
    def __init__(self, service_id: int):
        super().__init__(
            message=f"Serviço com ID {service_id} não foi encontrado.",
            status_code=404,
            error_code="SERVICE_NOT_FOUND",
        )


class AppointmentNotFoundError(AgendaFacilException):
    def __init__(self, appointment_id: int):
        super().__init__(
            message=f"Agendamento com ID {appointment_id} não foi encontrado.",
            status_code=404,
            error_code="APPOINTMENT_NOT_FOUND",
        )


class PastDateError(AgendaFacilException):
    def __init__(self):
        super().__init__(
            message="Não são permitidos agendamentos para datas ou horários passados.",
            status_code=400,
            error_code="PAST_DATE_NOT_ALLOWED",
        )


class OutsideBusinessHoursError(AgendaFacilException):
    def __init__(self, opening: str, closing: str):
        super().__init__(
            message=(
                f"O agendamento deve iniciar e terminar dentro do horário de "
                f"funcionamento ({opening} às {closing})."
            ),
            status_code=400,
            error_code="OUTSIDE_BUSINESS_HOURS",
        )


class TimeSlotConflictError(AgendaFacilException):
    def __init__(self):
        super().__init__(
            message="O horário solicitado não está disponível devido a um conflito com outro agendamento ativo.",
            status_code=409,
            error_code="TIME_SLOT_CONFLICT",
        )


class AlreadyCancelledError(AgendaFacilException):
    def __init__(self, appointment_id: int):
        super().__init__(
            message=f"O agendamento {appointment_id} já se encontra cancelado.",
            status_code=409,
            error_code="APPOINTMENT_ALREADY_CANCELLED",
        )


class PersistenceFailureError(AgendaFacilException):
    def __init__(self, operation: str = "acesso aos dados"):
        super().__init__(
            message=(
                f"Falha temporária durante {operation}. "
                "A operação foi revertida para manter a consistência dos dados. Tente novamente."
            ),
            status_code=503,
            error_code="PERSISTENCE_FAILURE",
        )


class ServiceTimeoutError(AgendaFacilException):
    def __init__(self, operation: str = "consulta"):
        super().__init__(
            message=(
                f"Tempo limite excedido ao realizar {operation}. "
                "Tente novamente em alguns instantes."
            ),
            status_code=504,
            error_code="SERVICE_TIMEOUT",
        )
