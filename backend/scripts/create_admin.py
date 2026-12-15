"""Create an administrator account without exposing its password in shell history."""

import argparse
import getpass
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal, create_tables  # noqa: E402
from app.models import User  # noqa: E402
from app.services.auth import hash_password  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    email = parser.parse_args().email.strip().lower()
    password = getpass.getpass("New admin password (min 8 characters): ")
    if len(password) < 8:
        parser.error("Password must contain at least 8 characters")

    create_tables()
    with SessionLocal() as db:
        if db.query(User).filter(User.email == email).first():
            parser.error("A user with this email already exists")
        db.add(User(email=email, password_hash=hash_password(password), role="admin"))
        db.commit()
    print(f"Administrator created: {email}")


if __name__ == "__main__":
    main()
