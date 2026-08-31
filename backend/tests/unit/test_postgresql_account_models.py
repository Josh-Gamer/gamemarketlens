from __future__ import annotations

import ast
from pathlib import Path
from typing import cast

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Integer,
    String,
    Table,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import BYTEA, JSONB
from sqlalchemy.dialects.postgresql import UUID as POSTGRESQL_UUID
from sqlalchemy.orm import RelationshipProperty

from game_market_intel.storage.postgresql import (
    POSTGRESQL_METADATA,
    SAFE_CLIENT_METADATA_MAX_BYTES,
    TOKEN_HASH_BYTE_LENGTH,
    USER_ROLES,
    USER_STATUSES,
    ApplicationSessionRow,
    ExternalIdentityRow,
    UserRow,
)

EXPECTED_COLUMNS = {
    "users": (
        "user_id",
        "role",
        "status",
        "created_at",
        "updated_at",
        "deleted_at",
    ),
    "external_identities": (
        "external_identity_id",
        "user_id",
        "issuer",
        "subject",
        "normalized_email",
        "email_verified",
        "created_at",
        "last_seen_at",
    ),
    "application_sessions": (
        "session_id",
        "user_id",
        "session_token_hash",
        "created_at",
        "last_seen_at",
        "idle_expires_at",
        "absolute_expires_at",
        "revoked_at",
        "revocation_reason",
        "rotation_counter",
        "safe_client_metadata",
    ),
}

EXPECTED_NULLABLE = {
    "users": {"deleted_at"},
    "external_identities": {"normalized_email"},
    "application_sessions": {"revoked_at", "revocation_reason"},
}

EXPECTED_CONSTRAINT_NAMES = {
    "users": {
        "ck_users_deleted_state",
        "ck_users_role_allowed",
        "ck_users_status_allowed",
        "ck_users_updated_at_not_before_created_at",
        "pk_users",
    },
    "external_identities": {
        "ck_external_identities_issuer_auth_lexical",
        "ck_external_identities_issuer_bounded",
        "ck_external_identities_last_seen_at_not_before_created_at",
        "ck_external_identities_normalized_email_auth_lexical",
        "ck_external_identities_normalized_email_bounded",
        "ck_external_identities_subject_auth_lexical",
        "ck_external_identities_subject_bounded",
        "ck_external_identities_verified_email_present",
        "fk_external_identities_user_id_users",
        "pk_external_identities",
        "uq_external_identities_issuer_subject",
        "uq_external_identities_normalized_email",
        "uq_external_identities_user_id",
    },
    "application_sessions": {
        "ck_application_sessions_absolute_expires_at_after_created_at",
        "ck_application_sessions_idle_expires_at_after_created_at",
        "ck_application_sessions_idle_expiry_not_after_absolute_expiry",
        "ck_application_sessions_last_seen_at_not_after_absolute_expiry",
        "ck_application_sessions_last_seen_at_not_before_created_at",
        "ck_application_sessions_revocation_reason_state",
        "ck_application_sessions_revoked_at_not_before_created_at",
        "ck_application_sessions_rotation_counter_nonnegative",
        "ck_application_sessions_safe_client_metadata_object",
        "ck_application_sessions_safe_client_metadata_size",
        "ck_application_sessions_session_token_hash_length",
        "fk_application_sessions_user_id_users",
        "pk_application_sessions",
        "uq_application_sessions_session_token_hash",
    },
}

EXPECTED_INDEXES = {
    "users": set(),
    "external_identities": {"ix_external_identities_user_id"},
    "application_sessions": {
        "ix_application_sessions_absolute_expires_at",
        "ix_application_sessions_user_active_order",
        "ix_application_sessions_user_absolute_expiry",
        "ix_application_sessions_user_id",
    },
}


def test_exact_account_adapter_private_mappings_use_shared_metadata() -> None:
    mapped_classes = {
        UserRow,
        ExternalIdentityRow,
        ApplicationSessionRow,
    }

    assert USER_ROLES == ("user", "operator_admin")
    assert USER_STATUSES == (
        "active",
        "disabled",
        "deletion_pending",
        "deleted",
    )
    assert TOKEN_HASH_BYTE_LENGTH == 32
    assert SAFE_CLIENT_METADATA_MAX_BYTES == 4096
    assert {cast(Table, mapped.__table__).name for mapped in mapped_classes} == set(
        EXPECTED_COLUMNS
    )
    assert all(mapped.metadata is POSTGRESQL_METADATA for mapped in mapped_classes)
    assert all(mapped.__table__.schema == "gmi" for mapped in mapped_classes)
    assert {f"gmi.{table_name}" for table_name in EXPECTED_COLUMNS}.issubset(
        POSTGRESQL_METADATA.tables
    )


