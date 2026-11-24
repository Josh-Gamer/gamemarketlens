"""Function-only PostgreSQL gateway for bounded authentication persistence."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TypeVar, cast
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Integer,
    LargeBinary,
    Text,
    bindparam,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as POSTGRESQL_UUID
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.sql.selectable import TextualSelect

from game_market_intel.authentication.research_session_policy import V3, V4
from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentCommand,
    RevocationIntentResult,
)
from game_market_intel.storage.auth import (
    AllApplicationSessionsRevocationOutcome,
    AllApplicationSessionsRevocationRequest,
    AllApplicationSessionsRevocationResult,
    ApplicationSessionRotationOutcome,
    ApplicationSessionRotationRequest,
    ApplicationSessionRotationResult,
    CurrentApplicationSessionRevocationOutcome,
    CurrentApplicationSessionRevocationRequest,
    CurrentApplicationSessionRevocationResult,
    CurrentApplicationSessionTouchOutcome,
    CurrentApplicationSessionTouchRequest,
    CurrentApplicationSessionTouchResult,
    ExistingBindingSignInSessionOutcome,
    ExistingBindingSignInSessionRequest,
    ExistingBindingSignInSessionResult,
    OidcAuthorizationAttemptCleanupResult,
    OidcAuthorizationAttemptConsumeResult,
    OidcAuthorizationAttemptCreateResult,
    OidcAuthorizationAttemptFailureResult,
    OidcAuthorizationConsumeOutcome,
    OidcAuthorizationFailureCategory,
    OidcAuthorizationFailureOutcome,
    OidcAuthorizationIntent,
    OtherApplicationSessionRevocationOutcome,
    OtherApplicationSessionRevocationRequest,
    OtherApplicationSessionRevocationResult,
    VerifiedSelfRegistrationActivationOutcome,
    VerifiedSelfRegistrationActivationRequest,
    VerifiedSelfRegistrationActivationResult,
)
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)
from game_market_intel.storage.postgresql.research_session_gateway import (
    issued_research_session,
)

_T = TypeVar("_T")
_KEY_ID = re.compile(r"^[A-Za-z0-9_-]{1,16}$")
_RETURN_DESTINATION = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_INTENTS = frozenset({"sign_in", "sign_up", "operator_step_up"})
_POST_CONSUME_FAILURES = frozenset(
    {
        "callback_rejected",
        "provider_unavailable",
        "provider_rejected",
        "token_validation_failed",
        "sealed_verifier_unavailable",
    }
)

_CREATE_KEYS = (
    "authorization_attempt_id",
    "created_at",
    "expires_at",
    "replayed",
)
_CONSUME_KEYS = (
    "outcome",
    "authorization_attempt_id",
    "provider_issuer",
    "client_identity",
    "intent",
    "nonce_digest",
    "sealed_pkce_verifier",
    "sealing_key_id",
    "return_destination",
    "created_at",
    "expires_at",
    "consumed_at",
)
_FAILURE_KEYS = ("outcome", "failed_at", "replayed")
_CLEANUP_KEYS = ("deleted_count",)
_ACTIVATION_KEYS = (
    "outcome",
    "authorization_attempt_id",
    "user_id",
    "external_identity_id",
    "session_id",
    "activated_at",
    "session_created_at",
    "idle_expires_at",
    "absolute_expires_at",
    "replayed",
)
_SIGN_IN_KEYS = (
    "outcome",
    "authorization_attempt_id",
    "user_id",
    "external_identity_id",
    "session_id",
    "signed_in_at",
    "session_created_at",
    "idle_expires_at",
    "absolute_expires_at",
    "replayed",
)
_ROTATE_KEYS = (
    "outcome",
    "user_id",
    "session_id",
    "last_seen_at",
    "idle_expires_at",
    "absolute_expires_at",
    "rotation_counter",
)
_TOUCH_KEYS = (
    "outcome",
    "user_id",
    "session_id",
    "last_seen_at",
    "idle_expires_at",
    "timestamps_updated",
)
_REVOKE_KEYS = (
    "outcome",
    "user_id",
    "session_id",
    "revoked_at",
    "revocation_reason",
)
_REVOKE_ONE_OTHER_KEYS = (
    "outcome",
    "user_id",
    "session_id",
    "revoked_at",
    "revocation_reason",
)
_REVOKE_ALL_KEYS = (
    "outcome",
    "user_id",
    "revoked_at",
    "revoked_count",
)

_ROTATE_STATEMENT = (
    text(
        """
SELECT * FROM gmi.rotate_application_session(
    :p_expected_user_id,
    :p_current_session_id,
    :p_current_session_token_hash,
    :p_new_session_token_hash,
    :p_user_session_set_lock_key,
    :p_new_session_digest_lock_key,
    :p_safe_client_metadata,
    :p_observed_at,
    :p_session_rotated_event_id,
    :p_correlation_id
)
"""
    )
    .bindparams(
        bindparam("p_expected_user_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_current_session_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_current_session_token_hash", type_=LargeBinary()),
        bindparam("p_new_session_token_hash", type_=LargeBinary()),
        bindparam("p_user_session_set_lock_key", type_=BigInteger()),
        bindparam("p_new_session_digest_lock_key", type_=BigInteger()),
        bindparam("p_safe_client_metadata", type_=JSONB()),
        bindparam("p_observed_at", type_=DateTime(timezone=True)),
        bindparam("p_session_rotated_event_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_correlation_id", type_=POSTGRESQL_UUID(as_uuid=True)),
    )
    .columns(
        outcome=Text(),
        user_id=POSTGRESQL_UUID(as_uuid=True),
        session_id=POSTGRESQL_UUID(as_uuid=True),
        last_seen_at=DateTime(timezone=True),
        idle_expires_at=DateTime(timezone=True),
        absolute_expires_at=DateTime(timezone=True),
        rotation_counter=Integer(),
    )
)

_TOUCH_STATEMENT = (
    text(
        """
