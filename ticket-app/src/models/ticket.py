from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel

from ..schemas.tickets import DeviceType, TicketStatus


class Priority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Ticket(BaseModel):
    id: int
    customer_name: str
    customer_phone: str
    raw_complaint: str
    device_type: DeviceType
    issue_summary: str
    priority: Priority
    status: TicketStatus
    assigned_to: int | None
    ai_suggestion: str | None
    ai_sources: list[str]
    resolution_note: str | None
    created_at: datetime
    updated_at: datetime
