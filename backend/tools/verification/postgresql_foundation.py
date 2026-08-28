"""Verify the G16B-to-G16C foundation against task-owned PostgreSQL 18."""

from __future__ import annotations

import os
import re
import secrets
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final, Literal, cast
from uuid import UUID, uuid4

from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from pydantic import SecretStr
from sqlalchemy import (
    Boolean,
    DateTime,
    Integer,
    String,
    delete,
    func,
    inspect,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import BYTEA, JSONB
from sqlalchemy.dialects.postgresql import UUID as POSTGRESQL_UUID
from sqlalchemy.engine import URL, Connection, Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from game_market_intel.storage.account_records import (
    ApplicationSessionRecord,
    ExternalIdentityRecord,
    InvitationRecord,
    UserRecord,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceError,
    PersistenceNotFoundError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql import (
    POSTGRESQL_METADATA,
    ApplicationSessionRow,
    ExternalIdentityRow,
    InvitationRow,
    PostgresqlConfigurationError,
    PostgresqlPersistenceUnitOfWork,
    UserRow,
    create_postgresql_engine,
    create_postgresql_session_factory,
    parse_postgresql_url,
)

EXPECTED_ALEMBIC_ROOT: Final = "g16b0001"
EXPECTED_ALEMBIC_HEAD: Final = "g16c0002"
EXPECTED_REVISION_COUNT: Final = 2
EXPECTED_DOMAIN_TABLE_NAMES: Final = (
    "application_sessions",
    "external_identities",
    "invitations",
    "users",
)
EXPECTED_DOMAIN_TABLE_COUNT: Final = len(EXPECTED_DOMAIN_TABLE_NAMES)
MINIMUM_SERVER_VERSION_NUM: Final = 180006
MAXIMUM_SERVER_VERSION_NUM: Final = 190000
TASK_DATABASE_NAME_PATTERN: Final = re.compile(r"^gmi_g16d_[0-9a-f]{12,32}$")
BACKEND_ROOT: Final = Path(__file__).resolve().parents[2]
ALEMBIC_INI: Final = BACKEND_ROOT / "alembic.ini"

FailureCategory = Literal[
    "arguments_rejected",
    "configuration_missing",
    "configuration_rejected",
    "database_ownership_rejected",
    "connection_failed",
    "server_version_rejected",
    "database_not_empty",
    "revision_graph_rejected",
    "migration_failed",
    "schema_state_rejected",
    "mapping_state_rejected",
    "row_round_trip_failed",
    "constraint_matrix_failed",
    "transaction_rollback_failed",
    "repository_round_trip_failed",
    "repository_transition_failed",
    "unit_of_work_failed",
    "error_translation_failed",
    "metadata_drift_detected",
    "cleanup_failed",
    "unexpected_failure",
]

SAFE_FAILURE_CATEGORIES: Final[tuple[FailureCategory, ...]] = (
    "arguments_rejected",
    "configuration_missing",
    "configuration_rejected",
    "database_ownership_rejected",
    "connection_failed",
    "server_version_rejected",
    "database_not_empty",
    "revision_graph_rejected",
    "migration_failed",
    "schema_state_rejected",
    "mapping_state_rejected",
    "row_round_trip_failed",
    "constraint_matrix_failed",
    "transaction_rollback_failed",
    "repository_round_trip_failed",
    "repository_transition_failed",
    "unit_of_work_failed",
    "error_translation_failed",
    "metadata_drift_detected",
    "cleanup_failed",
    "unexpected_failure",
)


class FoundationVerificationError(RuntimeError):
    """Carry only a bounded, non-secret verification failure category."""

    def __init__(self, category: FailureCategory) -> None:
        self.category = category
        super().__init__(category)


@dataclass(frozen=True)
class SafeVerificationSummary:
    """Bounded verification fields that are safe to emit."""

    postgresql_version: str
    server_version_num: int
    alembic_root: str
    alembic_head: str
    revision_count: int
    domain_table_count: int
    mapping_parity: Literal["passed"] = "passed"
    schema_constraint_matrix: Literal["passed"] = "passed"
    repository_create_read: Literal["passed"] = "passed"
    repository_mutation_transitions: Literal["passed"] = "passed"
    unit_of_work_commit: Literal["passed"] = "passed"
    unit_of_work_rollback: Literal["passed"] = "passed"
    unit_of_work_exception_rollback: Literal["passed"] = "passed"
    safe_error_translation: Literal["passed"] = "passed"
    migration_lifecycle: Literal["passed"] = "passed"
    cleanup: Literal["passed"] = "passed"

    def to_safe_dict(self) -> dict[str, str | int]:
        """Project the exact non-secret result surface."""

        return {
            "postgresql_version": self.postgresql_version,
            "server_version_num": self.server_version_num,
            "alembic_root": self.alembic_root,
            "alembic_head": self.alembic_head,
            "revision_count": self.revision_count,
            "domain_table_count": self.domain_table_count,
            "mapping_parity": self.mapping_parity,
            "schema_constraint_matrix": self.schema_constraint_matrix,
            "repository_create_read": self.repository_create_read,
            "repository_mutation_transitions": self.repository_mutation_transitions,
            "unit_of_work_commit": self.unit_of_work_commit,
            "unit_of_work_rollback": self.unit_of_work_rollback,
            "unit_of_work_exception_rollback": self.unit_of_work_exception_rollback,
            "safe_error_translation": self.safe_error_translation,
            "upgrade/downgrade/re-upgrade": self.migration_lifecycle,
            "cleanup": self.cleanup,
        }


@dataclass(frozen=True)
class _RoundTripState:
    """Private synthetic identifiers retained only for this verification."""

    user_id: UUID
    issuer: str
    subject: str
    invitation_token_hash: bytes
    session_token_hash: bytes
    created_at: datetime


@dataclass(frozen=True)
class _RepositoryState:
    """Private synthetic repository state retained only during verification."""

    user_id: UUID
    identity_id: UUID
    invitation_id: UUID
    revoked_invitation_id: UUID
    session_id: UUID
    issuer: str
    subject: str
    invitation_token_hash: bytes
    session_token_hash: bytes
    created_at: datetime


def is_task_database_name(database_name: str) -> bool:
    """Return whether a database name is exclusively owned by this verifier."""

    return TASK_DATABASE_NAME_PATTERN.fullmatch(database_name) is not None


def is_supported_server_version(server_version_num: int) -> bool:
    """Accept PostgreSQL 18.6 or newer within major 18 only."""

    return MINIMUM_SERVER_VERSION_NUM <= server_version_num < MAXIMUM_SERVER_VERSION_NUM


def safe_failure_message(category: FailureCategory) -> str:
    """Return a bounded failure message with no underlying exception detail."""

    return f"PostgreSQL foundation verification failed safely: {category}."


def _postgresql_version(server_version_num: int) -> str:
    major = server_version_num // 10000
    minor = server_version_num % 10000
    return f"{major}.{minor}"


def _alembic_config(connection: Connection | None = None) -> Config:
    config = Config(str(ALEMBIC_INI))
    if connection is not None:
        config.attributes["connection"] = connection
    return config


def _assert_revision_graph() -> None:
    scripts = ScriptDirectory.from_config(_alembic_config())
    heads = scripts.get_heads()
    revisions = list(scripts.walk_revisions())
    by_revision = {revision.revision: revision for revision in revisions}
    if (
        heads != [EXPECTED_ALEMBIC_HEAD]
        or len(revisions) != EXPECTED_REVISION_COUNT
        or set(by_revision) != {EXPECTED_ALEMBIC_ROOT, EXPECTED_ALEMBIC_HEAD}
    ):
        raise FoundationVerificationError("revision_graph_rejected")
    root = by_revision[EXPECTED_ALEMBIC_ROOT]
    head = by_revision[EXPECTED_ALEMBIC_HEAD]
    if (
        root.down_revision is not None
        or head.down_revision != EXPECTED_ALEMBIC_ROOT
        or any(revision.is_branch_point for revision in revisions)
        or any(revision.is_merge_point for revision in revisions)
    ):
        raise FoundationVerificationError("revision_graph_rejected")


def _schema_exists(connection: Connection, schema_name: str) -> bool:
    return inspect(connection).has_schema(schema_name)


def _version_table_exists(connection: Connection) -> bool:
    return bool(
        connection.exec_driver_sql(
            "SELECT to_regclass('public.gmi_alembic_version') IS NOT NULL"
        ).scalar_one()
    )


def _non_system_schema_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_namespace "
            "WHERE nspname <> 'public' "
            "AND nspname <> 'information_schema' "
            "AND nspname NOT LIKE 'pg_%'"
        )
    )
    return int(value or 0)


