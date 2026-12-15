from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm

from ..dependencies import Database
from ..repositories.users import create_session, find_by_username
from ..security import verify_password


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/token")
def issue_token(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Database):
    user = find_by_username(db, form.username)
    if user is None or not verify_password(form.password, user["password_hash"]):
        raise HTTPException(401, "Invalid username or password.", headers={"WWW-Authenticate": "Bearer"})
    return {"access_token": create_session(db, user["id"]), "token_type": "bearer"}
