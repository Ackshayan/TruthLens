from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # API Keys & Models (3-LLM Verifier Panel)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-chat"

    # External Retrieval
    tavily_api_key: str = ""
    sec_user_agent: str = "TruthLensAudit/0.2 (contact@truthlens.local)"
    verification_timeout_seconds: float = 25.0
    max_evidence_per_claim: int = 5

    # Server
    cors_origins: str = "http://localhost:3000"

    # Storage paths
    data_dir: Path = BACKEND_DIR / "data"
    sample_data_dir: Path = BACKEND_DIR / "sample_data"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def extracted_dir(self) -> Path:
        return self.data_dir / "extracted"

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / "reports"

    @property
    def has_gemini(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def has_openai(self) -> bool:
        return bool(self.openai_api_key.strip())

    @property
    def has_deepseek(self) -> bool:
        return bool(self.deepseek_api_key.strip())

    @property
    def has_tavily(self) -> bool:
        return bool(self.tavily_api_key.strip())

    @property
    def active_verifier_providers(self) -> list[str]:
        providers: list[str] = []
        if self.has_gemini:
            providers.append("gemini")
        if self.has_openai:
            providers.append("openai")
        if self.has_deepseek:
            providers.append("deepseek")
        return providers

    @property
    def retrieval_sources(self) -> list[str]:
        sources: list[str] = []
        if self.has_tavily:
            sources.append("tavily")
        sources.extend(["sec_edgar", "wikipedia", "duckduckgo"])
        return sources

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [item.strip() for item in self.cors_origins.split(",") if item.strip()]
        return origins or ["http://localhost:3000"]

    def ensure_directories(self) -> None:
        for directory in (
            self.data_dir,
            self.uploads_dir,
            self.extracted_dir,
            self.reports_dir,
            self.sample_data_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
