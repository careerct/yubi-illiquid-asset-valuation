from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = Field(default="sqlite:///./yubi_valuation.db", alias="DATABASE_URL")
    app_env: str = Field(default="development", alias="APP_ENV")
    cors_origins: str = Field(default="http://localhost:5173", alias="CORS_ORIGINS")
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
