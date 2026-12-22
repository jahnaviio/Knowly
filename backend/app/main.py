"""FastAPI application entry point and router registration."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.analytics import router as analytics_router
from .api.documents import router as documents_router
from .api.evaluation import router as evaluation_router
from .api.query import router as query_router
from .api.conversations import router as conversations_router
from .config import get_settings
from .persistence import AppPersistence
from .services import AppServices


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.settings = settings
    app.state.services = AppServices(settings)
    app.state.persistence = AppPersistence(settings.storage_dir / "knowly.db")
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Knowly", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:8501",
            "http://localhost:8501",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(documents_router, prefix="/api/documents", tags=["documents"])
    app.include_router(query_router, prefix="/api", tags=["query"])
    app.include_router(evaluation_router, prefix="/api/evaluation", tags=["evaluation"])
    app.include_router(analytics_router, prefix="/api", tags=["system"])
    app.include_router(conversations_router, prefix="/api/conversations", tags=["conversations"])
    return app


app = create_app()
