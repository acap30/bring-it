from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import register_error_handlers
from app.api.routes import auth, health, rooms, users
from app.core.config import get_settings
from app.infrastructure.database.engine import dispose_engine
from app.infrastructure.database.migrations import ensure_schema_up_to_date


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Tests manage their own database (see tests/conftest.py).
    settings = get_settings()
    if settings.environment != "test" and not settings.skip_schema_check:
        ensure_schema_up_to_date()
    yield
    dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(rooms.router)
    return app


app = create_app()
