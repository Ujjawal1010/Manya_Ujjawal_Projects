from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    MONGODB_URI: str
    DB_NAME: str
    PORT: int = 8000

    # Tell pydantic-settings to load .env
    model_config = SettingsConfigDict(env_file=".env")

# Single instance to import elsewhere
settings = Settings()
