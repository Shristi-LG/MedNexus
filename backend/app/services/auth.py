from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.audit import audit, record_and_commit
from app.errors import BadRequest, Conflict, Forbidden, Unauthorized
from app.extensions import db
from app.models import AuditOutcome, PatientProfile, Role, User
from app.security import hash_password, verify_password
from app.services.tokens import issue_tokens

MIN_PASSWORD_LENGTH = 8

# Verified against when the email is unknown, so a miss costs as much as a wrong password.
_DUMMY_HASH = "$2b$12$yllOJzPdRN0G8oeyZx0alOSHfzGA.6weyDw/PUcFF1xUYrUzdLlDy"


def normalise_email(email) -> str:
    return email.strip() if isinstance(email, str) else ""


def validate_password(password) -> None:
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise BadRequest(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")


def email_taken(email: str, exclude_user_id: int | None = None) -> bool:
    query = select(User.id).where(User.email == email)
    if exclude_user_id is not None:
        query = query.where(User.id != exclude_user_id)
    return db.session.scalar(query) is not None


def signup_patient(full_name, email, password) -> tuple[User, dict]:
    email = normalise_email(email)
    full_name = full_name.strip() if isinstance(full_name, str) else ""
    if not full_name or not email or not password:
        raise BadRequest("Name, email and password are required.")
    validate_password(password)
    if email_taken(email):
        raise Conflict("Email already registered.", code="email_taken")

    user = User(
        full_name=full_name,
        email=email,
        role=Role.PATIENT,
        password_hash=hash_password(password),
        patient_profile=PatientProfile(),
    )
    db.session.add(user)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        raise Conflict("Email already registered.", code="email_taken") from None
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


def authenticate(email, password, role) -> tuple[User, dict]:
    email = normalise_email(email)
    role = role.strip().lower() if isinstance(role, str) else ""
    if not email or not password or not role:
        raise BadRequest("Email, password, and role are required.")

    user = db.session.scalar(select(User).where(User.email == email))
    password_ok = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    # Same response for unknown email, wrong password and wrong role.
    if user is None or not password_ok or user.role.value != role:
        reason = (
            "unknown_email"
            if user is None
            else ("bad_password" if not password_ok else "wrong_role")
        )
        _login_failed(reason, user)
        raise Unauthorized("Invalid credentials.", code="invalid_credentials")
    if not user.is_active:
        _login_failed("deactivated", user)
        raise Forbidden("This account has been deactivated.", code="account_disabled")
    if user.is_blacklisted:
        _login_failed("blacklisted", user)
        raise Forbidden("This account has been suspended.", code="account_suspended")

    tokens = issue_tokens(user)
    db.session.commit()
    return user, tokens
