from app.audit import record_and_commit
from app.errors import APIError
from app.models import AuditOutcome
from app.policies import Decision


def enforce(
    decision: Decision,
    action: str,
    resource_type: str,
    resource_id: int | None,
    patient_id: int | None = None,
) -> None:
    """Raise if the decision refuses; access denials are audited with outcome=denied first."""
    if decision.allowed:
        return
    if decision.is_access_denial:
        record_and_commit(
            action,
            resource_type,
            resource_id,
            patient_id,
            {"reason": decision.code},
            outcome=AuditOutcome.DENIED,
        )
    error = APIError(decision.message, code=decision.code)
    error.status_code = decision.status
    raise error
