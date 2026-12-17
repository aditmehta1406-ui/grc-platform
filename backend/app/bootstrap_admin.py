"""One-time interactive CLI to bootstrap the initial ISO27001 GRC administrator."""

from getpass import getpass
import sys

from .auth import bootstrap_initial_admin, has_admin_account
from .config import get_settings
from .database import Base, SessionLocal, engine


def main() -> int:
    cfg = get_settings()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if has_admin_account(db):
            print("Bootstrap refused: an administrator account already exists.")
            return 1

        login_id = (
            cfg.initial_admin_username.strip()
            or input("Initial administrator email/username: ").strip()
        )
        full_name = input("Administrator full name [ISMS Administrator]: ").strip() or "ISMS Administrator"
        org_name = input("Organisation name [My Organisation]: ").strip() or "My Organisation"
        password = cfg.initial_admin_password or getpass("Initial administrator password (min 10 chars): ")
        if not cfg.initial_admin_password:
            confirm = getpass("Confirm administrator password: ")
            if password != confirm:
                print("Error: passwords do not match.")
                return 1

        admin = bootstrap_initial_admin(
            db,
            email_or_username=login_id,
            password=password,
            full_name=full_name,
            organization_name=org_name,
        )
        print(f"Initial administrator '{admin.email}' created successfully.")
        return 0
    except ValueError as exc:
        print(f"Bootstrap failed: {exc}")
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