SELECT * FROM gmi.touch_current_application_session(
    :p_expected_user_id,
    :p_current_session_id,
    :p_current_session_token_hash,
    :p_user_session_set_lock_key,
    :p_observed_at,
    :p_session_touched_event_id,
    :p_correlation_id
)
"""
    )
    .bindparams(
        bindparam("p_expected_user_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_current_session_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_current_session_token_hash", type_=LargeBinary()),
        bindparam("p_user_session_set_lock_key", type_=BigInteger()),
        bindparam("p_observed_at", type_=DateTime(timezone=True)),
        bindparam("p_session_touched_event_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_correlation_id", type_=POSTGRESQL_UUID(as_uuid=True)),
    )
    .columns(
        outcome=Text(),
        user_id=POSTGRESQL_UUID(as_uuid=True),
        session_id=POSTGRESQL_UUID(as_uuid=True),
        last_seen_at=DateTime(timezone=True),
        idle_expires_at=DateTime(timezone=True),
        timestamps_updated=Boolean(),
    )
)

_REVOKE_STATEMENT = (
    text(
        """
SELECT * FROM gmi.revoke_current_application_session(
    :p_expected_user_id,
    :p_current_session_id,
    :p_current_session_token_hash,
    :p_user_session_set_lock_key,
    :p_observed_at,
    :p_session_revoked_event_id,
    :p_correlation_id
)
"""
    )
    .bindparams(
        bindparam("p_expected_user_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_current_session_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_current_session_token_hash", type_=LargeBinary()),
        bindparam("p_user_session_set_lock_key", type_=BigInteger()),
        bindparam("p_observed_at", type_=DateTime(timezone=True)),
        bindparam("p_session_revoked_event_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_correlation_id", type_=POSTGRESQL_UUID(as_uuid=True)),
    )
    .columns(
        outcome=Text(),
        user_id=POSTGRESQL_UUID(as_uuid=True),
        session_id=POSTGRESQL_UUID(as_uuid=True),
        revoked_at=DateTime(timezone=True),
        revocation_reason=Text(),
    )
)

_REVOKE_ONE_OTHER_STATEMENT = (
    text(
        """
SELECT * FROM gmi.revoke_one_other_own_application_session(
    :p_expected_user_id,
    :p_current_session_id,
    :p_current_session_token_hash,
    :p_target_session_id,
    :p_user_session_set_lock_key,
    :p_observed_at,
    :p_session_revoked_event_id,
    :p_correlation_id
)
"""
    )
    .bindparams(
        bindparam("p_expected_user_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_current_session_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_current_session_token_hash", type_=LargeBinary()),
        bindparam("p_target_session_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_user_session_set_lock_key", type_=BigInteger()),
        bindparam("p_observed_at", type_=DateTime(timezone=True)),
        bindparam("p_session_revoked_event_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_correlation_id", type_=POSTGRESQL_UUID(as_uuid=True)),
    )
    .columns(
        outcome=Text(),
        user_id=POSTGRESQL_UUID(as_uuid=True),
        session_id=POSTGRESQL_UUID(as_uuid=True),
        revoked_at=DateTime(timezone=True),
        revocation_reason=Text(),
    )
)

_REVOKE_ALL_STATEMENT = (
    text(
        """
SELECT * FROM gmi.revoke_all_application_sessions(
    :p_expected_user_id,
    :p_current_session_id,
    :p_current_session_token_hash,
    :p_user_session_set_lock_key,
    :p_observed_at,
    :p_all_sessions_revoked_event_id,
    :p_correlation_id
)
"""
    )
    .bindparams(
        bindparam("p_expected_user_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_current_session_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_current_session_token_hash", type_=LargeBinary()),
        bindparam("p_user_session_set_lock_key", type_=BigInteger()),
        bindparam("p_observed_at", type_=DateTime(timezone=True)),
        bindparam(
            "p_all_sessions_revoked_event_id",
            type_=POSTGRESQL_UUID(as_uuid=True),
        ),
        bindparam("p_correlation_id", type_=POSTGRESQL_UUID(as_uuid=True)),
    )
    .columns(
        outcome=Text(),
        user_id=POSTGRESQL_UUID(as_uuid=True),
        revoked_at=DateTime(timezone=True),
        revoked_count=Integer(),
    )
)

_CREATE_STATEMENT = (
    text(
        """
SELECT * FROM gmi.create_oidc_authorization_attempt(
    :p_authorization_attempt_id,
    :p_handle_digest,
    :p_provider_issuer,
    :p_client_identity,
    :p_intent,
    :p_state_digest,
    :p_nonce_digest,
    :p_sealed_pkce_verifier,
    :p_sealing_key_id,
    :p_return_destination,
    :p_created_at,
    :p_expires_at,
    :p_correlation_id,
    :p_authorization_started_event_id,
    :p_self_registration_started_event_id
)
"""
    )
    .bindparams(
        bindparam("p_authorization_attempt_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_handle_digest", type_=LargeBinary()),
        bindparam("p_provider_issuer", type_=Text()),
        bindparam("p_client_identity", type_=Text()),
        bindparam("p_intent", type_=Text()),
        bindparam("p_state_digest", type_=LargeBinary()),
        bindparam("p_nonce_digest", type_=LargeBinary()),
        bindparam("p_sealed_pkce_verifier", type_=LargeBinary()),
        bindparam("p_sealing_key_id", type_=Text()),
        bindparam("p_return_destination", type_=Text()),
        bindparam("p_created_at", type_=DateTime(timezone=True)),
        bindparam("p_expires_at", type_=DateTime(timezone=True)),
        bindparam("p_correlation_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam(
            "p_authorization_started_event_id",
            type_=POSTGRESQL_UUID(as_uuid=True),
        ),
        bindparam(
            "p_self_registration_started_event_id",
            type_=POSTGRESQL_UUID(as_uuid=True),
        ),
    )
    .columns(
        authorization_attempt_id=POSTGRESQL_UUID(as_uuid=True),
        created_at=DateTime(timezone=True),
        expires_at=DateTime(timezone=True),
        replayed=Boolean(),
    )
)

_CONSUME_STATEMENT = (
    text(
        """
