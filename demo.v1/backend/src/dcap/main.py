from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from dcap.api.router import api_router
from dcap.api.routes.files import router as files_router
from dcap.core.settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router, prefix=settings.api_prefix)
    app.include_router(files_router, prefix="/api", tags=["files"])
    return app


app = create_app()