def test_columns_types_nullability_and_application_ownership_are_exact() -> None:
    for table_name, expected_names in EXPECTED_COLUMNS.items():
        table = POSTGRESQL_METADATA.tables[f"gmi.{table_name}"]
        assert tuple(table.columns.keys()) == expected_names
        assert {column.name for column in table.columns if column.nullable} == (
            EXPECTED_NULLABLE[table_name]
        )
        assert all(column.default is None for column in table.columns)
        assert all(column.server_default is None for column in table.columns)
        assert all(column.server_onupdate is None for column in table.columns)
        assert all(column.identity is None for column in table.columns)

    assert isinstance(UserRow.__table__.c.user_id.type, POSTGRESQL_UUID)
    assert UserRow.__table__.c.user_id.type.as_uuid is True
    assert isinstance(UserRow.__table__.c.role.type, String)
    assert UserRow.__table__.c.role.type.length == 32
    assert isinstance(ExternalIdentityRow.__table__.c.issuer.type, String)
    assert ExternalIdentityRow.__table__.c.issuer.type.length == 2048
    assert isinstance(ExternalIdentityRow.__table__.c.email_verified.type, Boolean)
    assert isinstance(
        ApplicationSessionRow.__table__.c.session_token_hash.type,
        BYTEA,
    )
    assert isinstance(ApplicationSessionRow.__table__.c.rotation_counter.type, Integer)
    assert isinstance(
        ApplicationSessionRow.__table__.c.safe_client_metadata.type, JSONB
    )

    timestamp_columns = {
        column
        for table_name in EXPECTED_COLUMNS
        for table in (POSTGRESQL_METADATA.tables[f"gmi.{table_name}"],)
        for column in table.columns
        if column.name.endswith("_at")
    }
    assert timestamp_columns
    assert all(
        isinstance(column.type, DateTime) and column.type.timezone
        for column in timestamp_columns
    )


def test_relational_names_uniqueness_and_indexes_are_exact() -> None:
    for table_name in EXPECTED_COLUMNS:
        table = POSTGRESQL_METADATA.tables[f"gmi.{table_name}"]
        assert {constraint.name for constraint in table.constraints} == (
            EXPECTED_CONSTRAINT_NAMES[table_name]
        )
        assert {index.name for index in table.indexes} == EXPECTED_INDEXES[table_name]
        assert all(not index.unique for index in table.indexes)
        assert all(
            foreign_key.ondelete is None and foreign_key.onupdate is None
            for foreign_key in table.foreign_keys
        )

    identity_table = cast(Table, ExternalIdentityRow.__table__)
    session_table = cast(Table, ApplicationSessionRow.__table__)
    identity_unique = next(
        constraint
        for constraint in identity_table.constraints
        if isinstance(constraint, UniqueConstraint)
        if constraint.name == "uq_external_identities_issuer_subject"
    )
    assert tuple(identity_unique.columns.keys()) == ("issuer", "subject")
    identity_user_unique = next(
        constraint
        for constraint in identity_table.constraints
        if isinstance(constraint, UniqueConstraint)
        if constraint.name == "uq_external_identities_user_id"
    )
    assert tuple(identity_user_unique.columns.keys()) == ("user_id",)
    identity_email_unique = next(
        constraint
        for constraint in identity_table.constraints
        if isinstance(constraint, UniqueConstraint)
        if constraint.name == "uq_external_identities_normalized_email"
    )
    assert tuple(identity_email_unique.columns.keys()) == ("normalized_email",)
    assert (
        identity_email_unique.dialect_options["postgresql"]["nulls_not_distinct"]
        is False
    )
    session_unique = next(
        constraint
        for constraint in session_table.constraints
        if isinstance(constraint, UniqueConstraint)
        if constraint.name == "uq_application_sessions_session_token_hash"
    )
    assert tuple(session_unique.columns.keys()) == ("session_token_hash",)
    active_order = next(
        index
        for index in session_table.indexes
        if index.name == "ix_application_sessions_user_active_order"
    )
    assert tuple(active_order.columns.keys()) == (
        "user_id",
        "last_seen_at",
        "created_at",
        "session_id",
    )
    assert str(active_order.dialect_options["postgresql"]["where"]) == (
        "revoked_at IS NULL"
    )


