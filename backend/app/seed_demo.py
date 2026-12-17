"""Explicit development-only demo tenant seeder (never runs in production)."""

from getpass import getpass
import os
import sys

from .config import get_settings
from .database import Base, SessionLocal, engine
from .seed import seed_initial_data


def main() -> int:
    cfg = get_settings()
    if cfg.environment == "production":
        print("Refused: demo tenant seeding is disabled when ENVIRONMENT=production.")
        return 1

    pw = os.getenv("GRC_DEMO_PASSWORD", "").strip() or getpass(
        "Enter password to assign to fictional Acme/Northstar demo accounts (min 10 chars): "
    )
    if len(pw) < 10:
        print("Password must be at least 10 characters.")
        return 1

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_initial_data(db, demo_password=pw)
        print("Fictional Acme & Northstar demo datasets seeded successfully.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
