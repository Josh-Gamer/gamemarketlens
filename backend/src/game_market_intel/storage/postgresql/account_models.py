"""Adapter-private account-foundation mappings for PostgreSQL."""

from __future__ import annotations

from datetime import datetime
from typing import Final
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import BYTEA, JSONB, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as POSTGRESQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from game_market_intel.storage.postgresql.base import PostgresqlBase

USER_ROLES: Final[tuple[str, ...]] = ("user", "operator_admin")
USER_STATUSES: Final[tuple[str, ...]] = (
    "active",
    "disabled",
    "deletion_pending",
    "deleted",
)
TOKEN_HASH_BYTE_LENGTH: Final = 32
SAFE_CLIENT_METADATA_MAX_BYTES: Final = 4096


class UserRow(PostgresqlBase):
    """Private relational user state without authentication credentials."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'operator_admin')",
            name="role_allowed",
        ),
        CheckConstraint(
            "status IN ('active', 'disabled', 'deletion_pending', 'deleted')",
            name="status_allowed",
        ),
        CheckConstraint(
            "updated_at >= created_at",
            name="updated_at_not_before_created_at",
        ),
        CheckConstraint(
            "(status = 'deleted' AND deleted_at IS NOT NULL "
            "AND deleted_at >= created_at) OR "
            "(status <> 'deleted' AND deleted_at IS NULL)",
            name="deleted_state",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        primary_key=True,
    )
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )


class ExternalIdentityRow(PostgresqlBase):
    """Private issuer-and-subject identity binding."""

    __tablename__ = "external_identities"
    __table_args__ = (
        UniqueConstraint(
            "issuer",
            "subject",
            name="uq_external_identities_issuer_subject",
        ),
        CheckConstraint(
            "issuer = btrim(issuer) AND char_length(issuer) BETWEEN 1 AND 2048",
            name="issuer_bounded",
        ),
        CheckConstraint(
            "char_length(subject) BETWEEN 1 AND 512",
            name="subject_bounded",
        ),
        CheckConstraint(
            "normalized_email IS NULL OR "
            "(normalized_email = btrim(normalized_email) "
            "AND char_length(normalized_email) BETWEEN 1 AND 320)",
            name="normalized_email_bounded",
        ),
        CheckConstraint(
            "NOT email_verified OR normalized_email IS NOT NULL",
            name="verified_email_present",
        ),
        CheckConstraint(
            "last_seen_at >= created_at",
            name="last_seen_at_not_before_created_at",
        ),
        Index("ix_external_identities_user_id", "user_id"),
    )

    external_identity_id: Mapped[UUID] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        primary_key=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        ForeignKey("gmi.users.user_id"),
        nullable=False,
    )
    issuer: Mapped[str] = mapped_column(String(2048), nullable=False)
    subject: Mapped[str] = mapped_column(String(512), nullable=False)
    normalized_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )


class InvitationRow(PostgresqlBase):
    """Private invitation lifecycle state with hash-only token storage."""

    __tablename__ = "invitations"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_invitations_token_hash"),
        CheckConstraint(
            "invited_email = btrim(invited_email) "
            "AND char_length(invited_email) BETWEEN 1 AND 320",
            name="invited_email_bounded",
        ),
        CheckConstraint(
            f"octet_length(token_hash) = {TOKEN_HASH_BYTE_LENGTH}",
            name="token_hash_length",
        ),
        CheckConstraint(
            "expires_at > created_at",
            name="expires_at_after_created_at",
        ),
        CheckConstraint(
            "(consumed_at IS NULL) = (consumed_by_user_id IS NULL)",
            name="consumed_state",
        ),
        CheckConstraint(
            "consumed_at IS NULL OR consumed_at >= created_at",
            name="consumed_at_not_before_created_at",
        ),
        CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="revoked_at_not_before_created_at",
        ),
        CheckConstraint(
            "consumed_at IS NULL OR revoked_at IS NULL",
            name="consumed_or_revoked",
        ),
        Index("ix_invitations_invited_email", "invited_email"),
        Index("ix_invitations_expires_at", "expires_at"),
        Index("ix_invitations_consumed_by_user_id", "consumed_by_user_id"),
    )

    invitation_id: Mapped[UUID] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        primary_key=True,
    )
    invited_email: Mapped[str] = mapped_column(String(320), nullable=False)
    token_hash: Mapped[bytes] = mapped_column(BYTEA, nullable=False)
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
    consumed_by_user_id: Mapped[UUID | None] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        ForeignKey("gmi.users.user_id"),
        nullable=True,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )


class ApplicationSessionRow(PostgresqlBase):
    """Private server-side session state with hash-only token storage."""

    __tablename__ = "application_sessions"
    __table_args__ = (
        UniqueConstraint(
            "session_token_hash",
            name="uq_application_sessions_session_token_hash",
        ),
        CheckConstraint(
            f"octet_length(session_token_hash) = {TOKEN_HASH_BYTE_LENGTH}",
            name="session_token_hash_length",
        ),
        CheckConstraint(
            "last_seen_at >= created_at",
            name="last_seen_at_not_before_created_at",
        ),
        CheckConstraint(
            "last_seen_at <= absolute_expires_at",
            name="last_seen_at_not_after_absolute_expiry",
        ),
        CheckConstraint(
            "idle_expires_at > created_at",
            name="idle_expires_at_after_created_at",
        ),
        CheckConstraint(
            "idle_expires_at <= absolute_expires_at",
            name="idle_expiry_not_after_absolute_expiry",
        ),
        CheckConstraint(
            "absolute_expires_at > created_at",
            name="absolute_expires_at_after_created_at",
        ),
        CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="revoked_at_not_before_created_at",
        ),
        CheckConstraint(
            "revocation_reason IS NULL OR "
            "(revoked_at IS NOT NULL AND revocation_reason = btrim(revocation_reason) "
            "AND char_length(revocation_reason) BETWEEN 1 AND 120)",
            name="revocation_reason_state",
        ),
        CheckConstraint(
            "rotation_counter >= 0",
            name="rotation_counter_nonnegative",
        ),
        CheckConstraint(
            "jsonb_typeof(safe_client_metadata) = 'object'",
            name="safe_client_metadata_object",
        ),
        CheckConstraint(
            f"octet_length(safe_client_metadata::text) "
            f"<= {SAFE_CLIENT_METADATA_MAX_BYTES}",
            name="safe_client_metadata_size",
        ),
        Index("ix_application_sessions_user_id", "user_id"),
        Index("ix_application_sessions_absolute_expires_at", "absolute_expires_at"),
        Index(
            "ix_application_sessions_user_absolute_expiry",
            "user_id",
            "absolute_expires_at",
        ),
    )

    session_id: Mapped[UUID] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        primary_key=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        POSTGRESQL_UUID(as_uuid=True),
        ForeignKey("gmi.users.user_id"),
        nullable=False,
    )
    session_token_hash: Mapped[bytes] = mapped_column(BYTEA, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )
    idle_expires_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )
    absolute_expires_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )
    revocation_reason: Mapped[str | None] = mapped_column(String(120), nullable=True)
    rotation_counter: Mapped[int] = mapped_column(Integer, nullable=False)
    safe_client_metadata: Mapped[dict[str, object]] = mapped_column(
        JSONB,
        nullable=False,
    )
