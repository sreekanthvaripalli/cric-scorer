"""Cric-Scorer — Backend API package."""
from app.db import Base
from app.main import app

# Classes will be imported as needed during implementation
# The models module will be imported when specific classes are needed
__all__ = ["Base", "app"]
