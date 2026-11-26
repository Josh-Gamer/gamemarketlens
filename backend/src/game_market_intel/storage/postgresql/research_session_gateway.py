"""Finite successor function projection; predecessor schemas use their old owner."""

from dataclasses import replace
from datetime import datetime
from typing import cast
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.research_session_policy import (
    POLICIES,
    RESEARCH_POLICIES,
    V2,
)
from game_market_intel.authentication.session_revocation_intent import (
    IntentOutcome,
    PendingRevocationIntent,
    RevocationIntentCommand,
    RevocationIntentResult,
    RevocationPurpose,
)
from game_market_intel.storage.auth import (
    CurrentApplicationSessionTouchRequest,
    CurrentApplicationSessionTouchResult,
    ExistingBindingSignInSessionResult,
    VerifiedSelfRegistrationActivationResult,
)
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.owner_transaction_activity import (
    note_owner_transaction,
)


def revocation_intent_command(
    session: Session, command: RevocationIntentCommand
) -> RevocationIntentResult:
    value = session.execute(
        text(
            "SELECT gmi.session_revocation_intent("
            ":action,:owner,:session,:digest,:intent,:purpose,:target,:attempt,:lock)"
        ),
        {
            "action": command.action,
            "owner": command.owner_id,
            "session": command.session_id,
            "digest": command.credential_digest,
            "intent": command.intent_id,
            "purpose": command.purpose,
            "target": command.target_session_id,
            "attempt": command.authorization_attempt_id,
            "lock": command.lock_key,
        },
    ).scalar_one()
    if type(value) is not dict or type(value.get("outcome")) is not str:
        raise PersistenceValidationError()
    if value["outcome"] == "pending":
        if set(value) != {
            "outcome",
            "intent_id",
            "purpose",
            "target_session_id",
            "expires_at",
            "recent_authentication",
        }:
            raise PersistenceValidationError()
        pending = PendingRevocationIntent(
            UUID(value["intent_id"]),
            cast(RevocationPurpose, value["purpose"]),
            None
            if value["target_session_id"] is None
            else UUID(value["target_session_id"]),
            datetime.fromisoformat(value["expires_at"]),
            value["recent_authentication"],
        )
        return RevocationIntentResult("pending", pending)
    if value == {"outcome": "empty"}:
        if command.action != "read":
            raise PersistenceValidationError()
        return RevocationIntentResult("empty")
    if set(value) != {"outcome"} or value["outcome"] not in {
        "cancelled",
        "consumed",
        "forbidden",
        "authentication_required",
        "reauthentication_required",
        "unavailable",
    }:
        raise PersistenceValidationError()
    return RevocationIntentResult(
        cast(IntentOutcome, value["outcome"]),
        cookie_disposition="clear_cookie"
        if value["outcome"] == "authentication_required"
        else "retain_cookie",
    )


def issued_research_session(
    session: Session,
    result: ExistingBindingSignInSessionResult
    | VerifiedSelfRegistrationActivationResult,
    digest: bytes,
    *,
    expected_policy: str = V2,
) -> ExistingBindingSignInSessionResult | VerifiedSelfRegistrationActivationResult:
    if expected_policy not in RESEARCH_POLICIES:
        raise PersistenceValidationError()
    value = session.execute(
        text("SELECT gmi.research_session_basis(:owner,:session,:digest)"),
        {"owner": result.user_id, "session": result.session_id, "digest": digest},
    ).scalar_one()
    if (
        type(value) is not dict
        or value.keys()
        != {"created_at", "idle_expires_at", "absolute_expires_at", "policy_version"}
        or value["policy_version"] != expected_policy
    ):
        raise PersistenceValidationError()
    rebound = session.execute(
        text(
            "SELECT gmi.rebind_session_revocation_intent("
            ":attempt,:owner,:session,:digest,:identity)"
        ),
        {
            "attempt": result.authorization_attempt_id,
            "owner": result.user_id,
            "session": result.session_id,
            "digest": digest,
            "identity": result.external_identity_id,
        },
    ).scalar_one()
    if rebound is not True:
        raise PersistenceValidationError()
    return replace(
        result,
        session_created_at=datetime.fromisoformat(value["created_at"]),
        idle_expires_at=datetime.fromisoformat(value["idle_expires_at"]),
        absolute_expires_at=datetime.fromisoformat(value["absolute_expires_at"]),
        password_policy_applied=True,
        session_policy_version=value["policy_version"],
    )


def resolve_research_session(
    session: Session, request: CurrentApplicationSessionTouchRequest
) -> CurrentApplicationSessionTouchResult | None:
    present = session.execute(
        text(
            "SELECT to_regprocedure('gmi.research_session_state("
            "uuid,uuid,bytea,bigint,boolean,uuid,uuid)')"
        )
    ).scalar_one()
    if present is None:
        return None
    from game_market_intel.authentication.password_revalidation_scope import (
        completing_only,
    )

    statement = (
        "SELECT gmi.research_session_state("
        ":owner,:session,:digest,:lock,:activity,:event,:correlation)"
    )
    if (
        completing_only()
        and session.execute(
            text("SELECT to_regprocedure('gmi.password_logout_state(uuid,uuid,bytea)')")
        ).scalar_one()
        is not None
    ):
        if request.business_activity:
            raise PersistenceValidationError()
        statement = "SELECT gmi.password_logout_state(:owner,:session,:digest)"
    note_owner_transaction(session, request.expected_user_id)
    value = session.execute(
        text(statement),
        {
            "owner": request.expected_user_id,
            "session": request.current_session_id,
            "digest": request.current_session_token_hash,
            "lock": request.user_session_set_lock_key,
            "activity": request.business_activity,
            "event": request.session_touched_event_id,
            "correlation": request.correlation_id,
        },
    ).scalar_one()
    if value == {"outcome": "unavailable"}:
        return CurrentApplicationSessionTouchResult(
            "unavailable", None, None, None, None, False
        )
    if (
        type(value) is not dict
        or value.keys()
        != {
            "outcome",
            "user_id",
            "session_id",
            "last_seen_at",
            "idle_expires_at",
            "timestamps_updated",
            "policy_version",
            "database_checked_at",
        }
        or value["outcome"] != "available"
        or value["policy_version"] not in POLICIES
        or type(value["timestamps_updated"]) is not bool
    ):
        raise PersistenceValidationError()
    try:
        result = CurrentApplicationSessionTouchResult(
            "available",
            UUID(value["user_id"]),
            UUID(value["session_id"]),
            datetime.fromisoformat(value["last_seen_at"]),
            datetime.fromisoformat(value["idle_expires_at"]),
            value["timestamps_updated"],
            value["policy_version"],
            datetime.fromisoformat(value["database_checked_at"]),
        )
    except (TypeError, ValueError, KeyError):
        raise PersistenceValidationError() from None
    if (
        result.user_id != request.expected_user_id
        or result.session_id != request.current_session_id
    ):
        raise PersistenceValidationError()
    return result
