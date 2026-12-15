from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_path: Path = Path("service_desk.sqlite3")
    model_path: Path = Path("../ml-training/device_classifier.joblib")
    pinecone_api_key: SecretStr = SecretStr("")
    pinecone_index: str = "support-guides"
    pinecone_namespace: str = "support_docs"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_generation_model: str = "gemini-3.5-flash-lite"
    rag_timeout_seconds: float = Field(default=15, gt=0)
    rag_min_score: float = Field(default=0.35, ge=0, le=1)


settings = Settings()
