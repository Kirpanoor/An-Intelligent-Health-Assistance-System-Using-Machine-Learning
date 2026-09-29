from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.config import settings
from app.core.database import get_db
from app.schemas.health import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse, summary="System Health and Status Check")
def get_system_health(db: Session = Depends(get_db)):
    """
    Returns the operational status of the service, database connectivity,
    and active machine learning model metadata.
    """
    db_status = "connected"
    try:
        # Simple connectivity probe
        db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"unavailable ({str(e)})"

    return HealthResponse(
        status="healthy" if db_status == "connected" else "degraded",
        version="0.1.0",
        environment=settings.ENVIRONMENT,
        database=db_status,
        ml_model_version=settings.ML_MODEL_VERSION
    )
