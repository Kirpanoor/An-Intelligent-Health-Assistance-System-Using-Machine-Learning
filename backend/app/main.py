from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.core.database import Base, engine, ensure_schema_compatibility, seed_demo_doctor
from app.api.v1.api import api_router

# Import all models so SQLAlchemy registers them before create_all
import app.models  # noqa: F401

# Initialize database tables, schema compatibility, and demo seed data
Base.metadata.create_all(bind=engine)
ensure_schema_compatibility(engine)
seed_demo_doctor(engine)


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Research and educational healthcare-assistance platform combining "
        "accessible smartphone-based skin screening, structured symptoms, "
        "deterministic safety guardrails, and clinical doctor review."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

# CORS Middleware for modern single-page applications
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API v1 Router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", tags=["Root"])
def root_status():
    """
    Root entry point verifying service status and linking to API documentation.
    """
    return {
        "name": settings.APP_NAME,
        "status": "online",
        "api_documentation": "/docs",
        "health_endpoint": f"{settings.API_V1_STR}/health",
        "disclaimer": (
            "This software is an academic research prototype. It does not provide "
            "definitive medical diagnoses or prescriptions. Seek professional medical care."
        )
    }
