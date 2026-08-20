import os
from typing import Optional
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Ensure .env is explicitly loaded with override=True
load_dotenv(dotenv_path=".env", override=True)


class Settings(BaseSettings):
    # LLM via OpenRouter
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "google/gemini-2.5-flash"

    # Embeddings via Google Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"

    # Qdrant Vector Store
    QDRANT_URL: str = "./qdrant_db"
    QDRANT_API_KEY: Optional[str] = None

    # Email Service
    EMAIL_MODE: str = "mock"  # "mock" or "smtp"
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    FROM_EMAIL: str = "sales@northstarhomes.com"
    SALES_TEAM_EMAIL: str = "sales@northstarhomes.com"

    # Booking Service
    BOOKING_MODE: str = "mock"

    # App Settings
    APP_BASE_URL: str = "http://localhost:8000"
    HUMAN_CALLBACK_SLA_MINUTES: int = 10
    DATABASE_URL: str = "sqlite:///./northstar_sales.db"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    def validate_required_keys(self):
        missing = []
        if not self.OPENROUTER_API_KEY or self.OPENROUTER_API_KEY.startswith("your_"):
            missing.append("OPENROUTER_API_KEY")
        if not self.GEMINI_API_KEY or self.GEMINI_API_KEY.startswith("your_"):
            missing.append("GEMINI_API_KEY")
        return missing


settings = Settings()
