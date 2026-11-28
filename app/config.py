from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 8000
    SESSION_SECRET_KEY: str = Field(default="change-me-session-secret-key-32-bytes-long")
    TOKEN_ENCRYPTION_KEY: str = Field(default="")

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-20b"

    X_CLIENT_ID: str = ""
    X_CLIENT_SECRET: str = ""
    X_REDIRECT_URI: str = "http://127.0.0.1:8000/auth/x/callback"

    YOUTUBE_CLIENT_SECRETS_FILE: str = "client_secrets.json"
    YOUTUBE_REDIRECT_URI: str = "http://127.0.0.1:8000/auth/youtube/callback"

    FACEBOOK_APP_ID: str = ""
    FACEBOOK_APP_SECRET: str = ""
    FACEBOOK_REDIRECT_URI: str = "http://localhost:8000/auth/facebook/callback"
    FACEBOOK_PAGE_ID: str = ""
    FACEBOOK_PAGE_ACCESS_TOKEN: str = ""

    INSTAGRAM_SESSION_ID: str | None = None
    INSTAGRAM_COOKIES_FILE: str = "cookies.txt"

    DATA_DIR: Path = BASE_DIR / "data"
    DB_PATH: Path = BASE_DIR / "data" / "app.db"

settings = Settings()
settings.DATA_DIR.mkdir(parents=True, exist_ok=True)

