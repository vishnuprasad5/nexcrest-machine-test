from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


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
    model_config = ConfigDict(json_schema_extra={"examples": [{"staff_username": "staff1"}]})

    assigned_to: Annotated[int, Field(gt=0, description="Staff ID from GET /staff")] | None = None
    staff_username: NonBlankText | None = Field(default=None, description="Staff username from GET /staff")

    @model_validator(mode="after")
    def require_one_staff_identifier(self):
        if (self.assigned_to is None) == (self.staff_username is None):
            raise ValueError("Provide exactly one of assigned_to or staff_username.")
        return self


class UpdateTicketStatusRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{}]})

    status: TicketStatus | None = None
    resolution_note: NonBlankText | None = None
