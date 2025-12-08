# app/core/config.py

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # --------------------------------------------------------
    # Project Information
    # --------------------------------------------------------
    PROJECT_NAME: str = "NIA UFDR AI Tool - Phase 1"
    API_V1_PREFIX: str = "/api/v1"

    # --------------------------------------------------------
    # DATABASE
    # --------------------------------------------------------
    # Using your provided connection string
    DATABASE_URL: str = "postgresql+psycopg2://postgres:Next%40123@localhost:5432/backup"

    # --------------------------------------------------------
    # GOOGLE GEMINI API KEY  (DIRECT, NO ENV)
    # --------------------------------------------------------
    GOOGLE_API_KEY: str = "AIzaSyAxUZqnQ5ti-ZN7EFtR6U0NZkbD3eJ6ltc"

    # --------------------------------------------------------
    # JWT / AUTH CONFIG
    # --------------------------------------------------------
    SECRET_KEY: str = "X9tNMGmX4j4uWn25pGi1Qb6sUO+vp6jJXb6LjIVuA0Q="
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8  # 8 hours

    # --------------------------------------------------------
    # CORS SETTINGS
    # --------------------------------------------------------
    BACKEND_CORS_ORIGINS: list[str] = [
        "http://localhost",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # --------------------------------------------------------
    # LOGGING
    # --------------------------------------------------------
    LOG_LEVEL: str = "INFO"

    # --------------------------------------------------------
    # NO ENV FILES, NO AUTO-LOADING
    # --------------------------------------------------------
    model_config = SettingsConfigDict(
        env_file=None,
        case_sensitive=False,
        extra="ignore"
    )


# GLOBAL SETTINGS INSTANCE
settings = Settings()