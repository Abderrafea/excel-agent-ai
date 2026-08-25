import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from api.routers import alerts, analysis, annotations, conversations, files, reports
from database import (
    DatabaseUnavailableError,
    database_session,
    initialize_database,
)


API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(_app):
    initialize_database()
    yield


app = FastAPI(
    title="API Agent Excel",
    description=(
        "API REST pour importer des fichiers Excel, interroger l'agent, "
        "conserver les conversations et exploiter les analyses avancees."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:4200,http://127.0.0.1:4200",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(DatabaseUnavailableError)
async def database_error_handler(_request: Request, error: DatabaseUnavailableError):
    return JSONResponse(
        status_code=503,
        content={"detail": str(error)},
    )


@app.get("/", tags=["Systeme"])
def api_information():
    return {
        "name": "API Agent Excel",
        "version": "1.0.0",
        "documentation": "/docs",
    }


@app.get(f"{API_PREFIX}/health", tags=["Systeme"])
def health_check():
    with database_session() as database:
        database.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "database": "ok",
        "groq_configured": bool(os.getenv("GROQ_API_KEY")),
    }


app.include_router(files.router, prefix=API_PREFIX)
app.include_router(conversations.router, prefix=API_PREFIX)
app.include_router(analysis.router, prefix=API_PREFIX)
app.include_router(alerts.router, prefix=API_PREFIX)
app.include_router(annotations.router, prefix=API_PREFIX)
app.include_router(reports.router, prefix=API_PREFIX)
