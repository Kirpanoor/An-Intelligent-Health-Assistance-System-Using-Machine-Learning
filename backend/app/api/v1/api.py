from fastapi import APIRouter
from app.api.v1.endpoints import health, assessments

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(assessments.router, prefix="/assessments", tags=["Assessments & Safety"])
