import re
from dataclasses import dataclass

from fastapi import HTTPException

from ..models.ticket import Priority, Ticket
from ..repositories import tickets, users
from ..schemas.tickets import DeviceType, TicketStatus


@dataclass(frozen=True)
class TicketFields:
    device_type: DeviceType
    issue_summary: str
    priority: Priority


class CreatedTicket(Ticket):
    ai_mode: str = "rules_only"
    warning: str = "Ticket fields were derived using basic rules."


DEVICE_PATTERNS = {
    DeviceType.MOBILE: r"\b(mobile|phone|smartphone|iphone|android|redmi|pixel)\b",
    DeviceType.LAPTOP: r"\b(laptop|notebook|macbook|thinkpad|chromebook)\b",
    DeviceType.PRINTER: r"\b(printer|print|printing|scanner)\b|\bpaper jam\b",
}
UNSUPPORTED = r"\b(washing machine|dishwasher|refrigerator|fridge|microwave|television|tablet)\b"
HIGH_PRIORITY = (
    r"\b(dead|swollen|bulging|liquid damage|water damage|liquid spill|water spill|"
    r"urgent|business critical|no power|not powering on)\b|won['’]t turn on"
)
MAJOR_FAILURE = (
    r"\b(charg\w*|network|wi-fi|wifi|offline|paper jam|printing|not detected|"
    r"faded|blank prints|overheat\w*|blue screen|touchscreen)\b"
)


def classify_complaint(complaint: str) -> TicketFields:
    text = " ".join(complaint.lower().split())
    devices = [device for device, pattern in DEVICE_PATTERNS.items() if re.search(pattern, text)]
    if not devices and re.search(UNSUPPORTED, text):
        raise HTTPException(422, "Unsupported device. Use a mobile phone, laptop, or printer.")
    if len(devices) != 1:
        raise HTTPException(422, "Please clarify which mobile phone, laptop, or printer needs repair.")

    priority = Priority.LOW
    if re.search(HIGH_PRIORITY, text):
        priority = Priority.HIGH
    elif re.search(MAJOR_FAILURE, text):
        priority = Priority.MEDIUM

    summary = " ".join(complaint.split())
    if len(summary) > 160:
        summary = summary[:157] + "..."
    return TicketFields(devices[0], summary, priority)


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
    ticket = tickets.create(db, payload, classify_complaint(payload.complaint))
    return CreatedTicket(**ticket.model_dump())


def assign(db, user, ticket_id, staff_id):
    require_admin(user)
    ticket = get_visible(db, user, ticket_id)
    staff = users.find_by_id(db, staff_id)
    if staff is None:
        raise HTTPException(404, "Staff user not found.")
    if staff["role"] != "staff":
        raise HTTPException(422, "Assign the ticket to a staff account.")
    return save_changes(db, ticket, {"assigned_to": staff_id})


def change_status(db, user, ticket_id, payload):
    ticket = get_visible(db, user, ticket_id)
    next_status = {
        TicketStatus.OPEN: TicketStatus.IN_PROGRESS,
        TicketStatus.IN_PROGRESS: TicketStatus.CLOSED,
    }.get(ticket.status)
    if payload.status != next_status:
        raise HTTPException(422, f"Cannot move from {ticket.status} to {payload.status}.")
    if payload.status == TicketStatus.IN_PROGRESS and ticket.assigned_to is None:
        raise HTTPException(422, "Assign the ticket before starting work.")

    changes = {"status": payload.status}
    if payload.status == TicketStatus.CLOSED:
        if payload.resolution_note is None:
            raise HTTPException(422, "A resolution note is required to close a ticket.")
        changes["resolution_note"] = payload.resolution_note.strip()
    return save_changes(db, ticket, changes)


def save_changes(db, ticket, changes):
    updated = tickets.update(db, ticket, changes)
    if updated is None:
        raise HTTPException(409, "The ticket changed. Reload it and retry.")
    return updated
