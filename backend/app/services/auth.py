from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.audit import audit, record_and_commit
from app.errors import EmailTaken, Forbidden, Unauthorized
from app.extensions import db
from app.models import AuditOutcome, PatientProfile, Role, User
from app.security import hash_password, verify_password
from app.services.tokens import issue_tokens

# Verified against when the email is unknown, so a miss costs as much as a wrong password.
_DUMMY_HASH = "$2b$12$yllOJzPdRN0G8oeyZx0alOSHfzGA.6weyDw/PUcFF1xUYrUzdLlDy"


def email_taken(email: str, exclude_user_id: int | None = None) -> bool:
    query = select(User.id).where(User.email == email)  # citext: case-insensitive
    if exclude_user_id is not None:
        query = query.where(User.id != exclude_user_id)
    return db.session.scalar(query) is not None


def signup_patient(data: dict) -> tuple[User, dict]:
    if email_taken(data["email"]):
        raise EmailTaken()
    user = User(
        full_name=data["full_name"],
        email=data["email"],
        role=Role.PATIENT,
        password_hash=hash_password(data["password"]),
        patient_profile=PatientProfile(),
    )
    db.session.add(user)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        raise EmailTaken() from None
    audit("user.create", "user", user.id, details={"role": "patient", "via": "signup"}, actor=user)
    tokens = issue_tokens(user)
    db.session.commit()
    return user, tokens


def _login_failed(reason: str, user: User | None) -> None:
    record_and_commit(
        "auth.login_failed",
        "user",
        user.id if user else None,
        details={"reason": reason},
        outcome=AuditOutcome.DENIED,
    )


def authenticate(email: str, password: str, role: Role | None = None) -> tuple[User, dict]:
    user = db.session.scalar(select(User).where(User.email == email.strip()))
    password_ok = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    # Same response for unknown email, wrong password and wrong role.
    if user is None or not password_ok or (role is not None and user.role != role):
        if user is None:
            reason = "unknown_email"
        else:
            reason = "bad_password" if not password_ok else "wrong_role"
        _login_failed(reason, user)
        raise Unauthorized("Invalid email or password.", code="invalid_credentials")
    if not user.is_active:
        _login_failed("deactivated", user)
        raise Forbidden("This account has been deactivated.", code="account_disabled")
    if user.is_blacklisted:
        _login_failed("blacklisted", user)
        raise Forbidden("This account has been suspended.", code="account_suspended")

    tokens = issue_tokens(user)
    db.session.commit()
    return user, tokens
