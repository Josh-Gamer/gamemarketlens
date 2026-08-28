"""create account identity invitation session foundation

Revision ID: g16c0002
Revises: g16b0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "g16c0002"
down_revision: str | Sequence[str] | None = "g16b0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the four account-foundation tables."""

    op.create_table(
        "users",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(status = 'deleted' AND deleted_at IS NOT NULL "
            "AND deleted_at >= created_at) OR "
            "(status <> 'deleted' AND deleted_at IS NULL)",
            name=op.f("ck_users_deleted_state"),
        ),
        sa.CheckConstraint(
            "role IN ('user', 'operator_admin')",
            name=op.f("ck_users_role_allowed"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'disabled', 'deletion_pending', 'deleted')",
            name=op.f("ck_users_status_allowed"),
        ),
        sa.CheckConstraint(
            "updated_at >= created_at",
            name=op.f("ck_users_updated_at_not_before_created_at"),
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_users")),
        schema="gmi",
    )
    op.create_table(
        "external_identities",
        sa.Column(
            "external_identity_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("issuer", sa.String(length=2048), nullable=False),
        sa.Column("subject", sa.String(length=512), nullable=False),
        sa.Column("normalized_email", sa.String(length=320), nullable=True),
        sa.Column("email_verified", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "issuer = btrim(issuer) AND char_length(issuer) BETWEEN 1 AND 2048",
            name=op.f("ck_external_identities_issuer_bounded"),
        ),
        sa.CheckConstraint(
            "last_seen_at >= created_at",
            name=op.f("ck_external_identities_last_seen_at_not_before_created_at"),
        ),
        sa.CheckConstraint(
            "normalized_email IS NULL OR "
            "(normalized_email = btrim(normalized_email) "
            "AND char_length(normalized_email) BETWEEN 1 AND 320)",
            name=op.f("ck_external_identities_normalized_email_bounded"),
        ),
        sa.CheckConstraint(
            "char_length(subject) BETWEEN 1 AND 512",
            name=op.f("ck_external_identities_subject_bounded"),
        ),
        sa.CheckConstraint(
            "NOT email_verified OR normalized_email IS NOT NULL",
            name=op.f("ck_external_identities_verified_email_present"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["gmi.users.user_id"],
            name=op.f("fk_external_identities_user_id_users"),
        ),
        sa.PrimaryKeyConstraint(
            "external_identity_id",
            name=op.f("pk_external_identities"),
        ),
        sa.UniqueConstraint(
            "issuer",
            "subject",
            name="uq_external_identities_issuer_subject",
        ),
        schema="gmi",
    )
    op.create_index(
        "ix_external_identities_user_id",
        "external_identities",
        ["user_id"],
        unique=False,
        schema="gmi",
    )
    op.create_table(
        "invitations",
        sa.Column("invitation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invited_email", sa.String(length=320), nullable=False),
        sa.Column("token_hash", postgresql.BYTEA(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(consumed_at IS NULL) = (consumed_by_user_id IS NULL)",
            name=op.f("ck_invitations_consumed_state"),
        ),
        sa.CheckConstraint(
            "consumed_at IS NULL OR consumed_at >= created_at",
            name=op.f("ck_invitations_consumed_at_not_before_created_at"),
        ),
        sa.CheckConstraint(
            "consumed_at IS NULL OR revoked_at IS NULL",
            name=op.f("ck_invitations_consumed_or_revoked"),
        ),
        sa.CheckConstraint(
            "expires_at > created_at",
            name=op.f("ck_invitations_expires_at_after_created_at"),
        ),
        sa.CheckConstraint(
            "invited_email = btrim(invited_email) "
            "AND char_length(invited_email) BETWEEN 1 AND 320",
            name=op.f("ck_invitations_invited_email_bounded"),
        ),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name=op.f("ck_invitations_revoked_at_not_before_created_at"),
        ),
        sa.CheckConstraint(
            "octet_length(token_hash) = 32",
            name=op.f("ck_invitations_token_hash_length"),
        ),
        sa.ForeignKeyConstraint(
            ["consumed_by_user_id"],
            ["gmi.users.user_id"],
            name=op.f("fk_invitations_consumed_by_user_id_users"),
        ),
        sa.PrimaryKeyConstraint("invitation_id", name=op.f("pk_invitations")),
        sa.UniqueConstraint(
            "token_hash",
            name="uq_invitations_token_hash",
        ),
        schema="gmi",
    )
    op.create_index(
        "ix_invitations_consumed_by_user_id",
        "invitations",
        ["consumed_by_user_id"],
        unique=False,
        schema="gmi",
    )
    op.create_index(
        "ix_invitations_expires_at",
        "invitations",
        ["expires_at"],
        unique=False,
        schema="gmi",
    )
    op.create_index(
        "ix_invitations_invited_email",
        "invitations",
        ["invited_email"],
        unique=False,
        schema="gmi",
    )
    op.create_table(
        "application_sessions",
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_token_hash", postgresql.BYTEA(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idle_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.String(length=120), nullable=True),
        sa.Column("rotation_counter", sa.Integer(), nullable=False),
        sa.Column("safe_client_metadata", postgresql.JSONB(), nullable=False),
        sa.CheckConstraint(
            "absolute_expires_at > created_at",
            name=op.f("ck_application_sessions_absolute_expires_at_after_created_at"),
        ),
        sa.CheckConstraint(
            "idle_expires_at > created_at",
            name=op.f("ck_application_sessions_idle_expires_at_after_created_at"),
        ),
        sa.CheckConstraint(
            "idle_expires_at <= absolute_expires_at",
            name=op.f("ck_application_sessions_idle_expiry_not_after_absolute_expiry"),
        ),
        sa.CheckConstraint(
            "last_seen_at >= created_at",
            name=op.f("ck_application_sessions_last_seen_at_not_before_created_at"),
        ),
        sa.CheckConstraint(
            "last_seen_at <= absolute_expires_at",
            name=op.f("ck_application_sessions_last_seen_at_not_after_absolute_expiry"),
        ),
        sa.CheckConstraint(
            "revocation_reason IS NULL OR "
            "(revoked_at IS NOT NULL AND revocation_reason = btrim(revocation_reason) "
            "AND char_length(revocation_reason) BETWEEN 1 AND 120)",
            name=op.f("ck_application_sessions_revocation_reason_state"),
        ),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name=op.f("ck_application_sessions_revoked_at_not_before_created_at"),
        ),
        sa.CheckConstraint(
            "rotation_counter >= 0",
            name=op.f("ck_application_sessions_rotation_counter_nonnegative"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(safe_client_metadata) = 'object'",
            name=op.f("ck_application_sessions_safe_client_metadata_object"),
        ),
        sa.CheckConstraint(
            "octet_length(safe_client_metadata::text) <= 4096",
            name=op.f("ck_application_sessions_safe_client_metadata_size"),
        ),
        sa.CheckConstraint(
            "octet_length(session_token_hash) = 32",
            name=op.f("ck_application_sessions_session_token_hash_length"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["gmi.users.user_id"],
            name=op.f("fk_application_sessions_user_id_users"),
        ),
        sa.PrimaryKeyConstraint(
            "session_id",
            name=op.f("pk_application_sessions"),
        ),
        sa.UniqueConstraint(
            "session_token_hash",
            name="uq_application_sessions_session_token_hash",
        ),
        schema="gmi",
    )
    op.create_index(
        "ix_application_sessions_absolute_expires_at",
        "application_sessions",
        ["absolute_expires_at"],
        unique=False,
        schema="gmi",
    )
    op.create_index(
        "ix_application_sessions_user_absolute_expiry",
        "application_sessions",
        ["user_id", "absolute_expires_at"],
        unique=False,
        schema="gmi",
    )
    op.create_index(
        "ix_application_sessions_user_id",
        "application_sessions",
        ["user_id"],
        unique=False,
        schema="gmi",
    )


def downgrade() -> None:
    """Drop the four account-foundation tables in reverse dependency order."""

    op.drop_table("application_sessions", schema="gmi")
    op.drop_table("invitations", schema="gmi")
    op.drop_table("external_identities", schema="gmi")
    op.drop_table("users", schema="gmi")
