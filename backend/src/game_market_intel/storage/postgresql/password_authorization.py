"""Bind only server-authenticated proof and check it in the owning transaction."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)


def bind_transaction_authorization(session: Session, owner: UUID) -> None:
    proof = current_authorization()
    if proof is not None and proof.owner != owner:
        raise SessionAuthorizationRequired()
    session.execute(
        text(
            "SELECT set_config('app.password_session_id',:session,true),"
            "set_config('app.password_credential_digest',:digest,true),"
            "set_config('app.password_deadline',:deadline,true),"
            "set_config('app.password_policy_version',:policy,true)"
        ),
        {
            "session": str(proof.session) if proof else "",
            "digest": proof.credential_digest.hex() if proof else "",
            "deadline": proof.deadline.isoformat() if proof else "",
            "policy": proof.policy_version if proof else "",
        },
    )


def require_transaction_authorization(session: Session, owner: UUID) -> None:
    # The pre-migration disabled schema has no new functions or state.
    present = session.execute(
        text("SELECT to_regprocedure('gmi.password_business_guard(uuid)')")
    ).scalar_one()
    if present is None:
        return
    accepted = session.execute(
        text("SELECT gmi.password_business_guard(:owner)"), {"owner": owner}
    ).scalar_one()
    if accepted is not True:
        raise SessionAuthorizationRequired()