def test_checks_cover_hash_width_and_bounded_json_object() -> None:
    checks = {
        constraint.name: str(constraint.sqltext)
        for table_name in EXPECTED_COLUMNS
        for table in (POSTGRESQL_METADATA.tables[f"gmi.{table_name}"],)
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }

    assert (
        "octet_length(session_token_hash) = 32"
        in checks["ck_application_sessions_session_token_hash_length"]
    )
    assert (
        "jsonb_typeof(safe_client_metadata) = 'object'"
        in checks["ck_application_sessions_safe_client_metadata_object"]
    )
    assert (
        "octet_length(safe_client_metadata::text) <= 4096"
        in checks["ck_application_sessions_safe_client_metadata_size"]
    )
    for check_name in (
        "ck_external_identities_issuer_auth_lexical",
        "ck_external_identities_subject_auth_lexical",
        "ck_external_identities_normalized_email_auth_lexical",
    ):
        assert "octet_length" in checks[check_name]
        assert "[[:cntrl:]]" in checks[check_name]
    normalized_email_check = checks[
        "ck_external_identities_normalized_email_auth_lexical"
    ]
    assert "normalized_email ~ '^[^@]+@[a-z0-9.-]+$'" in normalized_email_check
    assert "split_part(normalized_email, '@', 2) !~ '\\.\\.'" in (
        normalized_email_check
    )


def test_mappings_have_no_relationships_enums_or_sensitive_columns() -> None:
    mapped_classes = (
        UserRow,
        ExternalIdentityRow,
        ApplicationSessionRow,
    )
    forbidden_column_fragments = (
        "password",
        "plaintext",
        "access_token",
        "refresh_token",
        "cookie",
        "csrf",
        "ip_address",
        "user_agent",
        "fingerprint",
        "browser_history",
        "provider_state",
        "review",
    )

    for mapped_class in mapped_classes:
        assert not any(
            isinstance(property_, RelationshipProperty)
            for property_ in mapped_class.__mapper__.attrs
        )
        for column in mapped_class.__table__.columns:
            assert column.type.__class__.__name__.lower() != "enum"
            assert not any(
                fragment in column.name for fragment in forbidden_column_fragments
            )
    assert set(ApplicationSessionRow.__table__.columns.keys()) == set(
        EXPECTED_COLUMNS["application_sessions"]
    )


def test_migration_is_linear_bounded_and_reversible() -> None:
    migration_path = (
        Path(__file__).resolve().parents[2] / "alembic/versions/"
        "g16c0002_create_account_identity_invitation_session_foundation.py"
    )
    source = migration_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    assignments = {
        node.target.id: ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.value is not None
        and node.target.id
        in {"revision", "down_revision", "branch_labels", "depends_on"}
    }

    assert assignments == {
        "revision": "g16c0002",
        "down_revision": "g16b0001",
        "branch_labels": None,
        "depends_on": None,
    }
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    create_tables = [
        ast.literal_eval(call.args[0])
        for call in calls
        if isinstance(call.func, ast.Attribute) and call.func.attr == "create_table"
    ]
    drop_tables = [
        ast.literal_eval(call.args[0])
        for call in calls
        if isinstance(call.func, ast.Attribute) and call.func.attr == "drop_table"
    ]
    assert create_tables == [
        "users",
        "external_identities",
        "invitations",
        "application_sessions",
    ]
    assert drop_tables == [
        "application_sessions",
        "invitations",
        "external_identities",
        "users",
    ]
    forbidden_fragments = (
        "CASCADE",
        "IF EXISTS",
        "IF NOT EXISTS",
        "CREATE EXTENSION",
        "CREATE ROLE",
        "GRANT ",
        "CREATE POLICY",
        "ENABLE ROW LEVEL SECURITY",
        "INSERT INTO",
    )
    assert not any(fragment in source for fragment in forbidden_fragments)
