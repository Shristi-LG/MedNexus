"""Small helpers shared across layers."""

from datetime import UTC, datetime

from app.errors import BadRequest


def parse_iso_datetime(value: str, field: str = "datetime") -> datetime:
    """Parse ISO 8601 into an aware UTC datetime. A missing offset is read as UTC."""
    if not isinstance(value, str) or not value:
        raise BadRequest(f"{field} is required.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise BadRequest(f"Invalid {field} format. Use ISO 8601.") from None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def isoformat_z(value: datetime | None) -> str | None:
    """Format an aware datetime as UTC ISO 8601 ending in 'Z'."""
    if value is None:
        return None
    return value.astimezone(UTC).replace(tzinfo=None).isoformat() + "Z"


def csv_safe(value) -> str:
    """Neutralise spreadsheet formula injection in a CSV cell."""
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text
