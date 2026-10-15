from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import settings

# Database engine configuration with SQLite & PostgreSQL cross-compatibility
connect_args = {}
engine_kwargs = {
    "echo": settings.DEBUG and not settings.DATABASE_URL.startswith("sqlite")
}

if settings.DATABASE_URL.startswith("sqlite"):
    connect_args["check_same_thread"] = False
else:
    # Production PostgreSQL pool resiliency against dropped cloud connections
    engine_kwargs["pool_pre_ping"] = True
    engine_kwargs["pool_recycle"] = 300

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    **engine_kwargs
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def ensure_schema_compatibility(db_engine=engine) -> None:
    """
    Non-destructive schema verification and migration helper.
    Safely adds missing columns to existing database tables without
    dropping tables or losing existing records across SQLite and PostgreSQL.
    """
    try:
        from sqlalchemy import inspect, text
        inspector = inspect(db_engine)
        table_names = inspector.get_table_names()

        if "referrals" in table_names:
            columns = [col["name"] for col in inspector.get_columns("referrals")]
            with db_engine.begin() as conn:
                if "patient_consent" not in columns:
                    conn.execute(text("ALTER TABLE referrals ADD COLUMN patient_consent BOOLEAN NOT NULL DEFAULT TRUE"))
                if "professional_notes" not in columns:
                    conn.execute(text("ALTER TABLE referrals ADD COLUMN professional_notes TEXT"))
                if "patient_visible_notes" not in columns:
                    conn.execute(text("ALTER TABLE referrals ADD COLUMN patient_visible_notes TEXT"))
                if "recommended_action" not in columns:
                    conn.execute(text("ALTER TABLE referrals ADD COLUMN recommended_action TEXT"))
    except Exception:
        # Best-effort safety: never crash on startup if columns exist
        pass


DEMO_CLINICIANS = [
    {
        "email": "demo.doctor@health.internal",
        "full_name": "Dr. Sarah Mitchell, MD [DEMO]",
        "license_number": "MD-DERM-2026-991",
        "specialization": "Dermatology & Cutaneous Oncology",
        "clinic_name": "Metro Dermatology & Skin Surgery Center",
        "clinic_address": "Suite 400, Metro Health Pavilion, Medical District",
        "verification_notes": "[DEMO ACCOUNT] Synthetic demo clinician verified for presentation and testing.",
    },
    {
        "email": "demo.marcus@health.internal",
        "full_name": "Dr. Marcus Vance, MD [DEMO]",
        "license_number": "MD-DERM-2026-882",
        "specialization": "General Dermatology & Dermoscopy",
        "clinic_name": "University Medical Skin Clinic",
        "clinic_address": "Building B, University Health Plaza, Academic Center",
        "verification_notes": "[DEMO ACCOUNT] Synthetic demo clinician verified for presentation and testing.",
    },
    {
        "email": "demo.elena@health.internal",
        "full_name": "Dr. Elena Rostova, MD [DEMO]",
        "license_number": "MD-DERM-2026-773",
        "specialization": "Pediatric & Adolescent Dermatology",
        "clinic_name": "St. Jude Dermatology Associates",
        "clinic_address": "Suite 210, Harbor Health Center, Coastal District",
        "verification_notes": "[DEMO ACCOUNT] Synthetic demo clinician verified for presentation and testing.",
    },
]


def seed_demo_doctor(db_engine=engine) -> None:
    """
    Idempotent seeder for synthetic demo clinicians.
    Provisions clearly identified DEMO clinicians with varied specialties so that
    the referral selection and clinician review workflows can be demonstrated realistically.
    Ensures passwords are reset to Password123! and active/verified status is maintained.
    """
    try:
        from sqlalchemy.orm import Session
        from app.models.user import User, DoctorProfile, UserRole
        from app.core.security import hash_password

        session = Session(bind=db_engine)
        try:
            for spec in DEMO_CLINICIANS:
                user = session.query(User).filter(User.email == spec["email"]).first()
                if not user:
                    user = User(
                        email=spec["email"],
                        hashed_password=hash_password("Password123!"),
                        full_name=spec["full_name"],
                        role=UserRole.DOCTOR.value,
                        is_active=True,
                        is_verified=True,
                    )
                    session.add(user)
                    session.flush()

                    doctor_profile = DoctorProfile(
                        user_id=user.id,
                        license_number=spec["license_number"],
                        specialization=spec["specialization"],
                        clinic_name=spec["clinic_name"],
                        clinic_address=spec["clinic_address"],
                        is_verified_by_admin=True,
                        verification_notes=spec["verification_notes"],
                    )
                    session.add(doctor_profile)
                else:
                    # Guarantee password and status are always valid for demo login
                    user.hashed_password = hash_password("Password123!")
                    user.role = UserRole.DOCTOR.value
                    user.is_active = True
                    user.is_verified = True
                    user.full_name = spec["full_name"]

                    doc_profile = session.query(DoctorProfile).filter(DoctorProfile.user_id == user.id).first()
                    if not doc_profile:
                        doc_profile = DoctorProfile(
                            user_id=user.id,
                            license_number=spec["license_number"],
                            specialization=spec["specialization"],
                            clinic_name=spec["clinic_name"],
                            clinic_address=spec["clinic_address"],
                            is_verified_by_admin=True,
                            verification_notes=spec["verification_notes"],
                        )
                        session.add(doc_profile)
                    else:
                        doc_profile.is_verified_by_admin = True
                        doc_profile.license_number = spec["license_number"]
                        doc_profile.specialization = spec["specialization"]
                        doc_profile.clinic_name = spec["clinic_name"]
                        doc_profile.clinic_address = spec["clinic_address"]
                        doc_profile.verification_notes = spec["verification_notes"]

            session.commit()
        except Exception:
            session.rollback()
        finally:
            session.close()
    except Exception:
        pass


seed_demo_doctors = seed_demo_doctor


def get_db():
    """
    FastAPI dependency yielding a scoped database session.
    Automatically closes session upon request completion.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


