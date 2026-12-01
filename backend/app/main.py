"""MigrationIQ FastAPI application entry point."""

import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    analysis,
    assistant,
    changelog,
    llm_routes,
    migration,
    reports,
    repository,
    settings as settings_routes,
    testing,
    upload,
)
from app.config import get_settings
from app.database.db import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
app_settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app_settings.ensure_directories()
    init_db()
    yield


app = FastAPI(
    title="MigrationIQ API",
    description="The Self-Healing API Migration Agent",
    version=app_settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router)
app.include_router(repository.router)
app.include_router(changelog.router)
app.include_router(analysis.router)
app.include_router(migration.router)
app.include_router(testing.router)
app.include_router(reports.router)
app.include_router(settings_routes.router)
app.include_router(llm_routes.router)
app.include_router(assistant.router)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": app_settings.APP_NAME,
        "version": app_settings.APP_VERSION,
        "environment": app_settings.ENVIRONMENT,
    }


@app.websocket("/ws/migration/{migration_id}")
async def migration_progress_ws(websocket: WebSocket, migration_id: str):
    await websocket.accept()
    websocket._loop = asyncio.get_running_loop()  # type: ignore[attr-defined]
    migration.ws_connections.setdefault(migration_id, []).append(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        conns = migration.ws_connections.get(migration_id, [])
        if websocket in conns:
            conns.remove(websocket)
