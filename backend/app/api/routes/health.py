from fastapi import APIRouter

from app.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    settings = get_settings()
    active_providers = settings.active_verifier_providers
    return {
        "status": "ok",
        "phase": 4,
        "capabilities": {
            "gemini_configured": settings.has_gemini,
            "openai_configured": settings.has_openai,
            "deepseek_configured": settings.has_deepseek,
            "tavily_configured": settings.has_tavily,
            "gemini_model": settings.gemini_model,
            "openai_model": settings.openai_model,
            "deepseek_model": settings.deepseek_model,
            "ocr_engine": "rapidocr",
            "active_verifier_providers": active_providers,
            "active_verifier_count": len(active_providers),
            "retrieval_sources": settings.retrieval_sources,
            "cross_modal_consistency": True,
            "benchmark_suite": True,
        },
    }
