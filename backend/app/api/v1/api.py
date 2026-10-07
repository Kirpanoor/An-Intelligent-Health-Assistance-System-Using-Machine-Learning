from fastapi import APIRouter
from app.api.v1.endpoints import health, assessments, auth, reviews

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(assessments.router, prefix="/assessments", tags=["Assessments & Safety"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication & RBAC"])
api_router.include_router(reviews.patient_router, prefix="/reviews", tags=["Patient Reviews & Referrals"])
api_router.include_router(reviews.doctor_router, prefix="/doctor/reviews", tags=["Doctor Reviews & Referrals"])

