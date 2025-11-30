from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # --------------------------------------------------------
    # Project Information
    # --------------------------------------------------------
    PROJECT_NAME: str = "NIA UFDR AI Tool - Phase 1"
    API_V1_PREFIX: str = "/api/v1"

    # --------------------------------------------------------
    # DATABASE (HARDCODED)
    # --------------------------------------------------------
    DATABASE_URL: str = "postgresql+psycopg2://postgres:Next%40123@localhost:5432/backup"
    # --------------------------------------------------------
    # GOOGLE GEMINI API KEY (HARDCODED)
    # --------------------------------------------------------
    GOOGLE_API_KEY: str = "AIzaSyBXv_I890CXl78a-_h0cFo1NYMvyS3XeEc"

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
    # Pydantic Settings (ENV DISABLED)
    # --------------------------------------------------------
    model_config = SettingsConfigDict(
        env_file=None,         
        extra="ignore",        # Ignore any extra keys
        case_sensitive=False
    )


# Global settings instance
settings = Settings()
