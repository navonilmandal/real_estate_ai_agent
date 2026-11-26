import os
from typing import Optional
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Ensure .env is explicitly loaded with override=True
load_dotenv(dotenv_path=".env", override=True)


class Settings(BaseSettings):
    # LLM via OpenRouter
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "nvidia/nemotron-3.5-super-vl:free"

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

    # Admin Authentication
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "NorthstarAdmin@2026"
    ADMIN_SECRET_KEY: str = "northstar-secret-key-for-admin-jwt-2026-very-secure-32bytes"
    ADMIN_TOKEN_EXPIRE_MINUTES: int = 480

    # Voice Ecosystem (STT & TTS)
    GROQ_API_KEY: str = ""
    GROQ_STT_MODEL: str = "whisper-large-v3-turbo"
    OPENROUTER_TTS_MODEL: str = "heygen/heygen-voice-1-turbo:free"
    OPENROUTER_TTS_VOICE: str = "gareth"
    VOICE_ENABLED: bool = True
    VOICE_MAX_AUDIO_SIZE_MB: int = 20
    VOICE_MAX_DURATION_SECONDS: int = 60
    VOICE_REQUEST_TIMEOUT: int = 60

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
