from contextlib import asynccontextmanager

from fastapi import FastAPI

from .db import initialize
from .routes import auth, predictions, staff, tickets


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize()
    yield


app = FastAPI(title="NexCrest Repair Service Desk", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(staff.router)
app.include_router(tickets.router)
app.include_router(predictions.router)
