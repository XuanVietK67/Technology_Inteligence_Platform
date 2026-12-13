"""FastAPI application and database health endpoint."""

from typing import Literal

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from techintel import db
from techintel.api.documents import router as documents_router
from techintel.api.trending import router as trending_router

app = FastAPI(title="Technology Intelligence Platform", version="0.1.0")
app.include_router(documents_router)
app.include_router(trending_router)


class HealthResponse(BaseModel):
    status: Literal["ok", "error"]


@app.get(
    "/health",
    response_model=HealthResponse,
    responses={503: {"model": HealthResponse, "description": "Database unavailable"}},
)
def health() -> HealthResponse | JSONResponse:
    try:
        with db.SessionLocal() as session:
            session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content=HealthResponse(status="error").model_dump(),
        )
    return HealthResponse(status="ok")
