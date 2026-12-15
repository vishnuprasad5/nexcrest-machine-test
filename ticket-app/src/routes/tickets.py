import json
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query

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
from ..services import rag, tickets as ticket_service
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
    return ticket_service.assign(db, user, id, payload)


@router.post("/{id}/suggest")
def suggest_for_ticket(id: TicketId, db: Database, user: CurrentUser) -> rag.Suggestion:
    ticket = ticket_service.get_visible(db, user, id)
    try:
        suggestion = rag.suggest(ticket)
    except rag.RagUnavailable as error:
        raise HTTPException(503, str(error)) from error
    ticket_service.save_changes(db, ticket, {
        "ai_suggestion": suggestion.ai_suggestion,
        "ai_sources": json.dumps(suggestion.ai_sources),
    })
    return suggestion


@router.patch("/{id}/status")
def update_ticket_status(
    id: TicketId,
    db: Database,
    user: CurrentUser,
    status: Literal[TicketStatus.IN_PROGRESS, TicketStatus.CLOSED] = Query(
        default=None, description="Select the new status. Include a resolution note in the body when closing."
    ),
    payload: UpdateTicketStatusRequest | None = None,
) -> Ticket:
    body_status = payload.status if payload else None
    if status is not None and body_status is not None and status != body_status:
        raise HTTPException(422, "The selected status and body status must match.")
    target_status = status or body_status
    if target_status is None:
        raise HTTPException(422, "Select a status or provide a status in the request body.")
    resolution_note = payload.resolution_note if payload else None
    return ticket_service.change_status(db, user, id, target_status, resolution_note)
