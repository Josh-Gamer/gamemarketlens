"""Live shared authorization for immutable saved-reader captures."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)


def require_saved_read_authorization(session: Session, owner: UUID) -> None:
    """Old schemas retain the exclusive guard; current schemas share read locks.

    No client flag, cached permission, timeout change or mutation substitution.
    """
    present = session.execute(
        text("SELECT to_regprocedure('gmi.password_saved_read_guard(uuid)')")
    ).scalar_one()
    if present is None:
        require_transaction_authorization(session, owner)
        return
    accepted = session.execute(
        text("SELECT gmi.password_saved_read_guard(:owner)"), {"owner": owner}
    ).scalar_one()
    if accepted is not True:
        raise SessionAuthorizationRequired()
