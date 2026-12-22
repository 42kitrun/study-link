from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import create_tables, default_engine
from app.quiz import router as quiz_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Make sure the tables exist before the first request
    create_tables(default_engine())
    yield


app = FastAPI(title="study-link", lifespan=lifespan)
app.include_router(quiz_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
