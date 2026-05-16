from sqlalchemy import select

from app.core.config import settings
from app.core.security import get_password_hash
from app.db.session import SessionLocal
from app.models import User


def seed_admin() -> None:
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == settings.admin_email.lower()))
        if existing:
            return
        user = User(
            email=settings.admin_email.lower(),
            password_hash=get_password_hash(settings.admin_password),
            full_name=settings.admin_full_name,
            role="admin",
        )
        db.add(user)
        db.commit()


if __name__ == "__main__":
    seed_admin()
