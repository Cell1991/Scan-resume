from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "Scan-Resume API"
    app_version: str = "0.2.0"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # OWASP File Upload Security Limits (aligned with frontend 10 MB limit)
    max_upload_size_bytes: int = 10 * 1024 * 1024  # 10 MB
    max_docx_uncompressed_bytes: int = 25 * 1024 * 1024  # 25 MB (Zip Bomb guard)
    max_docx_compression_ratio: float = 100.0
    max_pdf_pages: int = 10

    # OCR for image-only PDF pages, broken-encoding PDFs, and image uploads
    # Engine: "auto" (PP-OCRv5 neural -> Tesseract fallback), "ppocr", "vlm", "hybrid", or "tesseract"
    ocr_enabled: bool = True
    ocr_engine: str = "auto"
    ocr_models_dir: str = ""  # default: apps/api/models/ocr (auto-downloaded if missing & allowed)
    ocr_auto_download_models: bool = True
    ocr_languages: str = "tha+eng"
    ocr_dpi: int = 300
    ocr_min_chars_per_page: int = 50  # pages with less native text than this are OCR'd
    tessdata_dir: str = ""  # default: TESSDATA_PREFIX, then apps/api/tessdata

    # Optional Vision-LLM OCR (Gemini Vision / OpenAI Vision / Local Ollama Typhoon-OCR)
    ocr_vlm_base_url: str = ""  # e.g. http://localhost:11434/v1 for local Ollama typhoon-ocr1.5
    ocr_vlm_api_key: str = ""
    ocr_vlm_model: str = ""  # e.g. scb10x/typhoon-ocr1.5-3b or gemini-2.5-flash or gpt-4o-mini
    ocr_vlm_timeout_seconds: float = 45.0

    # LLM Critique Settings (optional — falls back to deterministic bullet critique if unset)
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Scan History SQLite Storage
    history_db_path: str = "data/scan_history.db"

    # External UAT Job Scoring AI (strictly UAT-only; PRD is blocked in client)
    job_score_enabled: bool = False
    job_score_base_url: str = "https://unicorn.manageai.co.th/job-score"
    job_score_api_key: str = ""
    job_score_timeout_seconds: float = 25.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
