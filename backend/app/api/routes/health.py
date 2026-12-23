from fastapi import APIRouter

from app.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "phase": 1,
        "capabilities": {
            "gemini_configured": settings.has_gemini,
            "openai_configured": settings.has_openai,
            "deepseek_configured": settings.has_deepseek,
            "gemini_model": settings.gemini_model,
            "ocr_engine": "rapidocr",
        },
    }
