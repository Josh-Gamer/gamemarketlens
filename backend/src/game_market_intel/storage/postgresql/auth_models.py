"""Adapter-private PostgreSQL mappings for bounded authentication persistence."""

from __future__ import annotations

from datetime import datetime
from typing import Final
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Index,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import BYTEA, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as POSTGRESQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from game_market_intel.storage.postgresql.base import PostgresqlBase

AUTH_DIGEST_BYTE_LENGTH: Final = 32
SEALED_PKCE_ENVELOPE_BYTE_LENGTH: Final = 61
OIDC_AUTHORIZATION_INTENTS: Final = (
    "sign_in",
    "sign_up",
    "operator_step_up",
)
OIDC_AUTHORIZATION_FAILURE_CATEGORIES: Final = (
    "expired",
    "state_mismatch",
    "callback_rejected",
    "provider_unavailable",
    "provider_rejected",
    "token_validation_failed",
    "sealed_verifier_unavailable",
    "registration_paused",
    "activation_intent_rejected",
    "identity_conflict",
    "normalized_email_conflict",
    "account_unavailable",
    "session_issuance_conflict",
    "sign_in_intent_rejected",
    "identity_not_found",
    "session_capacity_reached",
)
SELF_REGISTRATION_ACTIVATION_FAILURE_CATEGORIES: Final = (
    "registration_paused",
    "activation_intent_rejected",
    "identity_conflict",
    "normalized_email_conflict",
    "account_unavailable",
    "session_issuance_conflict",
)
EXISTING_BINDING_SIGN_IN_FAILURE_CATEGORIES: Final = (
    "sign_in_intent_rejected",
    "identity_not_found",
    "account_unavailable",
    "normalized_email_conflict",
    "session_issuance_conflict",
    "session_capacity_reached",
)
AUTHENTICATION_CONTROL_SINGLETON_ID: Final = 1


