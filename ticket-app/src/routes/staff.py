from fastapi import APIRouter
from pydantic import BaseModel

from ..dependencies import CurrentUser, Database
from ..repositories.users import list_staff
from ..services.tickets import require_admin


router = APIRouter(tags=["staff"])


class StaffMember(BaseModel):
    id: int
    username: str


@router.get("/staff", summary="List staff available for ticket assignment")
def get_staff(db: Database, user: CurrentUser) -> list[StaffMember]:
    require_admin(user)
    return [StaffMember(**dict(row)) for row in list_staff(db)]
