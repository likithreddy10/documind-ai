from functools import lru_cache
import secrets
from pathlib import Path
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore', case_sensitive=False)
    environment: str = 'development'
    gemini_api_key: str = ''
    database_url: str = 'sqlite:///./data/documind.db'
    secret_key: str = ''
    access_token_expire_minutes: int = Field(default=30, ge=5, le=1440)
    frontend_url: str = 'http://localhost:3000'
    backend_url: str = 'http://localhost:8000'
    upload_dir: Path = Path('./data/uploads')
    max_file_size_mb: int = Field(default=20, ge=1, le=100)
    top_k: int = Field(default=5, ge=1, le=20)
    chunk_size: int = Field(default=500, ge=50, le=2000)
    chunk_overlap: int = Field(default=100, ge=0)
    relevance_threshold: float = Field(default=0.35, ge=-1, le=1)
    embedding_model: str = 'BAAI/bge-small-en-v1.5'
    embedding_cache_dir: str = './data/model-cache'
    cookie_secure: bool = False
    smtp_host: str = ''
    smtp_port: int = 587
    smtp_username: str = ''
    smtp_password: str = ''
    smtp_from: str = ''
    reset_mailbox_dir: str = ''

    @model_validator(mode='after')
    def validate_settings(self):
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError('CHUNK_OVERLAP must be smaller than CHUNK_SIZE')
        if self.environment == 'production' and (len(self.secret_key) < 32 or not self.cookie_secure):
            raise ValueError('Production requires a SECRET_KEY of at least 32 characters and COOKIE_SECURE=true')
        if not self.secret_key:
            self.secret_key = secrets.token_urlsafe(48)
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