class AuthenticationControlStateRow(PostgresqlBase):
    """Private registration-control singleton owned by database migration state."""

    __tablename__ = "authentication_control_state"
    __table_args__ = (
        CheckConstraint("singleton_id = 1", name="singleton"),
        CheckConstraint("version >= 1", name="version"),
        CheckConstraint(
            "isfinite(created_at) AND isfinite(changed_at) "
            "AND changed_at >= created_at",
            name="time",
        ),
        CheckConstraint(
            "(version = 1 AND changed_by IS NULL AND change_reason IS NULL "
            "AND created_at = changed_at) OR (version > 1 "
            "AND changed_by IS NOT NULL AND change_reason IS NOT NULL "
            "AND change_reason = btrim(change_reason) "
            "AND octet_length(change_reason) BETWEEN 1 AND 120 "
            "AND change_reason !~ '[[:cntrl:]]')",
            name="change",
        ),
    )

    singleton_id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    registration_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    version: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )
    changed_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )
    changed_by: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True), nullable=True
    )
    change_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class OidcAuthorizationAttemptRow(PostgresqlBase):
    """Private hash-only OIDC authorization-attempt state."""

    __tablename__ = "oidc_authorization_attempts"
    __table_args__ = (
        UniqueConstraint(
            "handle_digest",
            name="uq_oidc_authorization_attempts_handle_digest",
        ),
        UniqueConstraint(
            "state_digest",
            name="uq_oidc_authorization_attempts_state_digest",
        ),
        UniqueConstraint(
            "nonce_digest",
            name="uq_oidc_authorization_attempts_nonce_digest",
        ),
        CheckConstraint(
            "octet_length(handle_digest) = 32",
            name="handle_digest_32",
        ),
        CheckConstraint(
            "octet_length(state_digest) = 32",
            name="state_digest_32",
        ),
        CheckConstraint(
            "octet_length(nonce_digest) = 32",
            name="nonce_digest_32",
        ),
        CheckConstraint(
            "octet_length(provider_issuer) BETWEEN 1 AND 2048 "
            "AND provider_issuer = btrim(provider_issuer) "
            "AND provider_issuer !~ '[[:cntrl:]]'",
            name="issuer",
        ),
        CheckConstraint(
            "octet_length(client_identity) BETWEEN 1 AND 255 "
            "AND client_identity = btrim(client_identity) "
            "AND client_identity !~ '[[:cntrl:]]'",
            name="client",
        ),
        CheckConstraint(
            "intent IN ('sign_in', 'sign_up', 'operator_step_up')",
            name="intent",
        ),
        CheckConstraint(
            "octet_length(sealed_pkce_verifier) = 61 "
            "AND get_byte(sealed_pkce_verifier, 0) = 1",
            name="envelope",
        ),
        CheckConstraint(
            "sealing_key_id ~ '^[A-Za-z0-9_-]{1,16}$'",
            name="key_id",
        ),
        CheckConstraint(
            "return_destination ~ '^[a-z][a-z0-9_]{0,63}$'",
            name="return_destination",
        ),
        CheckConstraint(
            "isfinite(created_at) AND isfinite(expires_at) "
            "AND expires_at = created_at + INTERVAL '8 minutes' "
            "AND (consumed_at IS NULL OR "
            "(isfinite(consumed_at) AND consumed_at >= created_at)) "
            "AND (completed_at IS NULL OR "
            "(isfinite(completed_at) AND completed_at >= created_at)) "
            "AND (failed_at IS NULL OR "
            "(isfinite(failed_at) AND failed_at >= created_at))",
            name="time",
        ),
        CheckConstraint(
            "(failed_at IS NULL) = (failure_category IS NULL)",
            name="failure_pair",
        ),
        CheckConstraint(
            "NOT (completed_at IS NOT NULL AND failed_at IS NOT NULL) "
            "AND (completed_at IS NULL OR consumed_at IS NOT NULL)",
            name="terminal_exclusive",
        ),
        CheckConstraint(
            "failure_category IS NULL OR failure_category IN ("
            "'expired', 'state_mismatch', 'callback_rejected', "
            "'provider_unavailable', 'provider_rejected', "
            "'token_validation_failed', 'sealed_verifier_unavailable', "
            "'registration_paused', 'activation_intent_rejected', "
            "'identity_conflict', 'normalized_email_conflict', "
            "'account_unavailable', 'session_issuance_conflict', "
            "'sign_in_intent_rejected', 'identity_not_found', "
            "'session_capacity_reached')",
            name="failure_category",
        ),
        CheckConstraint(
            "activation_replay_digest IS NULL "
            "OR octet_length(activation_replay_digest) = 32",
            name="activation_replay_digest_32",
        ),
        CheckConstraint(
            "sign_in_replay_digest IS NULL OR octet_length(sign_in_replay_digest) = 32",
            name="sign_in_replay_digest_32",
        ),
        CheckConstraint(
            "(completed_at IS NOT NULL AND intent = 'sign_up' "
            "AND activation_user_id IS NOT NULL "
            "AND activation_external_identity_id IS NOT NULL "
            "AND activation_session_id IS NOT NULL "
            "AND activation_replay_digest IS NOT NULL "
            "AND sign_in_user_id IS NULL "
            "AND sign_in_external_identity_id IS NULL "
            "AND sign_in_session_id IS NULL "
            "AND sign_in_replay_digest IS NULL) "
            "OR (completed_at IS NOT NULL AND intent = 'sign_in' "
            "AND activation_user_id IS NULL "
            "AND activation_external_identity_id IS NULL "
            "AND activation_session_id IS NULL "
            "AND activation_replay_digest IS NULL "
            "AND sign_in_user_id IS NOT NULL "
            "AND sign_in_external_identity_id IS NOT NULL "
            "AND sign_in_session_id IS NOT NULL "
            "AND sign_in_replay_digest IS NOT NULL) "
            "OR (failure_category = 'activation_intent_rejected' "
            "AND intent IN ('sign_in', 'operator_step_up') "
            "AND completed_at IS NULL "
            "AND activation_user_id IS NULL "
            "AND activation_external_identity_id IS NULL "
            "AND activation_session_id IS NULL "
            "AND activation_replay_digest IS NOT NULL "
            "AND sign_in_user_id IS NULL "
            "AND sign_in_external_identity_id IS NULL "
            "AND sign_in_session_id IS NULL "
            "AND sign_in_replay_digest IS NULL) "
            "OR (failure_category IN ('registration_paused', 'identity_conflict', "
            "'normalized_email_conflict', 'account_unavailable', "
            "'session_issuance_conflict') AND intent = 'sign_up' "
            "AND completed_at IS NULL "
            "AND activation_user_id IS NULL "
            "AND activation_external_identity_id IS NULL "
            "AND activation_session_id IS NULL "
            "AND activation_replay_digest IS NOT NULL "
            "AND sign_in_user_id IS NULL "
            "AND sign_in_external_identity_id IS NULL "
            "AND sign_in_session_id IS NULL "
            "AND sign_in_replay_digest IS NULL) "
            "OR (failure_category = 'sign_in_intent_rejected' "
            "AND intent IN ('sign_up', 'operator_step_up') "
            "AND completed_at IS NULL "
            "AND activation_user_id IS NULL "
            "AND activation_external_identity_id IS NULL "
            "AND activation_session_id IS NULL "
            "AND activation_replay_digest IS NULL "
            "AND sign_in_user_id IS NULL "
            "AND sign_in_external_identity_id IS NULL "
            "AND sign_in_session_id IS NULL "
            "AND sign_in_replay_digest IS NOT NULL) "
            "OR (failure_category IN ('identity_not_found', 'account_unavailable', "
            "'normalized_email_conflict', 'session_issuance_conflict', "
            "'session_capacity_reached') AND intent = 'sign_in' "
            "AND completed_at IS NULL "
            "AND activation_user_id IS NULL "
            "AND activation_external_identity_id IS NULL "
            "AND activation_session_id IS NULL "
            "AND activation_replay_digest IS NULL "
            "AND sign_in_user_id IS NULL "
            "AND sign_in_external_identity_id IS NULL "
            "AND sign_in_session_id IS NULL "
            "AND sign_in_replay_digest IS NOT NULL) "
            "OR (completed_at IS NULL "
            "AND (failure_category IS NULL OR failure_category NOT IN ("
            "'registration_paused', 'activation_intent_rejected', 'identity_conflict', "
            "'normalized_email_conflict', "
            "'account_unavailable', 'session_issuance_conflict', "
            "'sign_in_intent_rejected', 'identity_not_found', "
            "'session_capacity_reached')) "
            "AND activation_user_id IS NULL "
            "AND activation_external_identity_id IS NULL "
            "AND activation_session_id IS NULL "
            "AND activation_replay_digest IS NULL "
            "AND sign_in_user_id IS NULL "
            "AND sign_in_external_identity_id IS NULL "
            "AND sign_in_session_id IS NULL "
            "AND sign_in_replay_digest IS NULL)",
            name="completion_linkage",
        ),
        Index(
            "uq_oidc_authorization_attempts_envelope_nonce",
            "sealing_key_id",
            text("substring(sealed_pkce_verifier FROM 2 FOR 12)"),
            unique=True,
        ),
        Index(
            "ix_oidc_authorization_attempts_active_expiry",
            "expires_at",
            "authorization_attempt_id",
            postgresql_where=text(
                "consumed_at IS NULL AND completed_at IS NULL AND failed_at IS NULL"
            ),
        ),
        Index(
            "ix_oidc_authorization_attempts_consumed_pending",
            "consumed_at",
            "authorization_attempt_id",
            postgresql_where=text(
                "consumed_at IS NOT NULL AND completed_at IS NULL AND failed_at IS NULL"
            ),
        ),
        Index(
            "ix_oidc_authorization_attempts_completed",
            "completed_at",
            "authorization_attempt_id",
            postgresql_where=text("completed_at IS NOT NULL"),
        ),
        Index(
            "ix_oidc_authorization_attempts_failed",
            "failed_at",
            "authorization_attempt_id",
            postgresql_where=text("failed_at IS NOT NULL"),
        ),
        Index(
            "ix_oidc_authorization_attempts_correlation",
            "correlation_id",
            "authorization_attempt_id",
        ),
    )

    authorization_attempt_id: Mapped[UUID] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        primary_key=True,
    )
    handle_digest: Mapped[bytes] = mapped_column(BYTEA, nullable=False)
    provider_issuer: Mapped[str] = mapped_column(Text, nullable=False)
    client_identity: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[str] = mapped_column(Text, nullable=False)
    state_digest: Mapped[bytes] = mapped_column(BYTEA, nullable=False)
    nonce_digest: Mapped[bytes] = mapped_column(BYTEA, nullable=False)
    sealed_pkce_verifier: Mapped[bytes] = mapped_column(BYTEA, nullable=False)
    sealing_key_id: Mapped[str] = mapped_column(Text, nullable=False)
    return_destination: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )
    consumed_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )
    failed_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )
    failure_category: Mapped[str | None] = mapped_column(Text, nullable=True)
    correlation_id: Mapped[UUID] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        nullable=False,
    )
    activation_user_id: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True), nullable=True
    )
    activation_external_identity_id: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True), nullable=True
    )
    activation_session_id: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True), nullable=True
    )
    activation_replay_digest: Mapped[bytes | None] = mapped_column(BYTEA, nullable=True)
    sign_in_user_id: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True), nullable=True
    )
    sign_in_external_identity_id: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True), nullable=True
    )
    sign_in_session_id: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True), nullable=True
    )
    sign_in_replay_digest: Mapped[bytes | None] = mapped_column(BYTEA, nullable=True)


