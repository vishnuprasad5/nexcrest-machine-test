from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field


class DeviceType(StrEnum):
    MOBILE = "mobile"
    LAPTOP = "laptop"
    PRINTER = "printer"


class TicketStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"


def reject_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("Value must not be blank")
    return value


NonBlankText = Annotated[str, AfterValidator(reject_blank)]
ComplaintText = Annotated[NonBlankText, Field(max_length=2000)]


class ComplaintRequest(BaseModel):
    complaint: ComplaintText


class CreateTicketRequest(ComplaintRequest):
    customer_name: NonBlankText
    customer_phone: NonBlankText


class AssignTicketRequest(BaseModel):
    assigned_to: Annotated[int, Field(gt=0)]


class UpdateTicketStatusRequest(BaseModel):
    status: TicketStatus
    resolution_note: NonBlankText | None = None