def _non_system_relation_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_class AS c "
            "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
            "WHERE n.nspname NOT IN ('pg_catalog', 'information_schema') "
            "AND n.nspname NOT LIKE 'pg_%' "
            "AND c.relkind IN ('r', 'p', 'v', 'm', 'S', 'f')"
        )
    )
    return int(value or 0)


def _non_system_function_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_proc AS p "
            "JOIN pg_namespace AS n ON n.oid = p.pronamespace "
            "WHERE n.nspname NOT IN ('pg_catalog', 'information_schema') "
            "AND n.nspname NOT LIKE 'pg_%'"
        )
    )
    return int(value or 0)


def _non_system_trigger_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_trigger AS t "
            "JOIN pg_class AS c ON c.oid = t.tgrelid "
            "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
            "WHERE NOT t.tgisinternal "
            "AND n.nspname NOT IN ('pg_catalog', 'information_schema') "
            "AND n.nspname NOT LIKE 'pg_%'"
        )
    )
    return int(value or 0)


def _non_system_policy_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_policy AS p "
            "JOIN pg_class AS c ON c.oid = p.polrelid "
            "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
            "WHERE n.nspname NOT IN ('pg_catalog', 'information_schema') "
            "AND n.nspname NOT LIKE 'pg_%'"
        )
    )
    return int(value or 0)


def _schema_relation_count(connection: Connection, relkinds: str) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_class AS c "
            "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'gmi' "
            "AND c.relkind = ANY(CAST(:kinds AS char[]))"
        ),
        {"kinds": list(relkinds)},
    )
    return int(value or 0)


def _schema_function_count(connection: Connection) -> int:
    value = connection.exec_driver_sql(
        "SELECT count(*) FROM pg_proc AS p "
        "JOIN pg_namespace AS n ON n.oid = p.pronamespace "
        "WHERE n.nspname = 'gmi'"
    ).scalar_one()
    return int(value)


def _schema_trigger_count(connection: Connection) -> int:
    value = connection.exec_driver_sql(
        "SELECT count(*) FROM pg_trigger AS t "
        "JOIN pg_class AS c ON c.oid = t.tgrelid "
        "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'gmi' AND NOT t.tgisinternal"
    ).scalar_one()
    return int(value)


def _schema_policy_count(connection: Connection) -> int:
    value = connection.exec_driver_sql(
        "SELECT count(*) FROM pg_policy AS p "
        "JOIN pg_class AS c ON c.oid = p.polrelid "
        "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'gmi'"
    ).scalar_one()
    return int(value)


def _assert_initial_database_empty(connection: Connection) -> None:
    if _schema_exists(connection, "gmi") or _version_table_exists(connection):
        raise FoundationVerificationError("database_not_empty")
    counts = (
        _non_system_schema_count(connection),
        _non_system_relation_count(connection),
        _non_system_function_count(connection),
        _non_system_trigger_count(connection),
        _non_system_policy_count(connection),
    )
    if any(counts):
        raise FoundationVerificationError("database_not_empty")


def _read_server_version(connection: Connection) -> int:
    value = connection.exec_driver_sql("SHOW server_version_num").scalar_one()
    try:
        server_version_num = int(value)
    except (TypeError, ValueError):
        raise FoundationVerificationError("server_version_rejected") from None
    if not is_supported_server_version(server_version_num):
        raise FoundationVerificationError("server_version_rejected")
    return server_version_num


def _run_alembic(connection: Connection, direction: str, revision: str) -> None:
    try:
        if direction == "upgrade":
            command.upgrade(_alembic_config(connection), revision)
        elif direction == "downgrade":
            command.downgrade(_alembic_config(connection), revision)
        else:
            raise ValueError("Unknown migration direction.")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("migration_failed") from None


def _current_revision(connection: Connection) -> tuple[str, ...]:
    return tuple(
        str(value)
        for value in connection.exec_driver_sql(
            "SELECT version_num FROM public.gmi_alembic_version"
        ).scalars()
    )


def _forbidden_schema_object_counts(connection: Connection) -> tuple[int, ...]:
    return (
        _schema_relation_count(connection, "vmS"),
        _schema_function_count(connection),
        _schema_trigger_count(connection),
        _schema_policy_count(connection),
    )


def _assert_root_state(connection: Connection) -> None:
    if not _schema_exists(connection, "gmi") or not _version_table_exists(connection):
        raise FoundationVerificationError("schema_state_rejected")
    if _current_revision(connection) != (EXPECTED_ALEMBIC_ROOT,):
        raise FoundationVerificationError("schema_state_rejected")
    if inspect(connection).get_table_names(schema="gmi"):
        raise FoundationVerificationError("schema_state_rejected")
    if any(_forbidden_schema_object_counts(connection)):
        raise FoundationVerificationError("schema_state_rejected")


