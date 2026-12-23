from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes.benchmark import router as benchmark_router
from app.api.routes.health import router as health_router
from app.api.routes.reports import router as reports_router
from app.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    settings.ensure_directories()

    app = FastAPI(
        title="TruthLens API",
        description="Claim-level multimodal auditability, cross-modal consistency, verification, and benchmark system for AI-generated finance reports.",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.mount(
        "/static/extracted",
        StaticFiles(directory=str(settings.extracted_dir)),
        name="extracted_assets",
    )

    app.include_router(health_router, prefix="/api")
    app.include_router(reports_router, prefix="/api")
    app.include_router(benchmark_router, prefix="/api")

    return app


app = create_app()
