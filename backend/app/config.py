import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application configuration loaded from environment variables and .env file.
    Follows defense-in-depth: never hardcodes production secrets.
    """
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    APP_NAME: str = "Intelligent Health Assistance System"
    API_V1_STR: str = "/api/v1"
    
    # Server configuration
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    FRONTEND_ORIGIN: str = "http://localhost:5173"
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]
    
    # Security & Tokens
    SECRET_KEY: str = "insecure-dev-key-change-in-production-random-hex32"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    
    # Database
    DATABASE_URL: str = "sqlite:///./health_system.db"
    
    # File Storage
    UPLOAD_DIR: str = "./backend/uploads"
    MAX_UPLOAD_SIZE_MB: int = 15
    
    # Machine Learning & Safety Engine
    ML_MODEL_VERSION: str = "v0.1.0-baseline"
    ML_MODEL_PATH: str = "./ml/models/saved"
    CONFIDENCE_THRESHOLD_UNSURE: float = 0.60
    CONFIDENCE_THRESHOLD_HIGH: float = 0.85
    LAPLACIAN_BLUR_THRESHOLD: float = 80.0
    
    # Emergency / Referral Contacts
    EMERGENCY_CONTACT_PHONE: str = "911 / Local Emergency Services"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()

# Ensure uploads directory exists
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
