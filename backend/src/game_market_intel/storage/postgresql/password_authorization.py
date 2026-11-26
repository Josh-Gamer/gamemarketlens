"""Bind only server-authenticated proof and check it in the owning transaction."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.storage.postgresql.owner_transaction_activity import (
    note_owner_transaction,
)


def bind_transaction_authorization(session: Session, owner: UUID) -> None:
    """Initialize the existing owned transaction envelope in one round trip.

    Each setting remains transaction-local. This does not cache authorization
    or remove the live guard at each repository boundary.
    """
    proof = current_authorization()
    if proof is not None and proof.owner != owner:
        raise SessionAuthorizationRequired()
    execution = current_product_job_execution(owner)
    session.execute(
        text(
            "SELECT pg_catalog.set_config('statement_timeout','5s',true),"
            "pg_catalog.set_config('lock_timeout','1s',true),"
            "pg_catalog.set_config('app.current_user_id',:owner,true),"
            "set_config('app.password_session_id',:session,true),"
            "set_config('app.password_credential_digest',:digest,true),"
            "set_config('app.password_deadline',:deadline,true),"
            "set_config('app.password_policy_version',:policy,true),"
            "set_config('app.product_job_worker',:worker,true),"
            "set_config('app.product_job_fence',:fence,true)"
        ),
        {
            "owner": str(owner),
            "session": str(proof.session) if proof else "",
            "digest": proof.credential_digest.hex() if proof else "",
            "deadline": proof.deadline.isoformat() if proof else "",
            "policy": proof.policy_version if proof else "",
            "worker": str(execution.worker_id) if execution else "",
            "fence": str(execution.fence) if execution else "",
        },
    )
    note_owner_transaction(session, owner)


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
