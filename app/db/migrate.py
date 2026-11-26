import datetime
import logging
import secrets
from sqlalchemy import text
from app.db.database import engine, Base, SessionLocal
from app.db.models import WorkerModel, SiteVisitBookingModel, AdminUserModel
from app.config import settings
from app.api.auth import hash_password

logger = logging.getLogger(__name__)

INITIAL_DEMO_WORKERS = [
    ("Priya Sharma", "priya.demo@northstarhomes.internal", "+91-DEMO-00002"),
    ("Amit Patel", "amit.demo@northstarhomes.internal", "+91-DEMO-00003"),
    ("Sneha Rao", "sneha.demo@northstarhomes.internal", "+91-DEMO-00004"),
    ("Vikram Malhotra", "vikram.demo@northstarhomes.internal", "+91-DEMO-00005"),
    ("Ananya Gupta", "ananya.demo@northstarhomes.internal", "+91-DEMO-00006"),
    ("Rohan Verma", "rohan.demo@northstarhomes.internal", "+91-DEMO-00007"),
    ("Pooja Nair", "pooja.demo@northstarhomes.internal", "+91-DEMO-00008"),
    ("Rajesh Kumar", "rajesh.demo@northstarhomes.internal", "+91-DEMO-00009"),
    ("Neha Singh", "neha.demo@northstarhomes.internal", "+91-DEMO-00010"),
]


def parse_time_slot(time_str: str) -> tuple[str, str]:
    """Parse time string into normalized HH:MM start and end times (60 mins duration)."""
    if not time_str:
        return "10:00", "11:00"
    raw = time_str.strip().lower()
    
    # Handle formats like "09", "9", "11:00", "2 pm", "14:00"
    hour = 10
    minute = 0
    if ":" in raw:
        parts = raw.split(":")
        try:
            hour = int(parts[0].strip().replace("am", "").replace("pm", ""))
            min_part = parts[1].strip()
            if "pm" in min_part and hour < 12:
                hour += 12
            elif "am" in min_part and hour == 12:
                hour = 0
            minute = int(min_part.replace("am", "").replace("pm", "").strip())
        except Exception:
            hour = 10
    else:
        try:
            num = int(raw.replace("am", "").replace("pm", "").strip())
            if "pm" in raw and num < 12:
                num += 12
            elif "am" in raw and num == 12:
                num = 0
            hour = num
        except Exception:
            hour = 10

    # Clamp hour within 09:00 - 18:00
    if hour < 9:
        hour = 9
    elif hour > 18:
        hour = 18

    start_time = f"{hour:02d}:00"
    end_time = f"{hour + 1:02d}:00"
    return start_time, end_time


def migrate_db():
    """
    Idempotent database migration:
    1. Ensures all tables are created.
    2. Adds new columns to site_visit_bookings if they do not exist.
    3. Seeds 10 workers (preserving Garry and finding Garry's actual ID).
    4. Backfills existing bookings with Garry's ID, unique secure tokens, and start/end times.
    5. Seeds default admin user.
    """
    # 1. Create tables if not present
    Base.metadata.create_all(bind=engine)

    # 2. Add columns to site_visit_bookings if not present
    with engine.connect() as conn:
        result = conn.execute(text("PRAGMA table_info(site_visit_bookings);")).fetchall()
        existing_cols = {row[1] for row in result}

        if "worker_id" not in existing_cols:
            conn.execute(text("ALTER TABLE site_visit_bookings ADD COLUMN worker_id INTEGER REFERENCES workers(id);"))
            logger.info("Added column worker_id to site_visit_bookings")

        if "start_time" not in existing_cols:
            conn.execute(text("ALTER TABLE site_visit_bookings ADD COLUMN start_time TEXT;"))
            logger.info("Added column start_time to site_visit_bookings")

        if "end_time" not in existing_cols:
            conn.execute(text("ALTER TABLE site_visit_bookings ADD COLUMN end_time TEXT;"))
            logger.info("Added column end_time to site_visit_bookings")

        if "booking_token" not in existing_cols:
            conn.execute(text("ALTER TABLE site_visit_bookings ADD COLUMN booking_token TEXT;"))
            logger.info("Added column booking_token to site_visit_bookings")

        if "updated_at" not in existing_cols:
            conn.execute(text("ALTER TABLE site_visit_bookings ADD COLUMN updated_at TIMESTAMP;"))
            logger.info("Added column updated_at to site_visit_bookings")

        conn.commit()

    db = SessionLocal()
    try:
        # 3. Seed Garry and retrieve actual ID
        garry = db.query(WorkerModel).filter(WorkerModel.name == "Garry").first()
        if not garry:
            garry = WorkerModel(
                name="Garry",
                email="garry.demo@northstarhomes.internal",
                phone="+91-DEMO-00001",
                is_active=True,
                created_at=datetime.datetime.utcnow(),
                updated_at=datetime.datetime.utcnow()
            )
            db.add(garry)
            db.commit()
            db.refresh(garry)
            logger.info(f"Initialized worker Garry with database ID {garry.id}")
        else:
            logger.info(f"Existing worker Garry found with database ID {garry.id}")

        garry_id = garry.id

        # 4. Seed the 9 additional demo workers
        for name, email, phone in INITIAL_DEMO_WORKERS:
            existing = db.query(WorkerModel).filter(
                (WorkerModel.email == email) | (WorkerModel.name == name)
            ).first()
            if not existing:
                worker = WorkerModel(
                    name=name,
                    email=email,
                    phone=phone,
                    is_active=True,
                    created_at=datetime.datetime.utcnow(),
                    updated_at=datetime.datetime.utcnow()
                )
                db.add(worker)
        db.commit()

        # 5. Backfill historical bookings
        unassigned_bookings = db.query(SiteVisitBookingModel).filter(
            (SiteVisitBookingModel.worker_id.is_(None)) |
            (SiteVisitBookingModel.booking_token.is_(None)) |
            (SiteVisitBookingModel.start_time.is_(None))
        ).all()

        existing_tokens = set(
            row[0] for row in db.query(SiteVisitBookingModel.booking_token).filter(
                SiteVisitBookingModel.booking_token.isnot(None)
            ).all()
        )

        for b in unassigned_bookings:
            if b.worker_id is None:
                b.worker_id = garry_id

            if not b.booking_token:
                while True:
                    tok = f"NS-TK-{secrets.token_hex(4).upper()}"
                    if tok not in existing_tokens:
                        existing_tokens.add(tok)
                        b.booking_token = tok
                        break

            if not b.start_time or not b.end_time:
                s_time, e_time = parse_time_slot(b.visit_time)
                b.start_time = s_time
                b.end_time = e_time

            if not b.updated_at:
                b.updated_at = b.created_at or datetime.datetime.utcnow()

        db.commit()

        # 6. Seed Admin User
        admin = db.query(AdminUserModel).filter(AdminUserModel.username == settings.ADMIN_USERNAME).first()
        if not admin:
            admin = AdminUserModel(
                username=settings.ADMIN_USERNAME,
                password_hash=hash_password(settings.ADMIN_PASSWORD),
                role="admin",
                created_at=datetime.datetime.utcnow()
            )
            db.add(admin)
            db.commit()
            logger.info(f"Initialized default admin user: {settings.ADMIN_USERNAME}")

    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    migrate_db()
    print("Migration and seeding completed successfully.")