SELECT * FROM gmi.consume_oidc_authorization_attempt(
    :p_handle_digest,
    :p_state_digest,
    :p_observed_at,
    :p_audit_event_id,
    :p_correlation_id
)
"""
    )
    .bindparams(
        bindparam("p_handle_digest", type_=LargeBinary()),
        bindparam("p_state_digest", type_=LargeBinary()),
        bindparam("p_observed_at", type_=DateTime(timezone=True)),
        bindparam("p_audit_event_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_correlation_id", type_=POSTGRESQL_UUID(as_uuid=True)),
    )
    .columns(
        outcome=Text(),
        authorization_attempt_id=POSTGRESQL_UUID(as_uuid=True),
        provider_issuer=Text(),
        client_identity=Text(),
        intent=Text(),
        nonce_digest=LargeBinary(),
        sealed_pkce_verifier=LargeBinary(),
        sealing_key_id=Text(),
        return_destination=Text(),
        created_at=DateTime(timezone=True),
        expires_at=DateTime(timezone=True),
        consumed_at=DateTime(timezone=True),
    )
)

_FAILURE_STATEMENT = (
    text(
        """
SELECT * FROM gmi.record_oidc_authorization_attempt_failure(
    :p_authorization_attempt_id,
    :p_failure_category,
    :p_observed_at,
    :p_audit_event_id,
    :p_correlation_id
)
"""
    )
    .bindparams(
        bindparam("p_authorization_attempt_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_failure_category", type_=Text()),
        bindparam("p_observed_at", type_=DateTime(timezone=True)),
        bindparam("p_audit_event_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_correlation_id", type_=POSTGRESQL_UUID(as_uuid=True)),
    )
    .columns(
        outcome=Text(),
        failed_at=DateTime(timezone=True),
        replayed=Boolean(),
    )
)

_CLEANUP_STATEMENT = (
    text(
        """
SELECT * FROM gmi.cleanup_oidc_authorization_attempts(
    :p_observed_at,
    :p_max_rows
)
"""
    )
    .bindparams(
        bindparam("p_observed_at", type_=DateTime(timezone=True)),
        bindparam("p_max_rows", type_=Integer()),
    )
    .columns(deleted_count=Integer())
)

_ACTIVATION_STATEMENT = (
    text(
        """
SELECT * FROM gmi.activate_verified_self_registered_account(
    :p_authorization_attempt_id,
    :p_provider_subject,
    :p_normalized_email,
    :p_identity_lock_key,
    :p_email_lock_key,
    :p_session_lock_key,
    :p_user_id,
    :p_external_identity_id,
    :p_session_id,
    :p_session_token_hash,
    :p_activation_replay_digest,
    :p_safe_client_metadata,
    :p_observed_at,
    :p_self_registration_completed_event_id,
    :p_account_activated_event_id,
    :p_session_issued_event_id,
    :p_self_registration_failed_event_id,
    :p_correlation_id
)
"""
    )
    .bindparams(
        bindparam("p_authorization_attempt_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_provider_subject", type_=Text()),
        bindparam("p_normalized_email", type_=Text()),
        bindparam("p_identity_lock_key", type_=BigInteger()),
        bindparam("p_email_lock_key", type_=BigInteger()),
        bindparam("p_session_lock_key", type_=BigInteger()),
        bindparam("p_user_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_external_identity_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_session_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_session_token_hash", type_=LargeBinary()),
        bindparam("p_activation_replay_digest", type_=LargeBinary()),
        bindparam("p_safe_client_metadata", type_=JSONB()),
        bindparam("p_observed_at", type_=DateTime(timezone=True)),
        bindparam(
            "p_self_registration_completed_event_id",
            type_=POSTGRESQL_UUID(as_uuid=True),
        ),
        bindparam("p_account_activated_event_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_session_issued_event_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam(
            "p_self_registration_failed_event_id",
            type_=POSTGRESQL_UUID(as_uuid=True),
        ),
        bindparam("p_correlation_id", type_=POSTGRESQL_UUID(as_uuid=True)),
    )
    .columns(
        outcome=Text(),
        authorization_attempt_id=POSTGRESQL_UUID(as_uuid=True),
        user_id=POSTGRESQL_UUID(as_uuid=True),
        external_identity_id=POSTGRESQL_UUID(as_uuid=True),
        session_id=POSTGRESQL_UUID(as_uuid=True),
        activated_at=DateTime(timezone=True),
        session_created_at=DateTime(timezone=True),
        idle_expires_at=DateTime(timezone=True),
        absolute_expires_at=DateTime(timezone=True),
        replayed=Boolean(),
    )
)

_SIGN_IN_STATEMENT = (
    text(
        """
