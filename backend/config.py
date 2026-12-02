from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_embed_model: str = "gemini-embedding-001"
    answer_provider: Literal["gemini", "groq"] = "gemini"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    chroma_path: Path = Path("./data/chroma")
    max_upload_mb: int = 100
    max_pages: int = 100
    session_ttl_minutes: int = 60
    top_k: int = 4

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