_EXPECTED_COLUMNS: Final = {
    "users": (
        ("user_id", "uuid", None, False),
        ("role", "varchar", 32, False),
        ("status", "varchar", 32, False),
        ("created_at", "timestamptz", None, False),
        ("updated_at", "timestamptz", None, False),
        ("deleted_at", "timestamptz", None, True),
    ),
    "external_identities": (
        ("external_identity_id", "uuid", None, False),
        ("user_id", "uuid", None, False),
        ("issuer", "varchar", 2048, False),
        ("subject", "varchar", 512, False),
        ("normalized_email", "varchar", 320, True),
        ("email_verified", "boolean", None, False),
        ("created_at", "timestamptz", None, False),
        ("last_seen_at", "timestamptz", None, False),
    ),
    "invitations": (
        ("invitation_id", "uuid", None, False),
        ("invited_email", "varchar", 320, False),
        ("token_hash", "bytea", None, False),
        ("created_at", "timestamptz", None, False),
        ("expires_at", "timestamptz", None, False),
        ("consumed_at", "timestamptz", None, True),
        ("consumed_by_user_id", "uuid", None, True),
        ("revoked_at", "timestamptz", None, True),
    ),
    "application_sessions": (
        ("session_id", "uuid", None, False),
        ("user_id", "uuid", None, False),
        ("session_token_hash", "bytea", None, False),
        ("created_at", "timestamptz", None, False),
        ("last_seen_at", "timestamptz", None, False),
        ("idle_expires_at", "timestamptz", None, False),
        ("absolute_expires_at", "timestamptz", None, False),
        ("revoked_at", "timestamptz", None, True),
        ("revocation_reason", "varchar", 120, True),
        ("rotation_counter", "integer", None, False),
        ("safe_client_metadata", "jsonb", None, False),
    ),
}

_EXPECTED_PRIMARY_KEYS: Final = {
    "users": ("pk_users", ("user_id",)),
    "external_identities": (
        "pk_external_identities",
        ("external_identity_id",),
    ),
    "invitations": ("pk_invitations", ("invitation_id",)),
    "application_sessions": ("pk_application_sessions", ("session_id",)),
}

_EXPECTED_FOREIGN_KEYS: Final = {
    "users": (),
    "external_identities": (
        (
            "fk_external_identities_user_id_users",
            ("user_id",),
            "gmi",
            "users",
            ("user_id",),
        ),
    ),
    "invitations": (
        (
            "fk_invitations_consumed_by_user_id_users",
            ("consumed_by_user_id",),
            "gmi",
            "users",
            ("user_id",),
        ),
    ),
    "application_sessions": (
        (
            "fk_application_sessions_user_id_users",
            ("user_id",),
            "gmi",
            "users",
            ("user_id",),
        ),
    ),
}

_EXPECTED_UNIQUE_CONSTRAINTS: Final = {
    "users": (),
    "external_identities": (
        ("uq_external_identities_issuer_subject", ("issuer", "subject")),
    ),
    "invitations": (("uq_invitations_token_hash", ("token_hash",)),),
    "application_sessions": (
        (
            "uq_application_sessions_session_token_hash",
            ("session_token_hash",),
        ),
    ),
}

_EXPECTED_CHECKS: Final = {
    "users": {
        "ck_users_deleted_state",
        "ck_users_role_allowed",
        "ck_users_status_allowed",
        "ck_users_updated_at_not_before_created_at",
    },
    "external_identities": {
        "ck_external_identities_issuer_bounded",
        "ck_external_identities_last_seen_at_not_before_created_at",
        "ck_external_identities_normalized_email_bounded",
        "ck_external_identities_subject_bounded",
        "ck_external_identities_verified_email_present",
    },
    "invitations": {
        "ck_invitations_consumed_at_not_before_created_at",
        "ck_invitations_consumed_or_revoked",
        "ck_invitations_consumed_state",
        "ck_invitations_expires_at_after_created_at",
        "ck_invitations_invited_email_bounded",
        "ck_invitations_revoked_at_not_before_created_at",
        "ck_invitations_token_hash_length",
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
    },
}

_EXPECTED_INDEXES: Final = {
    "users": (),
    "external_identities": (("ix_external_identities_user_id", ("user_id",)),),
    "invitations": (
        ("ix_invitations_consumed_by_user_id", ("consumed_by_user_id",)),
        ("ix_invitations_expires_at", ("expires_at",)),
        ("ix_invitations_invited_email", ("invited_email",)),
    ),
    "application_sessions": (
        (
            "ix_application_sessions_absolute_expires_at",
            ("absolute_expires_at",),
        ),
        (
            "ix_application_sessions_user_absolute_expiry",
            ("user_id", "absolute_expires_at"),
        ),
        ("ix_application_sessions_user_id", ("user_id",)),
    ),
}


def _column_type_signature(type_: object) -> tuple[str, int | None]:
    if isinstance(type_, POSTGRESQL_UUID) and type_.as_uuid:
        return ("uuid", None)
    if isinstance(type_, BYTEA):
        return ("bytea", None)
    if isinstance(type_, JSONB):
        return ("jsonb", None)
    if isinstance(type_, DateTime) and type_.timezone:
        return ("timestamptz", None)
    if isinstance(type_, String):
        return ("varchar", type_.length)
    if isinstance(type_, Boolean):
        return ("boolean", None)
    if isinstance(type_, Integer):
        return ("integer", None)
    raise FoundationVerificationError("schema_state_rejected")


def _assert_exact_table_shape(connection: Connection, table_name: str) -> None:
    inspector = inspect(connection)
    actual_columns = []
    for column in inspector.get_columns(table_name, schema="gmi"):
        type_name, length = _column_type_signature(column["type"])
        if column.get("default") is not None or column.get("identity") is not None:
            raise FoundationVerificationError("schema_state_rejected")
        actual_columns.append(
            (column["name"], type_name, length, bool(column["nullable"]))
        )
    if tuple(actual_columns) != _EXPECTED_COLUMNS[table_name]:
        raise FoundationVerificationError("schema_state_rejected")

    primary_key = inspector.get_pk_constraint(table_name, schema="gmi")
    actual_primary_key = (
        primary_key.get("name"),
        tuple(primary_key.get("constrained_columns") or ()),
    )
    if actual_primary_key != _EXPECTED_PRIMARY_KEYS[table_name]:
        raise FoundationVerificationError("schema_state_rejected")

    foreign_keys = []
    for foreign_key in inspector.get_foreign_keys(table_name, schema="gmi"):
        options = foreign_key.get("options") or {}
        if options.get("ondelete") not in (None, "NO ACTION"):
            raise FoundationVerificationError("schema_state_rejected")
        if options.get("onupdate") not in (None, "NO ACTION"):
            raise FoundationVerificationError("schema_state_rejected")
        foreign_keys.append(
            (
                foreign_key.get("name"),
                tuple(foreign_key.get("constrained_columns") or ()),
                foreign_key.get("referred_schema"),
                foreign_key.get("referred_table"),
                tuple(foreign_key.get("referred_columns") or ()),
            )
        )
    if tuple(sorted(foreign_keys)) != _EXPECTED_FOREIGN_KEYS[table_name]:
        raise FoundationVerificationError("schema_state_rejected")

    unique_constraints = tuple(
        sorted(
            (
                constraint.get("name"),
                tuple(constraint.get("column_names") or ()),
            )
            for constraint in inspector.get_unique_constraints(
                table_name,
                schema="gmi",
            )
        )
    )
    if unique_constraints != _EXPECTED_UNIQUE_CONSTRAINTS[table_name]:
        raise FoundationVerificationError("schema_state_rejected")

    check_names = {
        constraint.get("name")
        for constraint in inspector.get_check_constraints(table_name, schema="gmi")
    }
    if check_names != _EXPECTED_CHECKS[table_name]:
        raise FoundationVerificationError("schema_state_rejected")

    indexes = []
    for index in inspector.get_indexes(table_name, schema="gmi"):
        if index.get("duplicates_constraint"):
            continue
        if index.get("unique"):
            raise FoundationVerificationError("schema_state_rejected")
        indexes.append((index.get("name"), tuple(index.get("column_names") or ())))
    if tuple(sorted(indexes)) != _EXPECTED_INDEXES[table_name]:
        raise FoundationVerificationError("schema_state_rejected")


