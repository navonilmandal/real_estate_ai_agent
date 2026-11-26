import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

db_url = settings.DATABASE_URL
if db_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}
else:
    connect_args = {}

engine = create_engine(db_url, connect_args=connect_args, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    import app.db.models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    try:
        from app.db.migrate import migrate_db
        migrate_db()
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Database migration note: {e}")


# Auto-create tables on module load
init_db()
