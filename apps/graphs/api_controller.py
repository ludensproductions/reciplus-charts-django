"""Endpoints de datos de gráficas — requieren sesión ya establecida.

El intercambio de credencial (JWT -> sesión) vive aparte, en
apps.graphs.auth_bridge_controller.
"""
from datetime import date

from ninja.errors import HttpError
from ninja_extra import ControllerBase, api_controller, http_get

from apps.graphs import consts as graphs_consts
from apps.graphs.auth import session_doctor_scope
from apps.graphs.service import GraphsService


def _parse_range(date_from: str | None, date_to: str | None) -> tuple[date | None, date | None]:
    """Convierte los query params a fechas; fechas mal formadas o rango invertido -> 422 (no 500)."""
    try:
        parsed_from = date.fromisoformat(date_from) if date_from else None
        parsed_to = date.fromisoformat(date_to) if date_to else None
    except ValueError:
        raise HttpError(422, graphs_consts.ERROR_INVALID_DATE)
    if parsed_from and parsed_to and parsed_from > parsed_to:
        raise HttpError(422, graphs_consts.ERROR_INVALID_DATE_RANGE)
    return parsed_from, parsed_to


@api_controller("", tags=["Graphs"], auth=None)
class GraphsController(ControllerBase):
    service = GraphsService()

    @http_get("/profits-and-losses", auth=None)
    def profits_and_losses(self, request, date_from: str | None = None, date_to: str | None = None):
        doctor_user_id = session_doctor_scope(request)
        parsed_from, parsed_to = _parse_range(date_from, date_to)
        return self.service.get_profits_and_losses(doctor_user_id=doctor_user_id, date_from=parsed_from, date_to=parsed_to)

    @http_get("/summary", auth=None)
    def summary(self, request, date_from: str | None = None, date_to: str | None = None):
        doctor_user_id = session_doctor_scope(request)
        parsed_from, parsed_to = _parse_range(date_from, date_to)
        return self.service.get_doctor_summary(doctor_user_id=doctor_user_id, date_from=parsed_from, date_to=parsed_to)
