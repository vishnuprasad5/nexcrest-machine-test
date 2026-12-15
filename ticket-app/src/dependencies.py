from sqlite3 import Connection
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from .db import connect
from .models.user import User
from .repositories.users import find_by_token

bearer_token = OAuth2PasswordBearer(tokenUrl="auth/token")


def get_db():
    with connect() as db:
        yield db


Database = Annotated[Connection, Depends(get_db, scope="function")]


def get_current_user(db: Database, token: Annotated[str, Depends(bearer_token)]) -> User:
    user = find_by_token(db, token)
    if user is None:
        raise HTTPException(401, "Invalid or expired token.", headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