class SecurityAuditEventRow(PostgresqlBase):
    """Private minimal append-only security-audit event."""

    __tablename__ = "security_audit_events"
    __table_args__ = (
        CheckConstraint("isfinite(occurred_at)", name="time"),
        CheckConstraint(
            "event_name IN ('oidc_authorization_started', "
            "'self_registration_started', 'oidc_authorization_consumed', "
            "'oidc_callback_failed', 'self_registration_completed', "
            "'account_activated', 'session_issued', "
            "'self_registration_failed', 'login_succeeded', "
            "'login_failed', 'session_evicted', 'session_touched', "
            "'session_rotated', 'session_revoked', 'all_sessions_revoked')",
            name="name",
        ),
        CheckConstraint(
            "outcome IN ('started', 'consumed', 'rejected', 'unavailable', "
            "'succeeded')",
            name="outcome",
        ),
        CheckConstraint(
            "(event_name IN ('oidc_authorization_started', "
            "'self_registration_started') AND outcome = 'started' "
            "AND reason_code IS NULL) OR "
            "(event_name = 'oidc_authorization_consumed' "
            "AND outcome = 'consumed' AND reason_code IS NULL) OR "
            "(event_name = 'oidc_callback_failed' AND outcome = 'rejected' "
            "AND reason_code IN ('expired', 'state_mismatch', "
            "'callback_rejected', 'provider_rejected', "
            "'token_validation_failed')) OR "
            "(event_name = 'oidc_callback_failed' AND outcome = 'unavailable' "
            "AND reason_code IN ('provider_unavailable', "
            "'sealed_verifier_unavailable')) OR "
            "(event_name IN ('self_registration_completed', "
            "'account_activated', 'session_issued', 'login_succeeded') "
            "AND outcome = 'succeeded' AND reason_code IS NULL) OR "
            "(event_name = 'self_registration_failed' "
            "AND outcome = 'rejected' AND reason_code IN ("
            "'registration_paused', 'activation_intent_rejected', "
            "'identity_conflict', 'normalized_email_conflict', "
            "'account_unavailable', 'session_issuance_conflict')) OR "
            "(event_name = 'login_failed' "
            "AND outcome = 'rejected' AND reason_code IN ("
            "'sign_in_intent_rejected', 'identity_not_found', "
            "'account_unavailable', 'normalized_email_conflict', "
            "'session_issuance_conflict', 'session_capacity_reached')) OR "
            "(event_name = 'session_evicted' "
            "AND outcome = 'succeeded' "
            "AND reason_code = 'session_capacity_eviction') OR "
            "(event_name = 'session_touched' "
            "AND outcome = 'succeeded' AND reason_code IS NULL) OR "
            "(event_name = 'session_rotated' "
            "AND outcome = 'succeeded' AND reason_code IS NULL) OR "
            "(event_name = 'session_revoked' "
            "AND outcome = 'succeeded' AND reason_code IN ("
            "'user_logout', 'user_revoked_session')) OR "
            "(event_name = 'all_sessions_revoked' "
            "AND outcome = 'succeeded' "
            "AND reason_code = 'user_revoked_all_sessions')",
            name="reason",
        ),
        CheckConstraint("provider_alias = 'auth0'", name="provider"),
        CheckConstraint(
            "(intent IS NULL OR intent IN ("
            "'sign_in', 'sign_up', 'operator_step_up')) "
            "AND (event_name NOT IN ('oidc_authorization_started', "
            "'self_registration_started', 'oidc_authorization_consumed') "
            "OR intent IS NOT NULL) "
            "AND (event_name <> 'self_registration_started' "
            "OR intent = 'sign_up') "
            "AND (event_name NOT IN ('self_registration_completed', "
            "'account_activated', 'self_registration_failed') "
            "OR intent = 'sign_up') "
            "AND (event_name <> 'session_issued' "
            "OR intent IN ('sign_up', 'sign_in')) "
            "AND (event_name NOT IN ("
            "'login_succeeded', 'login_failed', 'session_evicted') "
            "OR intent = 'sign_in') "
            "AND (event_name NOT IN ("
            "'session_touched', 'session_rotated', 'session_revoked', "
            "'all_sessions_revoked') "
            "OR intent IS NULL)",
            name="intent",
        ),
        CheckConstraint(
            "(event_name NOT IN ('oidc_authorization_started', "
            "'self_registration_started', 'oidc_authorization_consumed') "
            "OR authorization_attempt_id IS NOT NULL) "
            "AND (event_name <> 'oidc_callback_failed' "
            "OR authorization_attempt_id IS NOT NULL "
            "OR reason_code = 'callback_rejected') "
            "AND (event_name NOT IN ('self_registration_completed', "
            "'account_activated', 'session_issued', "
            "'self_registration_failed', 'login_succeeded', 'login_failed', "
            "'session_evicted') "
            "OR authorization_attempt_id IS NOT NULL) "
            "AND (event_name NOT IN ("
            "'session_touched', 'session_rotated', 'session_revoked', "
            "'all_sessions_revoked') "
            "OR authorization_attempt_id IS NULL)",
            name="attempt",
        ),
        CheckConstraint(
            "(event_name = 'self_registration_completed' "
            "AND subject_user_id IS NOT NULL "
            "AND external_identity_id IS NOT NULL "
            "AND application_session_id IS NOT NULL) OR "
            "(event_name = 'account_activated' "
            "AND subject_user_id IS NOT NULL "
            "AND external_identity_id IS NOT NULL "
            "AND application_session_id IS NULL) OR "
            "(event_name = 'session_issued' "
            "AND subject_user_id IS NOT NULL "
            "AND external_identity_id IS NULL "
            "AND application_session_id IS NOT NULL) OR "
            "(event_name = 'self_registration_failed' "
            "AND subject_user_id IS NULL "
            "AND external_identity_id IS NULL "
            "AND application_session_id IS NULL) OR "
            "(event_name = 'login_succeeded' "
            "AND subject_user_id IS NOT NULL "
            "AND external_identity_id IS NOT NULL "
            "AND application_session_id IS NOT NULL) OR "
            "(event_name = 'login_failed' "
            "AND subject_user_id IS NULL "
            "AND external_identity_id IS NULL "
            "AND application_session_id IS NULL) OR "
            "(event_name = 'session_evicted' "
            "AND subject_user_id IS NOT NULL "
            "AND external_identity_id IS NULL "
            "AND application_session_id IS NOT NULL) OR "
            "(event_name IN ("
            "'session_touched', 'session_rotated', 'session_revoked') "
            "AND subject_user_id IS NOT NULL "
            "AND external_identity_id IS NULL "
            "AND application_session_id IS NOT NULL) OR "
            "(event_name = 'all_sessions_revoked' "
            "AND subject_user_id IS NOT NULL "
            "AND external_identity_id IS NULL "
            "AND application_session_id IS NULL) OR "
            "(event_name NOT IN ('self_registration_completed', "
            "'account_activated', 'session_issued', "
            "'self_registration_failed', 'login_succeeded', 'login_failed', "
            "'session_evicted', 'session_touched', 'session_rotated', "
            "'session_revoked', 'all_sessions_revoked') "
            "AND subject_user_id IS NULL "
            "AND external_identity_id IS NULL "
            "AND application_session_id IS NULL)",
            name="subject_links",
        ),
        Index(
            "ix_security_audit_events_occurred",
            "occurred_at",
            "security_audit_event_id",
        ),
        Index(
            "ix_security_audit_events_correlation",
            "correlation_id",
            "occurred_at",
            "security_audit_event_id",
        ),
        Index(
            "ix_security_audit_events_attempt",
            "authorization_attempt_id",
            "occurred_at",
            "security_audit_event_id",
            postgresql_where=text("authorization_attempt_id IS NOT NULL"),
        ),
        Index(
            "ix_security_audit_events_name",
            "event_name",
            "occurred_at",
            "security_audit_event_id",
        ),
        Index(
            "ix_security_audit_events_subject_user",
            "subject_user_id",
            "occurred_at",
            "security_audit_event_id",
            postgresql_where=text("subject_user_id IS NOT NULL"),
        ),
        Index(
            "ix_security_audit_events_external_identity",
            "external_identity_id",
            "occurred_at",
            "security_audit_event_id",
            postgresql_where=text("external_identity_id IS NOT NULL"),
        ),
        Index(
            "ix_security_audit_events_application_session",
            "application_session_id",
            "occurred_at",
            "security_audit_event_id",
            postgresql_where=text("application_session_id IS NOT NULL"),
        ),
    )

    security_audit_event_id: Mapped[UUID] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        primary_key=True,
    )
    occurred_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )
    event_name: Mapped[str] = mapped_column(Text, nullable=False)
    outcome: Mapped[str] = mapped_column(Text, nullable=False)
    reason_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    authorization_attempt_id: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        nullable=True,
    )
    provider_alias: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[str | None] = mapped_column(Text, nullable=True)
    correlation_id: Mapped[UUID] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        nullable=False,
    )
    subject_user_id: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True), nullable=True
    )
    external_identity_id: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True), nullable=True
    )
    application_session_id: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True), nullable=True
    )
