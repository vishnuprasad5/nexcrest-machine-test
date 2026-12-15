from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_path: Path = Path("service_desk.sqlite3")
    model_path: Path = Path("../m-task/device_classifier.joblib")


settings = Settings()
