from typing import Literal

from fastapi import HTTPException

from ..models.ticket import Ticket
from ..repositories import tickets, users
from ..schemas.tickets import TicketStatus
from .ticket_extraction import extract_fields


class CreatedTicket(Ticket):
    ai_mode: Literal["gemini", "rules_only"]
    warning: str | None


def require_admin(user):
    if user.role != "admin":
        raise HTTPException(403, "This operation requires an admin account.")


def get_visible(db, user, ticket_id):
    matches = tickets.find_visible(db, user, ticket_id=ticket_id)
    if not matches:
        raise HTTPException(404, "Ticket not found.")
    return matches[0]


def create(db, user, payload):
    require_admin(user)
    fields = extract_fields(payload.complaint)
    ticket = tickets.create(db, payload, fields)
    return CreatedTicket(**ticket.model_dump(), ai_mode=fields.ai_mode, warning=fields.warning)


def assign(db, user, ticket_id, payload):
    require_admin(user)
    ticket = get_visible(db, user, ticket_id)
    if payload.staff_username is not None:
        staff = users.find_by_username(db, payload.staff_username.strip())
    else:
        staff = users.find_by_id(db, payload.assigned_to)
    if staff is None:
        raise HTTPException(404, "Staff user not found.")
    if staff["role"] != "staff":
        raise HTTPException(422, "Assign the ticket to a staff account.")
    return save_changes(db, ticket, {"assigned_to": staff["id"]})


def change_status(db, user, ticket_id, status, resolution_note):
    ticket = get_visible(db, user, ticket_id)
    next_status = {
        TicketStatus.OPEN: TicketStatus.IN_PROGRESS,
        TicketStatus.IN_PROGRESS: TicketStatus.CLOSED,
    }.get(ticket.status)
    if status != next_status:
        raise HTTPException(422, f"Cannot move from {ticket.status} to {status}.")
    if status == TicketStatus.IN_PROGRESS and ticket.assigned_to is None:
        raise HTTPException(422, "Assign the ticket before starting work.")

    changes = {"status": status}
    if status == TicketStatus.CLOSED:
        if resolution_note is None:
            raise HTTPException(422, "A resolution note is required to close a ticket.")
        changes["resolution_note"] = resolution_note.strip()
    return save_changes(db, ticket, changes)


def save_changes(db, ticket, changes):
    updated = tickets.update(db, ticket, changes)
    if updated is None:
        raise HTTPException(409, "The ticket changed. Reload it and retry.")
    return updated
