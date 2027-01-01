"""SQLAlchemy 2.0 setup. Uses DATABASE_URL (PostgreSQL) when set, otherwise a local SQLite file."""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

default_path = "/tmp/claimsense.db" if os.getenv("VERCEL") else os.path.join(os.path.dirname(__file__), "..", "claimsense.db")
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{default_path}")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_session():
    with SessionLocal() as s:
        yield s
