import os
import json
from typing import List, Union, Any
from pydantic import field_validator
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
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    FRONTEND_ORIGIN: str = "http://localhost:5173"
    CORS_ORIGINS: Union[List[str], str] = [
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
    UPLOAD_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
    MAX_UPLOAD_SIZE_MB: int = 15
    
    # Machine Learning & Safety Engine
    ML_MODEL_VERSION: str = "v1.0.0-mobilenetv3s"
    ML_MODEL_PATH: str = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "ml", "models", "saved")
    CONFIDENCE_THRESHOLD_UNSURE: float = 0.60
    CONFIDENCE_THRESHOLD_HIGH: float = 0.85
    LAPLACIAN_BLUR_THRESHOLD: float = 80.0
    
    # Emergency / Referral Contacts
    EMERGENCY_CONTACT_PHONE: str = "911 / Local Emergency Services"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v: Any) -> str:
        if isinstance(v, str):
            # Render and Heroku default to postgres:// which SQLAlchemy 1.4+ rejects
            if v.startswith("postgres://"):
                return v.replace("postgres://", "postgresql://", 1)
        return str(v)

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Any) -> List[str]:
        origins: List[str] = []
        if isinstance(v, str):
            v_trimmed = v.strip()
            if v_trimmed.startswith("[") and v_trimmed.endswith("]"):
                try:
                    parsed = json.loads(v_trimmed)
                    if isinstance(parsed, list):
                        origins = [str(item).strip().rstrip("/") for item in parsed if item]
                except Exception:
                    origins = []
            if not origins:
                origins = [item.strip().rstrip("/") for item in v.split(",") if item.strip()]
        elif isinstance(v, (list, tuple, set)):
            origins = [str(item).strip().rstrip("/") for item in v if item]
        else:
            origins = [
                "http://localhost:5173",
                "http://127.0.0.1:5173",
                "http://localhost:3000",
            ]
        return origins

    @property
    def allowed_cors_origins(self) -> List[str]:
        """
        Returns sanitized, merged list of allowed origins.
        Merges FRONTEND_ORIGIN and CORS_ORIGINS while rejecting wildcard '*' in production.
        """
        result = list(self.CORS_ORIGINS) if isinstance(self.CORS_ORIGINS, list) else []
        if self.FRONTEND_ORIGIN:
            clean_fe = self.FRONTEND_ORIGIN.strip().rstrip("/")
            if clean_fe and clean_fe not in result:
                result.append(clean_fe)
        # Production security check
        if self.ENVIRONMENT.lower() == "production":
            result = [o for o in result if o != "*"]
        return result
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()

# Ensure uploads directory exists
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