def _assert_head_state(connection: Connection) -> int:
    if not _schema_exists(connection, "gmi") or not _version_table_exists(connection):
        raise FoundationVerificationError("schema_state_rejected")
    if _current_revision(connection) != (EXPECTED_ALEMBIC_HEAD,):
        raise FoundationVerificationError("schema_state_rejected")
    table_names = tuple(sorted(inspect(connection).get_table_names(schema="gmi")))
    if table_names != EXPECTED_DOMAIN_TABLE_NAMES:
        raise FoundationVerificationError("schema_state_rejected")
    if any(_forbidden_schema_object_counts(connection)):
        raise FoundationVerificationError("schema_state_rejected")
    for table_name in EXPECTED_DOMAIN_TABLE_NAMES:
        _assert_exact_table_shape(connection, table_name)
    return len(table_names)


def _assert_base_state(connection: Connection) -> None:
    if _schema_exists(connection, "gmi"):
        raise FoundationVerificationError("schema_state_rejected")
    if _version_table_exists(connection):
        count = connection.exec_driver_sql(
            "SELECT count(*) FROM public.gmi_alembic_version"
        ).scalar_one()
        if int(count) != 0:
            raise FoundationVerificationError("schema_state_rejected")


def _include_autogenerate_object(
    _object: object,
    name: str | None,
    type_: str,
    _reflected: bool,
    _compare_to: object | None,
) -> bool:
    return not (type_ == "table" and name == "gmi_alembic_version")


def _assert_no_metadata_drift(connection: Connection) -> None:
    options: dict[str, Any] = {
        "target_metadata": POSTGRESQL_METADATA,
        "include_schemas": True,
        "version_table": "gmi_alembic_version",
        "version_table_schema": None,
        "include_object": _include_autogenerate_object,
    }
    migration_context = MigrationContext.configure(connection, opts=options)
    if compare_metadata(migration_context, POSTGRESQL_METADATA):
        raise FoundationVerificationError("metadata_drift_detected")


def _valid_user(*, user_id: UUID, now: datetime) -> UserRow:
    return UserRow(
        user_id=user_id,
        role="user",
        status="active",
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )


def _valid_identity(
    *,
    identity_id: UUID,
    user_id: UUID,
    issuer: str,
    subject: str,
    now: datetime,
) -> ExternalIdentityRow:
    return ExternalIdentityRow(
        external_identity_id=identity_id,
        user_id=user_id,
        issuer=issuer,
        subject=subject,
        normalized_email=f"g16c-{uuid4().hex}@example.invalid",
        email_verified=True,
        created_at=now,
        last_seen_at=now + timedelta(minutes=5),
    )


def _valid_invitation(
    *,
    invitation_id: UUID,
    user_id: UUID,
    token_hash: bytes,
    now: datetime,
) -> InvitationRow:
    return InvitationRow(
        invitation_id=invitation_id,
        invited_email=f"g16c-{uuid4().hex}@example.invalid",
        token_hash=token_hash,
        created_at=now,
        expires_at=now + timedelta(days=1),
        consumed_at=now + timedelta(minutes=10),
        consumed_by_user_id=user_id,
        revoked_at=None,
    )


def _valid_session(
    *,
    session_id: UUID,
    user_id: UUID,
    token_hash: bytes,
    now: datetime,
) -> ApplicationSessionRow:
    return ApplicationSessionRow(
        session_id=session_id,
        user_id=user_id,
        session_token_hash=token_hash,
        created_at=now,
        last_seen_at=now + timedelta(minutes=5),
        idle_expires_at=now + timedelta(hours=1),
        absolute_expires_at=now + timedelta(hours=8),
        revoked_at=now + timedelta(minutes=10),
        revocation_reason="synthetic-revocation",
        rotation_counter=1,
        safe_client_metadata={"client_family": "synthetic"},
    )