SELECT * FROM gmi.sign_in_existing_binding_and_issue_application_session(
    :p_authorization_attempt_id,
    :p_provider_subject,
    :p_normalized_email,
    :p_identity_lock_key,
    :p_email_lock_key,
    :p_user_session_set_lock_key,
    :p_session_digest_lock_key,
    :p_expected_external_identity_id,
    :p_expected_user_id,
    :p_session_id,
    :p_session_token_hash,
    :p_sign_in_replay_digest,
    :p_safe_client_metadata,
    :p_observed_at,
    :p_login_succeeded_event_id,
    :p_session_issued_event_id,
    :p_terminal_event_id,
    :p_correlation_id
)
"""
    )
    .bindparams(
        bindparam("p_authorization_attempt_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_provider_subject", type_=Text()),
        bindparam("p_normalized_email", type_=Text()),
        bindparam("p_identity_lock_key", type_=BigInteger()),
        bindparam("p_email_lock_key", type_=BigInteger()),
        bindparam("p_user_session_set_lock_key", type_=BigInteger()),
        bindparam("p_session_digest_lock_key", type_=BigInteger()),
        bindparam(
            "p_expected_external_identity_id", type_=POSTGRESQL_UUID(as_uuid=True)
        ),
        bindparam("p_expected_user_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_session_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_session_token_hash", type_=LargeBinary()),
        bindparam("p_sign_in_replay_digest", type_=LargeBinary()),
        bindparam("p_safe_client_metadata", type_=JSONB()),
        bindparam("p_observed_at", type_=DateTime(timezone=True)),
        bindparam("p_login_succeeded_event_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_session_issued_event_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_terminal_event_id", type_=POSTGRESQL_UUID(as_uuid=True)),
        bindparam("p_correlation_id", type_=POSTGRESQL_UUID(as_uuid=True)),
    )
    .columns(
        outcome=Text(),
        authorization_attempt_id=POSTGRESQL_UUID(as_uuid=True),
        user_id=POSTGRESQL_UUID(as_uuid=True),
        external_identity_id=POSTGRESQL_UUID(as_uuid=True),
        session_id=POSTGRESQL_UUID(as_uuid=True),
        signed_in_at=DateTime(timezone=True),
        session_created_at=DateTime(timezone=True),
        idle_expires_at=DateTime(timezone=True),
        absolute_expires_at=DateTime(timezone=True),
        replayed=Boolean(),
    )
)


def _uuid(value: object) -> UUID:
    if not isinstance(value, UUID):
        raise PersistenceValidationError()
    return value


def _optional_uuid(value: object) -> UUID | None:
    if value is None:
        return None
    return _uuid(value)


def _utc(value: object) -> datetime:
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise PersistenceValidationError()
    return value.astimezone(UTC)


def _optional_utc(value: object) -> datetime | None:
    if value is None:
        return None
    return _utc(value)


def _bytes(value: object, length: int) -> bytes:
    if type(value) is not bytes or len(value) != length:
        raise PersistenceValidationError()
    return memoryview(value).tobytes()


def _optional_bytes(value: object, length: int) -> bytes | None:
    if value is None:
        return None
    return _bytes(value, length)


def _bounded_text(value: object, maximum_bytes: int) -> str:
    if type(value) is not str or value != value.strip():
        raise PersistenceValidationError()
    try:
        byte_length = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        raise PersistenceValidationError() from None
    if not 1 <= byte_length <= maximum_bytes or any(
        unicodedata.category(character) == "Cc" for character in value
    ):
        raise PersistenceValidationError()
    return value


def _optional_text(value: object, maximum_bytes: int) -> str | None:
    if value is None:
        return None
    return _bounded_text(value, maximum_bytes)


def _intent(value: object) -> OidcAuthorizationIntent:
    if type(value) is not str or value not in _INTENTS:
        raise PersistenceValidationError()
    return cast(OidcAuthorizationIntent, value)


def _optional_intent(value: object) -> OidcAuthorizationIntent | None:
    if value is None:
        return None
    return _intent(value)


def _bool(value: object) -> bool:
    if type(value) is not bool:
        raise PersistenceValidationError()
    return value


def _integer(value: object, *, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise PersistenceValidationError()
    return value


def _project_create(row: RowMapping) -> OidcAuthorizationAttemptCreateResult:
    return OidcAuthorizationAttemptCreateResult(
        authorization_attempt_id=_uuid(row["authorization_attempt_id"]),
        created_at=_utc(row["created_at"]),
        expires_at=_utc(row["expires_at"]),
        replayed=_bool(row["replayed"]),
    )


def _project_consume(row: RowMapping) -> OidcAuthorizationAttemptConsumeResult:
    raw_outcome = row["outcome"]
    if raw_outcome not in ("consumed", "unavailable"):
        raise PersistenceValidationError()
    return OidcAuthorizationAttemptConsumeResult(
        outcome=cast(OidcAuthorizationConsumeOutcome, raw_outcome),
        authorization_attempt_id=_optional_uuid(row["authorization_attempt_id"]),
        provider_issuer=_optional_text(row["provider_issuer"], 2048),
        client_identity=_optional_text(row["client_identity"], 255),
        intent=_optional_intent(row["intent"]),
        nonce_digest=_optional_bytes(row["nonce_digest"], 32),
        sealed_pkce_verifier=_optional_bytes(row["sealed_pkce_verifier"], 61),
        sealing_key_id=(
            None
            if row["sealing_key_id"] is None
            else _validate_key_id(row["sealing_key_id"])
        ),
        return_destination=(
            None
            if row["return_destination"] is None
            else _validate_return_destination(row["return_destination"])
        ),
        created_at=_optional_utc(row["created_at"]),
        expires_at=_optional_utc(row["expires_at"]),
        consumed_at=_optional_utc(row["consumed_at"]),
    )


def _project_failure(row: RowMapping) -> OidcAuthorizationAttemptFailureResult:
    raw_outcome = row["outcome"]
    if raw_outcome not in ("failed", "unavailable"):
        raise PersistenceValidationError()
    return OidcAuthorizationAttemptFailureResult(
        outcome=cast(OidcAuthorizationFailureOutcome, raw_outcome),
        failed_at=_optional_utc(row["failed_at"]),
        replayed=_bool(row["replayed"]),
    )


def _project_cleanup(row: RowMapping) -> OidcAuthorizationAttemptCleanupResult:
    return OidcAuthorizationAttemptCleanupResult(
        deleted_count=_integer(row["deleted_count"], minimum=0, maximum=500)
    )


def _project_activation(row: RowMapping) -> VerifiedSelfRegistrationActivationResult:
    raw_outcome = row["outcome"]
    if raw_outcome not in ("activated", "binding_ready", "unavailable"):
        raise PersistenceValidationError()
    return VerifiedSelfRegistrationActivationResult(
        outcome=cast(VerifiedSelfRegistrationActivationOutcome, raw_outcome),
        authorization_attempt_id=_optional_uuid(row["authorization_attempt_id"]),
        user_id=_optional_uuid(row["user_id"]),
        external_identity_id=_optional_uuid(row["external_identity_id"]),
        session_id=_optional_uuid(row["session_id"]),
        activated_at=_optional_utc(row["activated_at"]),
        session_created_at=_optional_utc(row["session_created_at"]),
        idle_expires_at=_optional_utc(row["idle_expires_at"]),
        absolute_expires_at=_optional_utc(row["absolute_expires_at"]),
        replayed=_bool(row["replayed"]),
    )


def _project_sign_in(row: RowMapping) -> ExistingBindingSignInSessionResult:
    raw_outcome = row["outcome"]
    if raw_outcome not in ("issued", "unavailable"):
        raise PersistenceValidationError()
    return ExistingBindingSignInSessionResult(
        outcome=cast(ExistingBindingSignInSessionOutcome, raw_outcome),
        authorization_attempt_id=_optional_uuid(row["authorization_attempt_id"]),
        user_id=_optional_uuid(row["user_id"]),
        external_identity_id=_optional_uuid(row["external_identity_id"]),
        session_id=_optional_uuid(row["session_id"]),
        signed_in_at=_optional_utc(row["signed_in_at"]),
        session_created_at=_optional_utc(row["session_created_at"]),
        idle_expires_at=_optional_utc(row["idle_expires_at"]),
        absolute_expires_at=_optional_utc(row["absolute_expires_at"]),
        replayed=_bool(row["replayed"]),
    )


def _project_touch(row: RowMapping) -> CurrentApplicationSessionTouchResult:
    raw_outcome = row["outcome"]
    if type(raw_outcome) is not str or raw_outcome not in (
        "available",
        "unavailable",
    ):
        raise PersistenceValidationError()
    return CurrentApplicationSessionTouchResult(
        outcome=cast(CurrentApplicationSessionTouchOutcome, raw_outcome),
        user_id=_optional_uuid(row["user_id"]),
        session_id=_optional_uuid(row["session_id"]),
        last_seen_at=_optional_utc(row["last_seen_at"]),
        idle_expires_at=_optional_utc(row["idle_expires_at"]),
        timestamps_updated=_bool(row["timestamps_updated"]),
    )


def _project_revoke(row: RowMapping) -> CurrentApplicationSessionRevocationResult:
    raw_outcome = row["outcome"]
    if type(raw_outcome) is not str or raw_outcome not in (
        "revoked",
        "unavailable",
    ):
        raise PersistenceValidationError()
    return CurrentApplicationSessionRevocationResult(
        outcome=cast(CurrentApplicationSessionRevocationOutcome, raw_outcome),
        user_id=_optional_uuid(row["user_id"]),
        session_id=_optional_uuid(row["session_id"]),
        revoked_at=_optional_utc(row["revoked_at"]),
        revocation_reason=_optional_text(row["revocation_reason"], 64),
    )


def _project_revoke_one_other(
    row: RowMapping,
) -> OtherApplicationSessionRevocationResult:
    raw_outcome = row["outcome"]
    if type(raw_outcome) is not str or raw_outcome not in (
        "revoked",
        "unavailable",
    ):
        raise PersistenceValidationError()
    return OtherApplicationSessionRevocationResult(
        outcome=cast(OtherApplicationSessionRevocationOutcome, raw_outcome),
        user_id=_optional_uuid(row["user_id"]),
        session_id=_optional_uuid(row["session_id"]),
        revoked_at=_optional_utc(row["revoked_at"]),
        revocation_reason=_optional_text(row["revocation_reason"], 64),
    )


def _project_revoke_all(row: RowMapping) -> AllApplicationSessionsRevocationResult:
    raw_outcome = row["outcome"]
    if type(raw_outcome) is not str or raw_outcome not in (
        "revoked",
        "unavailable",
    ):
        raise PersistenceValidationError()
    return AllApplicationSessionsRevocationResult(
        outcome=cast(AllApplicationSessionsRevocationOutcome, raw_outcome),
        user_id=_optional_uuid(row["user_id"]),
        revoked_at=_optional_utc(row["revoked_at"]),
        revoked_count=(
            None
            if row["revoked_count"] is None
            else _integer(row["revoked_count"], minimum=1, maximum=10)
        ),
    )


def _project_rotation(row: RowMapping) -> ApplicationSessionRotationResult:
    raw_outcome = row["outcome"]
    if type(raw_outcome) is not str or raw_outcome not in (
        "rotated",
        "unavailable",
    ):
        raise PersistenceValidationError()
    return ApplicationSessionRotationResult(
        outcome=cast(ApplicationSessionRotationOutcome, raw_outcome),
        user_id=_optional_uuid(row["user_id"]),
        session_id=_optional_uuid(row["session_id"]),
        last_seen_at=_optional_utc(row["last_seen_at"]),
        idle_expires_at=_optional_utc(row["idle_expires_at"]),
        absolute_expires_at=_optional_utc(row["absolute_expires_at"]),
        rotation_counter=(
            None
            if row["rotation_counter"] is None
            else _integer(row["rotation_counter"], minimum=1, maximum=2_147_483_647)
        ),
    )


def _validate_key_id(value: object) -> str:
    if type(value) is not str or _KEY_ID.fullmatch(value) is None:
        raise PersistenceValidationError()
    return value


def _validate_return_destination(value: object) -> str:
    if type(value) is not str or _RETURN_DESTINATION.fullmatch(value) is None:
        raise PersistenceValidationError()
    return value


class PostgresqlAuthPersistenceGateway:
    """Invoke the bounded auth functions through one caller-owned Session."""

    __slots__ = (
        "_active_guard",
        "_password_candidate",
        "_session",
        "_research_session_policy",
        "_revalidate",
    )

    def __init__(
        self,
        session: Session,
        active_guard: Callable[[], None],
        *,
        password_candidate: bool = False,
        research_session_policy: str = "r5-fresh-auth-300-v1",
        revalidate: Callable[[UUID], None] | None = None,
    ) -> None:
        self._revalidate = revalidate
        from game_market_intel.authentication.research_session_policy import (
            DEFAULT_POLICIES,
            RESEARCH_POLICIES,
        )

        if research_session_policy not in DEFAULT_POLICIES or (
            research_session_policy in RESEARCH_POLICIES and not password_candidate
        ):
            raise PersistenceValidationError()
        self._research_session_policy = research_session_policy
        self._session = session
        self._active_guard = active_guard
        self._password_candidate = password_candidate

    def __repr__(self) -> str:
        return "PostgresqlAuthPersistenceGateway()"

    def session_revocation_intent(
        self, command: RevocationIntentCommand
    ) -> RevocationIntentResult:
        self._active_guard()
        from game_market_intel.authentication.research_session_policy import (
            RESEARCH_POLICIES,
        )

        if self._research_session_policy not in RESEARCH_POLICIES:
            raise PersistenceValidationError()
        from game_market_intel.storage.postgresql.research_session_gateway import (
            revocation_intent_command,
        )

        try:
            return revocation_intent_command(self._session, command)
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def _one(
        self,
        statement: TextualSelect,
        parameters: Mapping[str, object],
        expected_keys: tuple[str, ...],
        projector: Callable[[RowMapping], _T],
        *,
        password_request: (
            ExistingBindingSignInSessionRequest
            | VerifiedSelfRegistrationActivationRequest
            | None
        ) = None,
    ) -> _T:
        policy_active = False
        issuance_policy = self._research_session_policy
        if (
            isinstance(password_request, ExistingBindingSignInSessionRequest)
            and password_request.device_session_mode is not None
        ):
            if not self._password_candidate or issuance_policy != V3:
                raise PersistenceValidationError()
            issuance_policy = V4
        try:
            if self._password_candidate and password_request is not None:
                if self._research_session_policy != "r5-fresh-auth-300-v1":
                    self._session.execute(
                        text(
                            "SELECT set_config("
                            "'app.research_session_policy',:policy,true)"
                        ),
                        {"policy": issuance_policy},
                    )
                policy_active = (
                    self._session.execute(
                        text("SELECT gmi.password_policy_lock()")
                    ).scalar_one()
                    is True
                )
                if issuance_policy == V4 and not policy_active:
                    raise PersistenceValidationError()
                if policy_active:
                    prepared = self._session.execute(
                        text(
                            "SELECT gmi.prepare_password_authentication("
                            ":attempt,:auth,:iat,:session)"
                        ),
                        {
                            "attempt": password_request.authorization_attempt_id,
                            "auth": password_request.verified_auth_time,
                            "iat": password_request.verified_issued_at,
                            "session": password_request.session_id,
                        },
                    ).scalar_one()
                    if prepared is False:
                        from game_market_intel.authentication.business_session import (
                            SessionAuthorizationRequired,
                        )

                        raise SessionAuthorizationRequired()
                    if prepared is not True:
                        raise PersistenceValidationError()
            rows = self._session.execute(statement, parameters).mappings().all()
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None
        if len(rows) != 1 or tuple(rows[0].keys()) != expected_keys:
            raise PersistenceValidationError()
        try:
            result = projector(rows[0])
            if policy_active and password_request is not None:
                if not isinstance(
                    result,
                    (
                        ExistingBindingSignInSessionResult,
                        VerifiedSelfRegistrationActivationResult,
                    ),
                ):
                    raise PersistenceValidationError()
                if (
                    isinstance(result, VerifiedSelfRegistrationActivationResult)
                    and result.outcome == "binding_ready"
                ):
                    return result
                if result.outcome != "unavailable":
                    if self._research_session_policy != "r5-fresh-auth-300-v1":
                        return cast(
                            _T,
                            issued_research_session(
                                self._session,
                                result,
                                password_request.session_token_hash,
                                expected_policy=issuance_policy,
                            ),
                        )
                    auth_time = password_request.verified_auth_time
                    if (
                        auth_time is None
                        or result.absolute_expires_at is None
                        or result.idle_expires_at is None
                    ):
                        raise PersistenceValidationError()
                    deadline = min(
                        result.absolute_expires_at,
                        datetime.fromtimestamp(auth_time, UTC) + timedelta(seconds=300),
                    )
                    accepted = self._session.execute(
                        text(
                            "SELECT gmi.password_session_guard("
                            ":owner,:session,:digest,:deadline)"
                        ),
                        {
                            "owner": result.user_id,
                            "session": result.session_id,
                            "digest": password_request.session_token_hash,
                            "deadline": deadline,
                        },
                    ).scalar_one()
                    if accepted is not True:
                        raise PersistenceValidationError()
                    return cast(
                        _T,
                        replace(
                            result,
                            absolute_expires_at=deadline,
                            idle_expires_at=min(result.idle_expires_at, deadline),
                            password_policy_applied=True,
                        ),
                    )
            return result
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None
        except (KeyError, TypeError, ValueError):
            raise PersistenceValidationError() from None

    def sign_in_existing_binding_and_issue_application_session(
        self,
        request: ExistingBindingSignInSessionRequest,
    ) -> ExistingBindingSignInSessionResult:
        self._active_guard()
        if type(request) is not ExistingBindingSignInSessionRequest:
            raise PersistenceValidationError()
        if self._revalidate is not None:
            self._revalidate(request.expected_user_id)
        return self._one(
            _SIGN_IN_STATEMENT,
            {
                "p_authorization_attempt_id": request.authorization_attempt_id,
                "p_provider_subject": request.provider_subject,
                "p_normalized_email": request.normalized_email,
                "p_identity_lock_key": request.identity_lock_key,
                "p_email_lock_key": request.email_lock_key,
                "p_user_session_set_lock_key": request.user_session_set_lock_key,
                "p_session_digest_lock_key": request.session_digest_lock_key,
                "p_expected_external_identity_id": (
                    request.expected_external_identity_id
                ),
                "p_expected_user_id": request.expected_user_id,
                "p_session_id": request.session_id,
                "p_session_token_hash": request.session_token_hash,
                "p_sign_in_replay_digest": request.sign_in_replay_digest,
                "p_safe_client_metadata": dict(request.safe_client_metadata),
                "p_observed_at": request.observed_at,
                "p_login_succeeded_event_id": request.login_succeeded_event_id,
                "p_session_issued_event_id": request.session_issued_event_id,
                "p_terminal_event_id": request.terminal_event_id,
                "p_correlation_id": request.correlation_id,
            },
            _SIGN_IN_KEYS,
            _project_sign_in,
            password_request=request,
        )

    def revoke_one_other_own_application_session(
        self,
        request: OtherApplicationSessionRevocationRequest,
    ) -> OtherApplicationSessionRevocationResult:
        self._active_guard()
        if type(request) is not OtherApplicationSessionRevocationRequest:
            raise PersistenceValidationError()
        return self._one(
            _REVOKE_ONE_OTHER_STATEMENT,
            {
                "p_expected_user_id": request.expected_user_id,
                "p_current_session_id": request.current_session_id,
                "p_current_session_token_hash": request.current_session_token_hash,
                "p_target_session_id": request.target_session_id,
                "p_user_session_set_lock_key": request.user_session_set_lock_key,
                "p_observed_at": request.observed_at,
                "p_session_revoked_event_id": request.session_revoked_event_id,
                "p_correlation_id": request.correlation_id,
            },
            _REVOKE_ONE_OTHER_KEYS,
            _project_revoke_one_other,
        )

    def revoke_all_application_sessions(
        self,
        request: AllApplicationSessionsRevocationRequest,
    ) -> AllApplicationSessionsRevocationResult:
        self._active_guard()
        if type(request) is not AllApplicationSessionsRevocationRequest:
            raise PersistenceValidationError()
        return self._one(
            _REVOKE_ALL_STATEMENT,
            {
                "p_expected_user_id": request.expected_user_id,
                "p_current_session_id": request.current_session_id,
                "p_current_session_token_hash": request.current_session_token_hash,
                "p_user_session_set_lock_key": request.user_session_set_lock_key,
                "p_observed_at": request.observed_at,
                "p_all_sessions_revoked_event_id": (
                    request.all_sessions_revoked_event_id
                ),
                "p_correlation_id": request.correlation_id,
            },
            _REVOKE_ALL_KEYS,
            _project_revoke_all,
        )

    def rotate_application_session(
        self,
        request: ApplicationSessionRotationRequest,
    ) -> ApplicationSessionRotationResult:
        self._active_guard()
        if type(request) is not ApplicationSessionRotationRequest:
            raise PersistenceValidationError()
        return self._one(
            _ROTATE_STATEMENT,
            {
                "p_expected_user_id": request.expected_user_id,
                "p_current_session_id": request.current_session_id,
                "p_current_session_token_hash": request.current_session_token_hash,
                "p_new_session_token_hash": request.new_session_token_hash,
                "p_user_session_set_lock_key": request.user_session_set_lock_key,
                "p_new_session_digest_lock_key": (request.new_session_digest_lock_key),
                "p_safe_client_metadata": dict(request.safe_client_metadata),
                "p_observed_at": request.observed_at,
                "p_session_rotated_event_id": request.session_rotated_event_id,
                "p_correlation_id": request.correlation_id,
            },
            _ROTATE_KEYS,
            _project_rotation,
        )

    def touch_current_application_session(
        self,
        request: CurrentApplicationSessionTouchRequest,
    ) -> CurrentApplicationSessionTouchResult:
        self._active_guard()
        if type(request) is not CurrentApplicationSessionTouchRequest:
            raise PersistenceValidationError()
        from game_market_intel.authentication.business_session import (
            SessionAuthorizationRequired,
        )
        from game_market_intel.authentication.password_revalidation_scope import (
            completing_only,
            protected_session,
        )

        if self._revalidate is not None and not completing_only():
            try:
                with protected_session(
                    request.expected_user_id,
                    request.current_session_id,
                    request.current_session_token_hash,
                ):
                    self._revalidate(request.expected_user_id)
            except SessionAuthorizationRequired:
                return CurrentApplicationSessionTouchResult(
                    "unavailable", None, None, None, None, False
                )
        if self._password_candidate:
            from game_market_intel.storage.postgresql.research_session_gateway import (
                resolve_research_session,
            )

            try:
                result = resolve_research_session(self._session, request)
            except SQLAlchemyError as error:
                raise translate_postgresql_error(error) from None
            if result is not None:
                return result
        return self._one(
            _TOUCH_STATEMENT,
            {
                "p_expected_user_id": request.expected_user_id,
                "p_current_session_id": request.current_session_id,
                "p_current_session_token_hash": request.current_session_token_hash,
                "p_user_session_set_lock_key": request.user_session_set_lock_key,
                "p_observed_at": request.observed_at,
                "p_session_touched_event_id": request.session_touched_event_id,
                "p_correlation_id": request.correlation_id,
            },
            _TOUCH_KEYS,
            _project_touch,
        )

    def revoke_current_application_session(
        self,
        request: CurrentApplicationSessionRevocationRequest,
    ) -> CurrentApplicationSessionRevocationResult:
        self._active_guard()
        if type(request) is not CurrentApplicationSessionRevocationRequest:
            raise PersistenceValidationError()
        return self._one(
            _REVOKE_STATEMENT,
            {
                "p_expected_user_id": request.expected_user_id,
                "p_current_session_id": request.current_session_id,
                "p_current_session_token_hash": request.current_session_token_hash,
                "p_user_session_set_lock_key": request.user_session_set_lock_key,
                "p_observed_at": request.observed_at,
                "p_session_revoked_event_id": request.session_revoked_event_id,
                "p_correlation_id": request.correlation_id,
            },
            _REVOKE_KEYS,
            _project_revoke,
        )

    def activate_verified_self_registered_account(
        self,
        request: VerifiedSelfRegistrationActivationRequest,
    ) -> VerifiedSelfRegistrationActivationResult:
        self._active_guard()
        if type(request) is not VerifiedSelfRegistrationActivationRequest:
            raise PersistenceValidationError()
        from game_market_intel.authentication.password_revalidation_scope import (
            first_binding_owner,
        )

        binding_owner = first_binding_owner()
        if binding_owner is not None:
            if binding_owner != request.user_id or self._revalidate is None:
                raise PersistenceValidationError()
            # The handoff committed the lawful binding; no AuthDB lock spans I/O.
            self._revalidate(request.user_id)
        return self._one(
            _ACTIVATION_STATEMENT,
            {
                "p_authorization_attempt_id": request.authorization_attempt_id,
                "p_provider_subject": request.provider_subject,
                "p_normalized_email": request.normalized_email,
                "p_identity_lock_key": request.identity_lock_key,
                "p_email_lock_key": request.email_lock_key,
                "p_session_lock_key": request.session_lock_key,
                "p_user_id": request.user_id,
                "p_external_identity_id": request.external_identity_id,
                "p_session_id": request.session_id,
                "p_session_token_hash": request.session_token_hash,
                "p_activation_replay_digest": request.activation_replay_digest,
                "p_safe_client_metadata": dict(request.safe_client_metadata),
                "p_observed_at": request.observed_at,
                "p_self_registration_completed_event_id": (
                    request.self_registration_completed_event_id
                ),
                "p_account_activated_event_id": request.account_activated_event_id,
                "p_session_issued_event_id": request.session_issued_event_id,
                "p_self_registration_failed_event_id": (
                    request.self_registration_failed_event_id
                ),
                "p_correlation_id": request.correlation_id,
            },
            _ACTIVATION_KEYS,
            _project_activation,
            password_request=request,
        )

    def create_oidc_authorization_attempt(
        self,
        *,
        authorization_attempt_id: UUID,
        handle_digest: bytes,
        provider_issuer: str,
        client_identity: str,
        intent: OidcAuthorizationIntent,
        state_digest: bytes,
        nonce_digest: bytes,
        sealed_pkce_verifier: bytes,
        sealing_key_id: str,
        return_destination: str,
        created_at: datetime,
        expires_at: datetime,
        correlation_id: UUID,
        authorization_started_event_id: UUID,
        self_registration_started_event_id: UUID | None,
    ) -> OidcAuthorizationAttemptCreateResult:
        self._active_guard()
        attempt_id = _uuid(authorization_attempt_id)
        copied_handle = _bytes(handle_digest, 32)
        issuer = _bounded_text(provider_issuer, 2048)
        client = _bounded_text(client_identity, 255)
        validated_intent = _intent(intent)
        copied_state = _bytes(state_digest, 32)
        copied_nonce = _bytes(nonce_digest, 32)
        copied_envelope = _bytes(sealed_pkce_verifier, 61)
        if copied_envelope[0] != 1:
            raise PersistenceValidationError()
        key_id = _validate_key_id(sealing_key_id)
        destination = _validate_return_destination(return_destination)
        normalized_created = _utc(created_at)
        normalized_expires = _utc(expires_at)
        if normalized_expires != normalized_created + timedelta(minutes=8):
            raise PersistenceValidationError()
        correlation = _uuid(correlation_id)
        started_event = _uuid(authorization_started_event_id)
        registration_event = (
            None
            if self_registration_started_event_id is None
            else _uuid(self_registration_started_event_id)
        )
        if (validated_intent == "sign_up") != (registration_event is not None):
            raise PersistenceValidationError()
        result = self._one(
            _CREATE_STATEMENT,
            {
                "p_authorization_attempt_id": attempt_id,
                "p_handle_digest": copied_handle,
                "p_provider_issuer": issuer,
                "p_client_identity": client,
                "p_intent": validated_intent,
                "p_state_digest": copied_state,
                "p_nonce_digest": copied_nonce,
                "p_sealed_pkce_verifier": copied_envelope,
                "p_sealing_key_id": key_id,
                "p_return_destination": destination,
                "p_created_at": normalized_created,
                "p_expires_at": normalized_expires,
                "p_correlation_id": correlation,
                "p_authorization_started_event_id": started_event,
                "p_self_registration_started_event_id": registration_event,
            },
            _CREATE_KEYS,
            _project_create,
        )
        if self._password_candidate:
            try:
                marked = self._session.execute(
                    text("SELECT gmi.mark_password_auth_attempt(:attempt)"),
                    {"attempt": attempt_id},
                ).scalar_one()
            except SQLAlchemyError as error:
                raise translate_postgresql_error(error) from None
            if marked is not True:
                raise PersistenceValidationError()
        return result

    def consume_oidc_authorization_attempt(
        self,
        *,
        handle_digest: bytes,
        state_digest: bytes,
        observed_at: datetime,
        audit_event_id: UUID,
        correlation_id: UUID,
    ) -> OidcAuthorizationAttemptConsumeResult:
        self._active_guard()
        return self._one(
            _CONSUME_STATEMENT,
            {
                "p_handle_digest": _bytes(handle_digest, 32),
                "p_state_digest": _bytes(state_digest, 32),
                "p_observed_at": _utc(observed_at),
                "p_audit_event_id": _uuid(audit_event_id),
                "p_correlation_id": _uuid(correlation_id),
            },
            _CONSUME_KEYS,
            _project_consume,
        )

    def record_oidc_authorization_attempt_failure(
        self,
        *,
        authorization_attempt_id: UUID,
        failure_category: OidcAuthorizationFailureCategory,
        observed_at: datetime,
        audit_event_id: UUID,
        correlation_id: UUID,
    ) -> OidcAuthorizationAttemptFailureResult:
        self._active_guard()
        if (
            type(failure_category) is not str
            or failure_category not in _POST_CONSUME_FAILURES
        ):
            raise PersistenceValidationError()
        return self._one(
            _FAILURE_STATEMENT,
            {
                "p_authorization_attempt_id": _uuid(authorization_attempt_id),
                "p_failure_category": failure_category,
                "p_observed_at": _utc(observed_at),
                "p_audit_event_id": _uuid(audit_event_id),
                "p_correlation_id": _uuid(correlation_id),
            },
            _FAILURE_KEYS,
            _project_failure,
        )

    def cleanup_oidc_authorization_attempts(
        self,
        *,
        observed_at: datetime,
        max_rows: int,
    ) -> OidcAuthorizationAttemptCleanupResult:
        self._active_guard()
        return self._one(
            _CLEANUP_STATEMENT,
            {
                "p_observed_at": _utc(observed_at),
                "p_max_rows": _integer(max_rows, minimum=1, maximum=500),
            },
            _CLEANUP_KEYS,
            _project_cleanup,
        )
