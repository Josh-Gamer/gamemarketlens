"""One explicit operator transition; never called by startup or a BFF route."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.password_recovery_security import (
    PasswordChangeConfiguration,
)
from game_market_intel.authentication.research_session_policy import V1, V2
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_catalog,
)


def transition_research_session_policy(
    session: Session, request_id: UUID, configuration: PasswordChangeConfiguration
) -> None:
    """Caller owns commit; exact catalog admission and transition share a barrier."""
    if (
        type(request_id) is not UUID
        or type(configuration) is not PasswordChangeConfiguration
    ):
        raise ValueError("Invalid session policy transition.")
    connection = session.connection()
    connection.execute(text("SELECT pg_advisory_xact_lock(18417,1)"))
    admit_password_catalog(connection, revision="r5su0021")
    result = connection.execute(
        text(
            "SELECT gmi.transition_research_session_policy("
            ":request,:expected,:target,:issuer,:tenant,:connection,:origin)"
        ),
        {
            "request": request_id,
            "expected": V1,
            "target": V2,
            "issuer": configuration.issuer,
            "tenant": configuration.tenant,
            "connection": configuration.connection_id,
            "origin": configuration.target_origin,
        },
    ).scalar_one()
    if result != {"outcome": "transitioned", "request_id": str(request_id)}:
        raise ValueError("Session policy transition was not confirmed.")