def _verify_row_round_trip(engine: Engine) -> _RoundTripState:
    session_factory = create_postgresql_session_factory(engine)
    now = datetime.now(UTC).replace(microsecond=0)
    user_id = uuid4()
    identity_id = uuid4()
    invitation_id = uuid4()
    session_id = uuid4()
    issuer = f"https://synthetic-{uuid4().hex}.example.invalid"
    subject = f"synthetic-{uuid4().hex}"
    invitation_token_hash = secrets.token_bytes(32)
    session_token_hash = secrets.token_bytes(32)
    rows = (
        _valid_user(user_id=user_id, now=now),
        _valid_identity(
            identity_id=identity_id,
            user_id=user_id,
            issuer=issuer,
            subject=subject,
            now=now,
        ),
        _valid_invitation(
            invitation_id=invitation_id,
            user_id=user_id,
            token_hash=invitation_token_hash,
            now=now,
        ),
        _valid_session(
            session_id=session_id,
            user_id=user_id,
            token_hash=session_token_hash,
            now=now,
        ),
    )
    try:
        with session_factory() as session:
            session.add(rows[0])
            session.flush()
            session.add_all(rows[1:])
            session.commit()
        with session_factory() as session:
            user = session.get(UserRow, user_id)
            identity = session.get(ExternalIdentityRow, identity_id)
            invitation = session.get(InvitationRow, invitation_id)
            application_session = session.get(ApplicationSessionRow, session_id)
            if (
                user is None
                or user.role != "user"
                or user.status != "active"
                or user.created_at != now
                or identity is None
                or identity.user_id != user_id
                or identity.issuer != issuer
                or identity.subject != subject
                or invitation is None
                or invitation.consumed_by_user_id != user_id
                or bytes(invitation.token_hash) != invitation_token_hash
                or application_session is None
                or application_session.user_id != user_id
                or bytes(application_session.session_token_hash) != session_token_hash
                or application_session.rotation_counter != 1
                or application_session.safe_client_metadata
                != {"client_family": "synthetic"}
            ):
                raise FoundationVerificationError("row_round_trip_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("row_round_trip_failed") from None
    return _RoundTripState(
        user_id=user_id,
        issuer=issuer,
        subject=subject,
        invitation_token_hash=invitation_token_hash,
        session_token_hash=session_token_hash,
        created_at=now,
    )


def _expect_constraint_rejection(
    session_factory: sessionmaker[Session],
    make_rows: Callable[[], Sequence[object]],
) -> None:
    with session_factory() as session:
        session.add_all(make_rows())
        try:
            session.flush()
        except IntegrityError:
            session.rollback()
            return
        session.rollback()
    raise FoundationVerificationError("constraint_matrix_failed")


def _verify_constraint_matrix(engine: Engine, state: _RoundTripState) -> None:
    session_factory = create_postgresql_session_factory(engine)
    now = state.created_at

    def user_with(**changes: object) -> UserRow:
        values: dict[str, object] = {
            "user_id": uuid4(),
            "role": "user",
            "status": "active",
            "created_at": now,
            "updated_at": now,
            "deleted_at": None,
        }
        values.update(changes)
        return UserRow(**values)

    _expect_constraint_rejection(
        session_factory,
        lambda: (user_with(role="unsupported"),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (user_with(status="unsupported"),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (user_with(status="deleted", deleted_at=None),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (user_with(updated_at=now - timedelta(seconds=1)),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            _valid_identity(
                identity_id=uuid4(),
                user_id=state.user_id,
                issuer=state.issuer,
                subject=state.subject,
                now=now,
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            ExternalIdentityRow(
                external_identity_id=uuid4(),
                user_id=state.user_id,
                issuer=f"https://synthetic-{uuid4().hex}.example.invalid",
                subject=f"synthetic-{uuid4().hex}",
                normalized_email=None,
                email_verified=True,
                created_at=now,
                last_seen_at=now,
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            _valid_identity(
                identity_id=uuid4(),
                user_id=uuid4(),
                issuer=f"https://synthetic-{uuid4().hex}.example.invalid",
                subject=f"synthetic-{uuid4().hex}",
                now=now,
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            _valid_invitation(
                invitation_id=uuid4(),
                user_id=state.user_id,
                token_hash=b"short",
                now=now,
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            _valid_invitation(
                invitation_id=uuid4(),
                user_id=state.user_id,
                token_hash=state.invitation_token_hash,
                now=now,
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            InvitationRow(
                invitation_id=uuid4(),
                invited_email=f"g16c-{uuid4().hex}@example.invalid",
                token_hash=secrets.token_bytes(32),
                created_at=now,
                expires_at=now,
                consumed_at=None,
                consumed_by_user_id=None,
                revoked_at=None,
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            InvitationRow(
                invitation_id=uuid4(),
                invited_email=f"g16c-{uuid4().hex}@example.invalid",
                token_hash=secrets.token_bytes(32),
                created_at=now,
                expires_at=now + timedelta(days=1),
                consumed_at=now + timedelta(minutes=1),
                consumed_by_user_id=None,
                revoked_at=None,
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            InvitationRow(
                invitation_id=uuid4(),
                invited_email=f"g16c-{uuid4().hex}@example.invalid",
                token_hash=secrets.token_bytes(32),
                created_at=now,
                expires_at=now + timedelta(days=1),
                consumed_at=now + timedelta(minutes=1),
                consumed_by_user_id=state.user_id,
                revoked_at=now + timedelta(minutes=2),
            ),
        ),
    )

    def session_with(**changes: object) -> ApplicationSessionRow:
        values: dict[str, object] = {
            "session_id": uuid4(),
            "user_id": state.user_id,
            "session_token_hash": secrets.token_bytes(32),
            "created_at": now,
            "last_seen_at": now,
            "idle_expires_at": now + timedelta(hours=1),
            "absolute_expires_at": now + timedelta(hours=8),
            "revoked_at": None,
            "revocation_reason": None,
            "rotation_counter": 0,
            "safe_client_metadata": {},
        }
        values.update(changes)
        return ApplicationSessionRow(**values)

    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(session_token_hash=b"short"),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(session_token_hash=state.session_token_hash),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(user_id=uuid4()),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            session_with(
                idle_expires_at=now + timedelta(hours=9),
                absolute_expires_at=now + timedelta(hours=8),
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(last_seen_at=now - timedelta(seconds=1)),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(rotation_counter=-1),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(revocation_reason="synthetic-reason"),),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (
            session_with(
                safe_client_metadata=cast(
                    dict[str, object],
                    ["synthetic-non-object"],
                )
            ),
        ),
    )
    _expect_constraint_rejection(
        session_factory,
        lambda: (session_with(safe_client_metadata={"payload": "x" * 5000}),),
    )


def _repository_user(user_id: UUID, now: datetime) -> UserRecord:
    return UserRecord(
        user_id=user_id,
        role="user",
        status="active",
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )


def _repository_identity(
    *,
    identity_id: UUID,
    user_id: UUID,
    issuer: str,
    subject: str,
    now: datetime,
) -> ExternalIdentityRecord:
    return ExternalIdentityRecord(
        external_identity_id=identity_id,
        user_id=user_id,
        issuer=issuer,
        subject=subject,
        normalized_email=f"g16d-{uuid4().hex}@example.invalid",
        email_verified=True,
        created_at=now,
        last_seen_at=now,
    )


def _repository_invitation(
    *,
    invitation_id: UUID,
    token_hash: bytes,
    now: datetime,
) -> InvitationRecord:
    return InvitationRecord(
        invitation_id=invitation_id,
        invited_email=f"g16d-{uuid4().hex}@example.invalid",
        token_hash=token_hash,
        created_at=now,
        expires_at=now + timedelta(days=1),
        consumed_at=None,
        consumed_by_user_id=None,
        revoked_at=None,
    )


def _repository_session(
    *,
    session_id: UUID,
    user_id: UUID,
    token_hash: bytes,
    now: datetime,
) -> ApplicationSessionRecord:
    return ApplicationSessionRecord(
        session_id=session_id,
        user_id=user_id,
        session_token_hash=token_hash,
        created_at=now,
        last_seen_at=now,
        idle_expires_at=now + timedelta(hours=1),
        absolute_expires_at=now + timedelta(hours=8),
        revoked_at=None,
        revocation_reason=None,
        rotation_counter=0,
        safe_client_metadata={"client_family": "synthetic"},
    )


class _SyntheticBodyError(RuntimeError):
    """Private verifier-only exception for context rollback acceptance."""


def _verify_repository_create_read_and_uow(engine: Engine) -> _RepositoryState:
    session_factory = create_postgresql_session_factory(engine)
    now = datetime.now(UTC).replace(microsecond=0)
    state = _RepositoryState(
        user_id=uuid4(),
        identity_id=uuid4(),
        invitation_id=uuid4(),
        revoked_invitation_id=uuid4(),
        session_id=uuid4(),
        issuer=f"https://synthetic-{uuid4().hex}.example.invalid",
        subject=f"synthetic-{uuid4().hex}",
        invitation_token_hash=secrets.token_bytes(32),
        session_token_hash=secrets.token_bytes(32),
        created_at=now,
    )
    try:
        committed_uow = PostgresqlPersistenceUnitOfWork(session_factory)
        with committed_uow as unit_of_work:
            shared_session = unit_of_work._session
            repositories = (
                unit_of_work.users,
                unit_of_work.external_identities,
                unit_of_work.invitations,
                unit_of_work.application_sessions,
            )
            if shared_session is None or any(
                getattr(repository, "_session", None) is not shared_session
                for repository in repositories
            ):
                raise FoundationVerificationError("unit_of_work_failed")
            unit_of_work.users.add(_repository_user(state.user_id, now))
            unit_of_work.external_identities.add(
                _repository_identity(
                    identity_id=state.identity_id,
                    user_id=state.user_id,
                    issuer=state.issuer,
                    subject=state.subject,
                    now=now,
                )
            )
            unit_of_work.invitations.add(
                _repository_invitation(
                    invitation_id=state.invitation_id,
                    token_hash=state.invitation_token_hash,
                    now=now,
                )
            )
            unit_of_work.application_sessions.add(
                _repository_session(
                    session_id=state.session_id,
                    user_id=state.user_id,
                    token_hash=state.session_token_hash,
                    now=now,
                )
            )
            unit_of_work.commit()
        if committed_uow._session is not None:
            raise FoundationVerificationError("unit_of_work_failed")

        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            user = unit_of_work.users.get(state.user_id)
            identity = unit_of_work.external_identities.get_by_issuer_subject(
                state.issuer,
                state.subject,
            )
            identities = unit_of_work.external_identities.list_for_user(
                state.user_id,
                limit=16,
            )
            invitation = unit_of_work.invitations.get_by_token_hash(
                state.invitation_token_hash
            )
            application_session = unit_of_work.application_sessions.get_by_token_hash(
                state.session_token_hash
            )
            application_sessions = unit_of_work.application_sessions.list_for_user(
                state.user_id,
                limit=100,
            )
            if (
                user != _repository_user(state.user_id, now)
                or identity is None
                or identity.external_identity_id != state.identity_id
                or identities != (identity,)
                or invitation is None
                or invitation.invitation_id != state.invitation_id
                or application_session is None
                or application_session.session_id != state.session_id
                or application_sessions != (application_session,)
            ):
                raise FoundationVerificationError("repository_round_trip_failed")

        rollback_user_id = uuid4()
        rollback_identity_id = uuid4()
        rollback_uow = PostgresqlPersistenceUnitOfWork(session_factory)
        with rollback_uow as unit_of_work:
            unit_of_work.users.add(_repository_user(rollback_user_id, now))
            unit_of_work.external_identities.add(
                _repository_identity(
                    identity_id=rollback_identity_id,
                    user_id=rollback_user_id,
                    issuer=f"https://synthetic-{uuid4().hex}.example.invalid",
                    subject=f"synthetic-{uuid4().hex}",
                    now=now,
                )
            )
            unit_of_work.rollback()
        if rollback_uow._session is not None:
            raise FoundationVerificationError("unit_of_work_failed")
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            if unit_of_work.users.get(rollback_user_id) is not None:
                raise FoundationVerificationError("unit_of_work_failed")

        exception_user_id = uuid4()
        exception_uow = PostgresqlPersistenceUnitOfWork(session_factory)
        marker = _SyntheticBodyError()
        try:
            with exception_uow as unit_of_work:
                unit_of_work.users.add(_repository_user(exception_user_id, now))
                raise marker
        except _SyntheticBodyError as error:
            if error is not marker:
                raise FoundationVerificationError("unit_of_work_failed") from None
        else:
            raise FoundationVerificationError("unit_of_work_failed")
        if exception_uow._session is not None:
            raise FoundationVerificationError("unit_of_work_failed")
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            if unit_of_work.users.get(exception_user_id) is not None:
                raise FoundationVerificationError("unit_of_work_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("repository_round_trip_failed") from None
    return state


def _expect_persistence_error(
    session_factory: sessionmaker[Session],
    expected: type[PersistenceError],
    operation: Callable[[PostgresqlPersistenceUnitOfWork], object],
    failure_category: FailureCategory,
) -> None:
    try:
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            operation(unit_of_work)
    except expected:
        return
    except Exception:
        raise FoundationVerificationError(failure_category) from None
    raise FoundationVerificationError(failure_category)


def _verify_repository_transitions(
    engine: Engine,
    state: _RepositoryState,
) -> _RepositoryState:
    session_factory = create_postgresql_session_factory(engine)
    now = state.created_at
    try:
        lifecycle_at = now + timedelta(minutes=1)
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            updated = unit_of_work.users.update_lifecycle(
                state.user_id,
                role="operator_admin",
                status="disabled",
                updated_at=lifecycle_at,
                deleted_at=None,
            )
            if updated.user_id != state.user_id or updated.created_at != now:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            replayed = unit_of_work.users.update_lifecycle(
                state.user_id,
                role="operator_admin",
                status="disabled",
                updated_at=lifecycle_at,
                deleted_at=None,
            )
            if replayed != updated:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        _expect_persistence_error(
            session_factory,
            PersistenceNotFoundError,
            lambda unit_of_work: unit_of_work.users.update_lifecycle(
                uuid4(),
                role="user",
                status="active",
                updated_at=lifecycle_at,
                deleted_at=None,
            ),
            "repository_transition_failed",
        )

        observed_at = now + timedelta(minutes=2)
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            observed = unit_of_work.external_identities.update_observation(
                state.identity_id,
                user_id=state.user_id,
                normalized_email=None,
                email_verified=False,
                last_seen_at=observed_at,
            )
            unit_of_work.commit()
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            replayed_observation = unit_of_work.external_identities.update_observation(
                state.identity_id,
                user_id=state.user_id,
                normalized_email=None,
                email_verified=False,
                last_seen_at=observed_at,
            )
            if replayed_observation != observed:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        _expect_persistence_error(
            session_factory,
            PersistenceConflictError,
            lambda unit_of_work: unit_of_work.external_identities.update_observation(
                state.identity_id,
                user_id=state.user_id,
                normalized_email=None,
                email_verified=False,
                last_seen_at=observed_at - timedelta(seconds=1),
            ),
            "repository_transition_failed",
        )
        _expect_persistence_error(
            session_factory,
            PersistenceNotFoundError,
            lambda unit_of_work: unit_of_work.external_identities.update_observation(
                state.identity_id,
                user_id=uuid4(),
                normalized_email=None,
                email_verified=False,
                last_seen_at=observed_at,
            ),
            "repository_transition_failed",
        )

        consumed_at = now + timedelta(minutes=3)
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            consumed = unit_of_work.invitations.consume(
                state.invitation_id,
                consumed_by_user_id=state.user_id,
                consumed_at=consumed_at,
            )
            unit_of_work.commit()
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            replayed_consumption = unit_of_work.invitations.consume(
                state.invitation_id,
                consumed_by_user_id=state.user_id,
                consumed_at=consumed_at,
            )
            if replayed_consumption != consumed:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        _expect_persistence_error(
            session_factory,
            PersistenceConflictError,
            lambda unit_of_work: unit_of_work.invitations.consume(
                state.invitation_id,
                consumed_by_user_id=uuid4(),
                consumed_at=consumed_at,
            ),
            "repository_transition_failed",
        )
        _expect_persistence_error(
            session_factory,
            PersistenceConflictError,
            lambda unit_of_work: unit_of_work.invitations.revoke(
                state.invitation_id,
                revoked_at=consumed_at,
            ),
            "repository_transition_failed",
        )

        revoked_hash = secrets.token_bytes(32)
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            unit_of_work.invitations.add(
                _repository_invitation(
                    invitation_id=state.revoked_invitation_id,
                    token_hash=revoked_hash,
                    now=now,
                )
            )
            unit_of_work.commit()
        revoked_at = now + timedelta(minutes=4)
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            revoked = unit_of_work.invitations.revoke(
                state.revoked_invitation_id,
                revoked_at=revoked_at,
            )
            unit_of_work.commit()
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            replayed_revocation = unit_of_work.invitations.revoke(
                state.revoked_invitation_id,
                revoked_at=revoked_at,
            )
            if replayed_revocation != revoked:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        _expect_persistence_error(
            session_factory,
            PersistenceConflictError,
            lambda unit_of_work: unit_of_work.invitations.consume(
                state.revoked_invitation_id,
                consumed_by_user_id=state.user_id,
                consumed_at=revoked_at,
            ),
            "repository_transition_failed",
        )

        rotated_hash = secrets.token_bytes(32)
        last_seen_at = now + timedelta(minutes=5)
        idle_expires_at = now + timedelta(hours=2)
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            rotated = unit_of_work.application_sessions.rotate(
                state.session_id,
                user_id=state.user_id,
                expected_rotation_counter=0,
                new_session_token_hash=rotated_hash,
                last_seen_at=last_seen_at,
                idle_expires_at=idle_expires_at,
                safe_client_metadata={"client_family": "rotated"},
            )
            if rotated.rotation_counter != 1:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            replayed_rotation = unit_of_work.application_sessions.rotate(
                state.session_id,
                user_id=state.user_id,
                expected_rotation_counter=0,
                new_session_token_hash=rotated_hash,
                last_seen_at=last_seen_at,
                idle_expires_at=idle_expires_at,
                safe_client_metadata={"client_family": "rotated"},
            )
            if replayed_rotation != rotated:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        _expect_persistence_error(
            session_factory,
            PersistenceConflictError,
            lambda unit_of_work: unit_of_work.application_sessions.rotate(
                state.session_id,
                user_id=state.user_id,
                expected_rotation_counter=0,
                new_session_token_hash=secrets.token_bytes(32),
                last_seen_at=last_seen_at,
                idle_expires_at=idle_expires_at,
                safe_client_metadata={"client_family": "rotated"},
            ),
            "repository_transition_failed",
        )
        _expect_persistence_error(
            session_factory,
            PersistenceNotFoundError,
            lambda unit_of_work: unit_of_work.application_sessions.revoke(
                state.session_id,
                user_id=uuid4(),
                revoked_at=now + timedelta(minutes=6),
                revocation_reason=None,
            ),
            "repository_transition_failed",
        )
        session_revoked_at = now + timedelta(minutes=6)
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            session_revoked = unit_of_work.application_sessions.revoke(
                state.session_id,
                user_id=state.user_id,
                revoked_at=session_revoked_at,
                revocation_reason="synthetic",
            )
            unit_of_work.commit()
        with PostgresqlPersistenceUnitOfWork(session_factory) as unit_of_work:
            replayed_session_revocation = unit_of_work.application_sessions.revoke(
                state.session_id,
                user_id=state.user_id,
                revoked_at=session_revoked_at,
                revocation_reason="synthetic",
            )
            if replayed_session_revocation != session_revoked:
                raise FoundationVerificationError("repository_transition_failed")
            unit_of_work.commit()
        _expect_persistence_error(
            session_factory,
            PersistenceConflictError,
            lambda unit_of_work: unit_of_work.application_sessions.revoke(
                state.session_id,
                user_id=state.user_id,
                revoked_at=session_revoked_at + timedelta(seconds=1),
                revocation_reason="synthetic",
            ),
            "repository_transition_failed",
        )
        _expect_persistence_error(
            session_factory,
            PersistenceConflictError,
            lambda unit_of_work: unit_of_work.application_sessions.rotate(
                state.session_id,
                user_id=state.user_id,
                expected_rotation_counter=1,
                new_session_token_hash=secrets.token_bytes(32),
                last_seen_at=last_seen_at,
                idle_expires_at=idle_expires_at,
                safe_client_metadata={},
            ),
            "repository_transition_failed",
        )
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("repository_transition_failed") from None
    return replace(state, session_token_hash=rotated_hash)


def _verify_repository_error_translation(
    engine: Engine,
    state: _RepositoryState,
) -> None:
    session_factory = create_postgresql_session_factory(engine)
    now = state.created_at
    duplicate_invitation = _repository_invitation(
        invitation_id=uuid4(),
        token_hash=state.invitation_token_hash,
        now=now,
    )
    duplicate_session = _repository_session(
        session_id=uuid4(),
        user_id=state.user_id,
        token_hash=state.session_token_hash,
        now=now,
    )
    invalid_user = UserRecord(
        user_id=uuid4(),
        role="user",
        status="active",
        created_at=now,
        updated_at=now - timedelta(seconds=1),
        deleted_at=None,
    )
    _expect_persistence_error(
        session_factory,
        PersistenceConflictError,
        lambda unit_of_work: unit_of_work.external_identities.add(
            _repository_identity(
                identity_id=uuid4(),
                user_id=state.user_id,
                issuer=state.issuer,
                subject=state.subject,
                now=now,
            )
        ),
        "error_translation_failed",
    )
    _expect_persistence_error(
        session_factory,
        PersistenceConflictError,
        lambda unit_of_work: unit_of_work.invitations.add(duplicate_invitation),
        "error_translation_failed",
    )
    _expect_persistence_error(
        session_factory,
        PersistenceConflictError,
        lambda unit_of_work: unit_of_work.application_sessions.add(duplicate_session),
        "error_translation_failed",
    )
    _expect_persistence_error(
        session_factory,
        PersistenceValidationError,
        lambda unit_of_work: unit_of_work.external_identities.add(
            _repository_identity(
                identity_id=uuid4(),
                user_id=uuid4(),
                issuer=f"https://synthetic-{uuid4().hex}.example.invalid",
                subject=f"synthetic-{uuid4().hex}",
                now=now,
            )
        ),
        "error_translation_failed",
    )
    _expect_persistence_error(
        session_factory,
        PersistenceValidationError,
        lambda unit_of_work: unit_of_work.users.add(invalid_user),
        "error_translation_failed",
    )
    _expect_persistence_error(
        session_factory,
        PersistenceNotFoundError,
        lambda unit_of_work: unit_of_work.users.update_lifecycle(
            uuid4(),
            role="user",
            status="active",
            updated_at=now,
            deleted_at=None,
        ),
        "error_translation_failed",
    )


def _delete_round_trip_rows(engine: Engine) -> None:
    session_factory = create_postgresql_session_factory(engine)
    try:
        with session_factory() as session:
            session.execute(delete(ApplicationSessionRow))
            session.execute(delete(InvitationRow))
            session.execute(delete(ExternalIdentityRow))
            session.execute(delete(UserRow))
            session.commit()
        with session_factory() as session:
            counts = tuple(
                session.scalar(select(func.count()).select_from(row_type))
                for row_type in (
                    ApplicationSessionRow,
                    InvitationRow,
                    ExternalIdentityRow,
                    UserRow,
                )
            )
        if any(int(value or 0) for value in counts):
            raise FoundationVerificationError("row_round_trip_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("row_round_trip_failed") from None


def _probe_transaction_rollback(engine: Engine) -> None:
    session_factory = create_postgresql_session_factory(engine)
    probe_id = uuid4()
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        with session_factory() as session:
            session.add(_valid_user(user_id=probe_id, now=now))
            session.flush()
            session.rollback()
        with session_factory() as session:
            if session.get(UserRow, probe_id) is not None:
                raise FoundationVerificationError("transaction_rollback_failed")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("transaction_rollback_failed") from None


def _drop_empty_version_table(connection: Connection) -> None:
    if not _version_table_exists(connection):
        return
    count = connection.exec_driver_sql(
        "SELECT count(*) FROM public.gmi_alembic_version"
    ).scalar_one()
    if int(count) != 0:
        raise FoundationVerificationError("cleanup_failed")
    connection.exec_driver_sql("DROP TABLE public.gmi_alembic_version")


def _assert_clean_state(connection: Connection) -> None:
    if _schema_exists(connection, "gmi") or _version_table_exists(connection):
        raise FoundationVerificationError("cleanup_failed")
    counts = (
        _non_system_schema_count(connection),
        _non_system_relation_count(connection),
        _non_system_function_count(connection),
        _non_system_trigger_count(connection),
        _non_system_policy_count(connection),
    )
    if any(counts):
        raise FoundationVerificationError("cleanup_failed")


def _cleanup_database(engine: Engine) -> None:
    try:
        with engine.connect() as connection:
            _run_alembic(connection, "downgrade", "base")
        with engine.begin() as connection:
            if _schema_exists(connection, "gmi"):
                connection.exec_driver_sql('DROP SCHEMA "gmi"')
            _drop_empty_version_table(connection)
        with engine.connect() as connection:
            _assert_clean_state(connection)
    except Exception:
        raise FoundationVerificationError("cleanup_failed") from None


def _validated_url() -> URL:
    raw_database_url = os.environ.get("GMI_TEST_DATABASE_URL")
    if raw_database_url is None or not raw_database_url.strip():
        raise FoundationVerificationError("configuration_missing")
    try:
        url = parse_postgresql_url(SecretStr(raw_database_url))
    except PostgresqlConfigurationError:
        raise FoundationVerificationError("configuration_rejected") from None
    if url.database is None or not is_task_database_name(url.database):
        raise FoundationVerificationError("database_ownership_rejected")
    return url


def run_foundation_verification() -> SafeVerificationSummary:
    """Run the complete real-PostgreSQL lifecycle with fail-closed cleanup."""

    url = _validated_url()
    try:
        _assert_revision_graph()
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("revision_graph_rejected") from None
    try:
        engine = create_postgresql_engine(url)
    except Exception:
        raise FoundationVerificationError("configuration_rejected") from None
    database_verified_owned = False
    server_version_num = 0
    domain_table_count = 0
    try:
        try:
            with engine.connect() as connection:
                server_version_num = _read_server_version(connection)
                _assert_initial_database_empty(connection)
                database_verified_owned = True
        except FoundationVerificationError:
            raise
        except Exception:
            raise FoundationVerificationError("connection_failed") from None

        with engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_ROOT)
        with engine.connect() as connection:
            _assert_root_state(connection)

        with engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        with engine.connect() as connection:
            domain_table_count = _assert_head_state(connection)
            _assert_no_metadata_drift(connection)

        state = _verify_row_round_trip(engine)
        _verify_constraint_matrix(engine, state)
        _delete_round_trip_rows(engine)
        _probe_transaction_rollback(engine)
        repository_state = _verify_repository_create_read_and_uow(engine)
        repository_state = _verify_repository_transitions(engine, repository_state)
        _verify_repository_error_translation(engine, repository_state)
        _delete_round_trip_rows(engine)

        with engine.connect() as connection:
            _assert_head_state(connection)
            _assert_no_metadata_drift(connection)

        with engine.connect() as connection:
            _run_alembic(connection, "downgrade", EXPECTED_ALEMBIC_ROOT)
        with engine.connect() as connection:
            _assert_root_state(connection)

        with engine.connect() as connection:
            _run_alembic(connection, "upgrade", EXPECTED_ALEMBIC_HEAD)
        with engine.connect() as connection:
            domain_table_count = _assert_head_state(connection)
            _assert_no_metadata_drift(connection)

        _cleanup_database(engine)
        database_verified_owned = False
        return SafeVerificationSummary(
            postgresql_version=_postgresql_version(server_version_num),
            server_version_num=server_version_num,
            alembic_root=EXPECTED_ALEMBIC_ROOT,
            alembic_head=EXPECTED_ALEMBIC_HEAD,
            revision_count=EXPECTED_REVISION_COUNT,
            domain_table_count=domain_table_count,
        )
    except FoundationVerificationError as original_error:
        if database_verified_owned:
            try:
                _cleanup_database(engine)
            except FoundationVerificationError:
                raise FoundationVerificationError("cleanup_failed") from None
        raise original_error
    except Exception:
        if database_verified_owned:
            try:
                _cleanup_database(engine)
            except FoundationVerificationError:
                raise FoundationVerificationError("cleanup_failed") from None
        raise FoundationVerificationError("unexpected_failure") from None
    finally:
        engine.dispose()


def _summary_lines(summary: SafeVerificationSummary) -> tuple[str, ...]:
    return (
        f"PostgreSQL version: {summary.postgresql_version}",
        f"server_version_num: {summary.server_version_num}",
        f"Alembic root: {summary.alembic_root}",
        f"Alembic head: {summary.alembic_head}",
        f"revision count: {summary.revision_count}",
        f"domain table count: {summary.domain_table_count}",
        f"mapping parity: {summary.mapping_parity}",
        f"schema constraint matrix: {summary.schema_constraint_matrix}",
        f"repository create/read: {summary.repository_create_read}",
        f"repository mutation transitions: {summary.repository_mutation_transitions}",
        f"unit of work commit: {summary.unit_of_work_commit}",
        f"unit of work rollback: {summary.unit_of_work_rollback}",
        f"unit of work exception rollback: {summary.unit_of_work_exception_rollback}",
        f"safe error translation: {summary.safe_error_translation}",
        f"upgrade/downgrade/re-upgrade: {summary.migration_lifecycle}",
        f"cleanup: {summary.cleanup}",
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run with no arguments and emit only bounded safe result fields."""

    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments:
        print(safe_failure_message("arguments_rejected"), file=sys.stderr)
        return 2
    try:
        summary = run_foundation_verification()
    except FoundationVerificationError as error:
        print(safe_failure_message(error.category), file=sys.stderr)
        return 1
    except Exception:
        print(safe_failure_message("unexpected_failure"), file=sys.stderr)
        return 1
    for line in _summary_lines(summary):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
