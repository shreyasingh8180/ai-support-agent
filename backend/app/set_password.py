"""Change a user's password. Run: python -m app.set_password admin@example.com"""
import sys
from getpass import getpass

from sqlalchemy import select

from .auth import hash_password
from .database import SessionLocal
from .models import User


def main():
    email = sys.argv[1]
    password = getpass("New password: ")
    if len(password) < 12 or len(password.encode()) > 72:
        sys.exit("Use 12 to 72 characters.")
    if password != getpass("Repeat: "):
        sys.exit("Passwords do not match.")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            sys.exit("No such user.")
        user.password_hash = hash_password(password)
        db.commit()
    print("Password updated.")


if __name__ == "__main__":
    main()