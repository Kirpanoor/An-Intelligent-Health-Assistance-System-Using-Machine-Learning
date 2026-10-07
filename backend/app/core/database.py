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


def seed_demo_doctor(db_engine=engine) -> None:
    """
    Idempotent seeder for the default synthetic demo clinician (Dr. Sarah Mitchell, MD).
    Ensures that for local presentation and review workflows, a verified active doctor profile
    is available without weakening the production security rule that only active,
    admin-verified clinicians appear in referral directories.
    """
    try:
        from sqlalchemy.orm import Session
        from app.models.user import User, DoctorProfile, UserRole
        from app.core.security import hash_password

        session = Session(bind=db_engine)
        try:
            demo_email = "demo.doctor@health.internal"
            user = session.query(User).filter(User.email == demo_email).first()
            if not user:
                user = User(
                    email=demo_email,
                    hashed_password=hash_password("Password123!"),
                    full_name="Dr. Sarah Mitchell, MD",
                    role=UserRole.DOCTOR.value,
                    is_active=True,
                    is_verified=True,
                )
                session.add(user)
                session.flush()

                doctor_profile = DoctorProfile(
                    user_id=user.id,
                    license_number="MD-DERM-2026-991",
                    specialization="Dermatology & Cutaneous Oncology",
                    clinic_name="Metro Dermatology & Skin Surgery Center",
                    clinic_address="Suite 400, Metro Health Pavilion, Medical District",
                    is_verified_by_admin=True,
                    verification_notes="Synthetic demo clinician verified for local presentation and testing.",
                )
                session.add(doctor_profile)
                session.commit()
            else:
                updated = False
                if user.role != UserRole.DOCTOR.value:
                    user.role = UserRole.DOCTOR.value
                    updated = True
                if not user.is_active:
                    user.is_active = True
                    updated = True
                if not user.is_verified:
                    user.is_verified = True
                    updated = True
                if not user.full_name or "Mitchell" not in user.full_name:
                    user.full_name = "Dr. Sarah Mitchell, MD"
                    updated = True

                doc_profile = session.query(DoctorProfile).filter(DoctorProfile.user_id == user.id).first()
                if not doc_profile:
                    doc_profile = DoctorProfile(
                        user_id=user.id,
                        license_number="MD-DERM-2026-991",
                        specialization="Dermatology & Cutaneous Oncology",
                        clinic_name="Metro Dermatology & Skin Surgery Center",
                        clinic_address="Suite 400, Metro Health Pavilion, Medical District",
                        is_verified_by_admin=True,
                        verification_notes="Synthetic demo clinician verified for local presentation and testing.",
                    )
                    session.add(doc_profile)
                    updated = True
                else:
                    if not doc_profile.is_verified_by_admin:
                        doc_profile.is_verified_by_admin = True
                        updated = True
                    if not doc_profile.license_number:
                        doc_profile.license_number = "MD-DERM-2026-991"
                        updated = True
                    if not doc_profile.specialization:
                        doc_profile.specialization = "Dermatology & Cutaneous Oncology"
                        updated = True
                    if not doc_profile.clinic_name:
                        doc_profile.clinic_name = "Metro Dermatology & Skin Surgery Center"
                        updated = True
                    if not doc_profile.clinic_address:
                        doc_profile.clinic_address = "Suite 400, Metro Health Pavilion, Medical District"
                        updated = True

                if updated:
                    session.commit()
        except Exception:
            session.rollback()
        finally:
            session.close()
    except Exception:
        pass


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


