from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field
from app.models.user import UserRole


class UserRegister(BaseModel):
    """
    Schema for user account registration.
    """
    email: EmailStr = Field(..., description="Unique email address")
    password: str = Field(..., min_length=8, description="Password meeting complexity requirements")
    full_name: str = Field(..., min_length=2, max_length=255, description="Full name of user")
    role: UserRole = Field(default=UserRole.PATIENT, description="Account role: PATIENT, DOCTOR, or ADMIN")
    
    # Doctor-specific registration fields
    license_number: Optional[str] = Field(None, description="Required for DOCTOR role")
    specialization: Optional[str] = Field("Dermatology", description="Specialization for DOCTOR role")
    clinic_name: Optional[str] = Field(None, description="Clinic affiliation")


class UserLogin(BaseModel):
    """
    Schema for user login credentials.
    """
    email: EmailStr = Field(..., description="Registered email address")
    password: str = Field(..., description="Account password")


class TokenResponse(BaseModel):
    """
    Schema returned upon successful authentication.
    """
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: str
    email: str
    full_name: str
    expires_in_minutes: int


class UserResponse(BaseModel):
    """
    Public profile information for an authenticated user.
    """
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    is_verified: bool
    created_at: str

    class Config:
        from_attributes = True


class PatientProfileUpdate(BaseModel):
    """
    Schema for patient profile edits.
    """
    date_of_birth: Optional[str] = Field(None, description="YYYY-MM-DD")
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: Optional[str] = None
    chronic_conditions: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None


class PatientProfileResponse(BaseModel):
    """
    Schema representing patient profile data.
    """
    id: str
    user_id: str
    full_name: str
    email: str
    date_of_birth: Optional[str] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: Optional[str] = None
    chronic_conditions: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    updated_at: str

    class Config:
        from_attributes = True


class DoctorProfileUpdate(BaseModel):
    """
    Schema for doctor profile updates.
    """
    specialization: Optional[str] = None
    clinic_name: Optional[str] = None
    clinic_address: Optional[str] = None


class DoctorProfileResponse(BaseModel):
    """
    Schema representing doctor profile details.
    """
    id: str
    user_id: str
    full_name: str
    email: str
    license_number: str
    specialization: str
    clinic_name: Optional[str] = None
    clinic_address: Optional[str] = None
    is_verified_by_admin: bool
    verification_notes: Optional[str] = None
    created_at: str

    class Config:
        from_attributes = True


class AdminDoctorVerifyRequest(BaseModel):
    """
    Admin action to approve or reject a doctor's verification status.
    """
    doctor_id: str
    is_verified: bool = Field(..., description="Approval status")
    verification_notes: Optional[str] = Field(None, description="Reason or notes regarding verification")
