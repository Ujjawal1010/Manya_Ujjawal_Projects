from pydantic import BaseSettings

class Settings(BaseSettings):
    MONGODB_URI: str
    DB_NAME: str
    PORT: int = 8000   # default if not provided

    class Config:
        env_file = ".env"   

settings = Settings()
