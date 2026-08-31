from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "Insurance Policy & Claim Management System"
    API_V1_PREFIX: str = "/api/v1"

    SECRET_KEY: str = "SECRET_KEY@123"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7


    DATABASE_URL: str = "sqlite:///./insurance.db"

    UPLOAD_DIR: str = "./uploads"
    ALLOWED_EXTENSIONS: str = ".pdf,.jpg,.jpeg,.png,.doc,.docx"

    ALLOWED_ORIGINS: str = "*"
    RATE_LIMIT_PER_MINUTE: int = 120

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
