"""Adapter-private AuthDB-1 mappings for PostgreSQL."""

from __future__ import annotations

from datetime import datetime
from typing import Final
from uuid import UUID

from sqlalchemy import CheckConstraint, Index, Text, UniqueConstraint, text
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
)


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
            "'token_validation_failed', 'sealed_verifier_unavailable')",
            name="failure_category",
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


class SecurityAuditEventRow(PostgresqlBase):
    """Private minimal append-only security-audit event."""

    __tablename__ = "security_audit_events"
    __table_args__ = (
        CheckConstraint("isfinite(occurred_at)", name="time"),
        CheckConstraint(
            "event_name IN ('oidc_authorization_started', "
            "'self_registration_started', 'oidc_authorization_consumed', "
            "'oidc_callback_failed')",
            name="name",
        ),
        CheckConstraint(
            "outcome IN ('started', 'consumed', 'rejected', 'unavailable')",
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
            "'sealed_verifier_unavailable'))",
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
            "OR intent = 'sign_up')",
            name="intent",
        ),
        CheckConstraint(
            "(event_name NOT IN ('oidc_authorization_started', "
            "'self_registration_started', 'oidc_authorization_consumed') "
            "OR authorization_attempt_id IS NOT NULL) "
            "AND (event_name <> 'oidc_callback_failed' "
            "OR authorization_attempt_id IS NOT NULL "
            "OR reason_code = 'callback_rejected')",
            name="attempt",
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
