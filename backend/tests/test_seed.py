from sqlalchemy import func, select

from app.extensions import db
from app.models import AvailabilityBlock, Department, Role, User
from scripts.seed import DEPARTMENTS, seed


def test_seed_is_idempotent(app):
    list(seed(demo=True))
    list(seed(demo=True))
    assert db.session.scalar(select(func.count()).select_from(Department)) == len(DEPARTMENTS)
    admins = db.session.scalars(select(User).where(User.role == Role.ADMIN)).all()
    assert [a.email for a in admins] == [app.config["FIRST_ADMIN_EMAIL"]]
    assert db.session.scalar(select(func.count()).where(User.role == Role.DOCTOR)) == 1
    assert db.session.scalar(select(func.count()).select_from(AvailabilityBlock)) == 7
