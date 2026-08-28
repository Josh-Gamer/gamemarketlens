"""Verify the G16B empty-schema foundation against one task-owned PostgreSQL 18."""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal

from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from pydantic import SecretStr
from sqlalchemy import inspect, text
from sqlalchemy.engine import URL, Connection, Engine

from alembic import command
from game_market_intel.storage.postgresql import (
    POSTGRESQL_METADATA,
    PostgresqlConfigurationError,
    create_postgresql_engine,
    create_postgresql_session_factory,
    parse_postgresql_url,
)

EXPECTED_ALEMBIC_REVISION: Final = "g16b0001"
MINIMUM_SERVER_VERSION_NUM: Final = 180006
MAXIMUM_SERVER_VERSION_NUM: Final = 190000
TASK_DATABASE_NAME_PATTERN: Final = re.compile(r"^gmi_g16b_[0-9a-f]{12,32}$")
BACKEND_ROOT: Final = Path(__file__).resolve().parents[2]
ALEMBIC_INI: Final = BACKEND_ROOT / "alembic.ini"
ROLLBACK_PROBE_TABLE: Final = "g16b_transaction_rollback_probe"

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
    "transaction_rollback_failed",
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
    "transaction_rollback_failed",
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
    alembic_head: str
    schema_created: bool
    domain_table_count: int
    schema_lifecycle: Literal["passed"] = "passed"
    transaction_rollback: Literal["passed"] = "passed"
    cleanup: Literal["passed"] = "passed"

    def to_safe_dict(self) -> dict[str, str | int | bool]:
        """Project the exact non-secret result surface."""

        return {
            "postgresql_version": self.postgresql_version,
            "server_version_num": self.server_version_num,
            "alembic_head": self.alembic_head,
            "schema_created": self.schema_created,
            "domain_table_count": self.domain_table_count,
            "schema_lifecycle": self.schema_lifecycle,
            "transaction_rollback": self.transaction_rollback,
            "cleanup": self.cleanup,
        }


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
    if heads != [EXPECTED_ALEMBIC_REVISION] or len(revisions) != 1:
        raise FoundationVerificationError("revision_graph_rejected")
    revision = revisions[0]
    if (
        revision.revision != EXPECTED_ALEMBIC_REVISION
        or revision.down_revision is not None
        or revision.is_branch_point
        or revision.is_merge_point
    ):
        raise FoundationVerificationError("revision_graph_rejected")


def _schema_exists(connection: Connection, schema_name: str) -> bool:
    return inspect(connection).has_schema(schema_name)


def _version_table_exists(connection: Connection) -> bool:
    return bool(
        connection.scalar(
            text("SELECT to_regclass('public.gmi_alembic_version') IS NOT NULL")
        )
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
            "WHERE n.nspname = 'gmi' AND c.relkind = ANY(CAST(:kinds AS char[]))"
        ),
        {"kinds": list(relkinds)},
    )
    return int(value or 0)


def _schema_function_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_proc AS p "
            "JOIN pg_namespace AS n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'gmi'"
        )
    )
    return int(value or 0)


def _schema_trigger_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_trigger AS t "
            "JOIN pg_class AS c ON c.oid = t.tgrelid "
            "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'gmi' AND NOT t.tgisinternal"
        )
    )
    return int(value or 0)


def _schema_policy_count(connection: Connection) -> int:
    value = connection.scalar(
        text(
            "SELECT count(*) FROM pg_policy AS p "
            "JOIN pg_class AS c ON c.oid = p.polrelid "
            "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'gmi'"
        )
    )
    return int(value or 0)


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
    value = connection.scalar(text("SHOW server_version_num"))
    try:
        server_version_num = int(value)
    except (TypeError, ValueError):
        raise FoundationVerificationError("server_version_rejected") from None
    if not is_supported_server_version(server_version_num):
        raise FoundationVerificationError("server_version_rejected")
    return server_version_num


def _run_alembic(connection: Connection, direction: str) -> None:
    try:
        if direction == "upgrade":
            command.upgrade(_alembic_config(connection), "head")
        elif direction == "downgrade":
            command.downgrade(_alembic_config(connection), "base")
        else:
            raise ValueError("Unknown migration direction.")
    except FoundationVerificationError:
        raise
    except Exception:
        raise FoundationVerificationError("migration_failed") from None


def _assert_head_state(connection: Connection) -> int:
    if not _schema_exists(connection, "gmi") or not _version_table_exists(connection):
        raise FoundationVerificationError("schema_state_rejected")
    revisions = tuple(
        str(value)
        for value in connection.scalars(
            text("SELECT version_num FROM public.gmi_alembic_version")
        )
    )
    if revisions != (EXPECTED_ALEMBIC_REVISION,):
        raise FoundationVerificationError("schema_state_rejected")
    table_count = _schema_relation_count(connection, "rpf")
    forbidden_counts = (
        _schema_relation_count(connection, "vmS"),
        _schema_function_count(connection),
        _schema_trigger_count(connection),
        _schema_policy_count(connection),
    )
    if table_count or any(forbidden_counts):
        raise FoundationVerificationError("schema_state_rejected")
    return table_count


def _assert_base_state(connection: Connection) -> None:
    if _schema_exists(connection, "gmi"):
        raise FoundationVerificationError("schema_state_rejected")
    if _version_table_exists(connection):
        count = connection.scalar(
            text("SELECT count(*) FROM public.gmi_alembic_version")
        )
        if int(count or 0) != 0:
            raise FoundationVerificationError("schema_state_rejected")


def _probe_session_and_rollback(engine: Engine) -> None:
    session_factory = create_postgresql_session_factory(engine)
    with session_factory() as session:
        if session.scalar(text("SELECT 1")) != 1:
            raise FoundationVerificationError("transaction_rollback_failed")
        session.rollback()

    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.exec_driver_sql(
                f'CREATE TABLE gmi."{ROLLBACK_PROBE_TABLE}" (value integer)'
            )
        finally:
            transaction.rollback()
    with engine.connect() as connection:
        if inspect(connection).has_table(ROLLBACK_PROBE_TABLE, schema="gmi"):
            raise FoundationVerificationError("transaction_rollback_failed")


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


def _drop_empty_version_table(connection: Connection) -> None:
    if not _version_table_exists(connection):
        return
    count = connection.scalar(text("SELECT count(*) FROM public.gmi_alembic_version"))
    if int(count or 0) != 0:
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
            _run_alembic(connection, "downgrade")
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
            _run_alembic(connection, "upgrade")
        with engine.connect() as connection:
            domain_table_count = _assert_head_state(connection)

        _probe_session_and_rollback(engine)
        with engine.connect() as connection:
            _assert_head_state(connection)
            _assert_no_metadata_drift(connection)

        with engine.connect() as connection:
            _run_alembic(connection, "downgrade")
        with engine.connect() as connection:
            _assert_base_state(connection)

        with engine.connect() as connection:
            _run_alembic(connection, "upgrade")
        with engine.connect() as connection:
            domain_table_count = _assert_head_state(connection)

        _cleanup_database(engine)
        database_verified_owned = False
        return SafeVerificationSummary(
            postgresql_version=_postgresql_version(server_version_num),
            server_version_num=server_version_num,
            alembic_head=EXPECTED_ALEMBIC_REVISION,
            schema_created=True,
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
        f"Alembic head: {summary.alembic_head}",
        f"schema created: {str(summary.schema_created).lower()}",
        f"domain table count: {summary.domain_table_count}",
        "upgrade/downgrade/re-upgrade: passed",
        f"transaction rollback: {summary.transaction_rollback}",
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
