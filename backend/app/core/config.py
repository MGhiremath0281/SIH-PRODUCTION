
from pydantic import AnyUrl
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "NIA UFDR AI Tool - Phase 1"
    API_V1_PREFIX: str = "/api/v1"

    # Just keep this as a plain string, not AnyUrl
    DATABASE_URL: str = "postgresql+psycopg2://postgres:Next%40123@localhost:5432/new_ufdr"
    
    # For JWT / security
    SECRET_KEY: str = "X9tNMGmX4j4uWn25pGi1Qb6sUO+vp6jJXb6LjIVuA0Q="
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8  # 8 hours

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
