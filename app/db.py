"""SQLAlchemy database configuration for Cric-Scorer."""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# DATABASE_URL env var switches between in-memory (testing) and file-based
# SQLite (deployment). See FUNCTIONAL_SPEC.md §11. Default: local file DB.
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./cric_scorer.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass
