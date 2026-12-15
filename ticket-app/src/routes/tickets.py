from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from ..dependencies import CurrentUser, Database
from ..models.ticket import Ticket
from ..repositories import tickets as ticket_repository
from ..schemas.tickets import (
    AssignTicketRequest,
    CreateTicketRequest,
    DeviceType,
    TicketStatus,
    UpdateTicketStatusRequest,
)
from ..services import tickets as ticket_service
from ..services.tickets import CreatedTicket


router = APIRouter(prefix="/tickets", tags=["tickets"])
TicketId = Annotated[int, Path(gt=0)]


@router.post("", status_code=201)
def create_ticket(payload: CreateTicketRequest, db: Database, user: CurrentUser) -> CreatedTicket:
    return ticket_service.create(db, user, payload)


@router.get("")
def list_tickets(
    db: Database,
    user: CurrentUser,
    status: TicketStatus | None = None,
    device_type: DeviceType | None = None,
) -> list[Ticket]:
    return ticket_repository.find_visible(db, user, status=status, device_type=device_type)


@router.get("/{id}")
def get_ticket(id: TicketId, db: Database, user: CurrentUser) -> Ticket:
    return ticket_service.get_visible(db, user, id)


@router.patch("/{id}/assign")
def assign_ticket(id: TicketId, payload: AssignTicketRequest, db: Database, user: CurrentUser) -> Ticket:
    return ticket_service.assign(db, user, id, payload.assigned_to)


@router.post("/{id}/suggest")
def suggest_for_ticket(id: TicketId, db: Database, user: CurrentUser) -> None:
    ticket_service.get_visible(db, user, id)
    raise HTTPException(501, "Repair guidance will be added in the RAG milestone.")


@router.patch("/{id}/status")
def update_ticket_status(
    id: TicketId, payload: UpdateTicketStatusRequest, db: Database, user: CurrentUser
) -> Ticket:
    return ticket_service.change_status(db, user, id, payload)
