"""
Database connection and session management.

Design decisions:
- SQLite for MVP simplicity; connection string is configurable via environment variable.
- Session-per-request pattern via get_db() dependency for FastAPI.
- check_same_thread=False required for SQLite with FastAPI's async workers.
- create_all_tables() is called at startup to auto-create schema.
"""

import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session, DeclarativeBase

# Load .env before reading configuration so DATABASE_URL is honoured even when
# this module is imported before app.utils.config.
load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./fraud_investigation.db",
)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
    echo=False,
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    """Enable WAL mode and foreign keys for SQLite."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""
    pass


def get_db():
    """FastAPI dependency that yields a database session and ensures cleanup."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_all_tables():
    """Create every table that inherits from Base, if it does not already exist."""
    # Import models so they register on Base.metadata before create_all.
    import app.models.models  # noqa: F401
    Base.metadata.create_all(bind=engine)
