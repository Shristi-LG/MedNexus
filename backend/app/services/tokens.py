"""Access and refresh tokens. Refresh tokens are stored by jti, rotated on every use and
revoked on logout; presenting an already-rotated token revokes the user's whole family."""

import uuid
from datetime import UTC, datetime

from flask_jwt_extended import create_access_token, create_refresh_token, decode_token
from jwt import PyJWTError
from sqlalchemy import update

from app.audit import audit
from app.errors import Unauthorized
from app.extensions import db
from app.models import AuditOutcome, RefreshToken, User, utcnow


def issue_tokens(user: User) -> dict:
    """Create an access/refresh pair; the refresh token's row is added to the session."""
    access = create_access_token(identity=str(user.id), additional_claims={"role": user.role.value})
    refresh = create_refresh_token(identity=str(user.id))
    claims = decode_token(refresh)
    db.session.add(
        RefreshToken(
            jti=uuid.UUID(claims["jti"]),
            user_id=user.id,
            expires_at=datetime.fromtimestamp(claims["exp"], UTC),
        )
    )
    return {"access_token": access, "refresh_token": refresh}


def revoke_all(user_id: int) -> None:
    db.session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )


def rotate(user: User, claims: dict) -> dict:
    """Exchange a valid refresh token for a new pair, revoking the one presented."""
    row = db.session.get(RefreshToken, uuid.UUID(claims["jti"]))
    if row is None or row.user_id != user.id:
        raise Unauthorized("The refresh token is invalid.", code="invalid_token")
    if row.revoked_at is not None:
        # Reuse of a rotated token suggests it was stolen: end every session for this user.
        db.session.rollback()
        revoke_all(user.id)
        audit("auth.refresh_reuse", "user", user.id, outcome=AuditOutcome.DENIED, actor=user)
        db.session.commit()
        raise Unauthorized("The refresh token has been revoked.", code="token_revoked")

    row.revoked_at = utcnow()
    tokens = issue_tokens(user)
    db.session.commit()
    return tokens


def logout(user: User, refresh_token: str | None) -> None:
    """Revoke the given refresh token, or all of the user's tokens if none is given."""
    if not refresh_token:
        revoke_all(user.id)
        db.session.commit()
        return
    try:
        claims = decode_token(refresh_token, allow_expired=True)
    except PyJWTError:
        raise Unauthorized("The refresh token is invalid.", code="invalid_token") from None
    if claims.get("type") != "refresh" or claims.get("sub") != str(user.id):
        raise Unauthorized("The refresh token is invalid.", code="invalid_token")
    row = db.session.get(RefreshToken, uuid.UUID(claims["jti"]))
    if row is not None and row.revoked_at is None:
        row.revoked_at = utcnow()
    db.session.commit()
