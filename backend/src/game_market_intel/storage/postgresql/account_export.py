"""Fixed SELECT-only owner export over one dedicated consistent snapshot."""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Generator, Sequence
from contextlib import closing
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import (
    ExportError,
    ExportRequest,
    ExportSnapshot,
    ExportTarget,
    ReadBudget,
)
from game_market_intel.storage.postgresql.security_roles import (
    CAPABILITY_ROLE_SPECIFICATIONS,
)

Connection = psycopg.Connection[dict[str, Any]]
ConnectionFactory = Callable[[], Connection]


def _expected_types(table: str) -> dict[str, str]:
    uuid_fields = {
        "user_id",
        "owner_user_id",
        "external_identity_id",
        "session_id",
        "authorization_attempt_id",
        "security_audit_event_id",
        "operation_id",
        "delivery_id",
        "activation_user_id",
        "activation_external_identity_id",
        "activation_session_id",
        "sign_in_user_id",
        "sign_in_external_identity_id",
        "sign_in_session_id",
        "subject_user_id",
        "application_session_id",
        "intent_id",
        "target_session_id",
    }
    groups = {
        "boolean": {
            "email_verified",
            "eligible",
            "closed",
            "slot_released",
            "status_changed",
            "eligibility_changed",
        },
        "integer": {
            "rotation_counter",
            "revoked_count",
            "generation_number",
            "byte_count",
            "active_count",
            "max_active",
        },
        "smallint": {"metadata_version", "lineage_version"},
        "bigint": {
            "auth_time",
            "issued_at",
            "cutoff_second",
            "limit_units",
            "spent_units",
            "held_units",
            "extraction_reserved",
            "synthesis_reserved",
            "extraction_spent",
            "synthesis_spent",
        },
        "jsonb": {
            "safe_client_metadata",
            "policy",
            "research_object_metadata",
            "parent_snapshot",
            "regeneration_descriptor",
            "source_summary",
            "section_status_summary",
            "provider_summary",
            "safe_operation_metadata",
            "retention_metadata",
        },
        "character varying": {
            "role",
            "status",
            "issuer",
            "subject",
            "normalized_email",
            "revocation_reason",
        },
        "bytea": {"content"},
    }
    uuid_fields.update(
        {
            "manifest_id",
            "grant_id",
            "run_id",
            "permit_id",
            "window_reference",
        }
    )
    groups["boolean"].update({"revoked", "response_observed", "completed"})
    groups["integer"].update({"maximum_bytes", "received_bytes"})
    groups["bigint"].update(
        {
            "request_limit",
            "byte_limit",
            "requests_occupied",
            "bytes_occupied",
        }
    )
    groups["jsonb"].update({"scope", "permission_snapshot"})
    uuid_fields.update({"policy_request_id", "request_id"})
    groups["boolean"].update({"token_permitted", "user_permitted"})
    groups["numeric"] = {"reset_value"}
    groups["timestamp with time zone"] = {"valid_until"}
    result = {}
    for name in fields.KNOWN_TABLE_FIELDS[table]:
        kind = "text"
        if name in uuid_fields:
            kind = "uuid"
        elif name.endswith("_at") and name != "issued_at" or name == "deadline":
            kind = "timestamp with time zone"
        else:
            for candidate, names in groups.items():
                if name in names:
                    kind = candidate
        result[name] = kind
    return result


def remote_connection(target: ExportTarget, password: str) -> Connection:
    """Explicit TLS and credentials; no ambient configuration, pool or retry."""
    if (
        any(key.upper().startswith("PG") for key in os.environ)
        or not password
        or any(
            re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", value) is None
            for value in (target.database, target.reader)
        )
        or re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]*\.[a-zA-Z]{2,63}", target.host)
        is None
        or "pooler" in target.host.lower()
        or target.host.lower().endswith((".localhost", ".local"))
        or not target.ca_file.is_absolute()
        or not target.ca_file.is_file()
        or target.ca_file.is_symlink()
        or psycopg.pq.version() < 170000
    ):
        raise ExportError("invalid_request")
    try:
        connection = psycopg.connect(
            host=target.host,
            port=target.port,
            dbname=target.database,
            user=target.reader,
            password=password,
            connect_timeout=5,
            sslmode="verify-full",
            sslrootcert=str(target.ca_file),
            sslcertmode="disable",
            gssencmode="disable",
            channel_binding="require",
            sslcrl="",
            sslcrldir="",
            passfile=os.devnull,
            application_name="gmi-owner-data-export",
            options="",
            autocommit=True,
            row_factory=dict_row,
        )
        if not connection.pgconn.ssl_in_use:
            connection.close()
            raise ExportError("denied")
        return connection
    except ExportError:
        raise
    except Exception:
        raise ExportError("unavailable") from None


def _columns(
    table: str, alias: str, columns: tuple[str, ...] | None = None
) -> sql.Composed:
    parts: list[sql.Composable] = []
    for name in fields.KNOWN_TABLE_FIELDS[table] if columns is None else columns:
        expression: sql.Composable
        if name == "reset_value":
            expression = sql.SQL("{}::text AS {}").format(
                sql.Identifier(alias, name), sql.Identifier(name)
            )
        elif name in ("safe_client_metadata", "policy"):
            allowed = fields.CLIENT if name == "safe_client_metadata" else fields.POLICY
            pairs: list[sql.Composable] = []
            for key in allowed:
                pairs.extend(
                    (
                        sql.Literal(key),
                        sql.SQL("{} -> {}").format(
                            sql.Identifier(alias, name),
                            sql.Literal(key),
                        ),
                    )
                )
            expression = sql.SQL("jsonb_build_object({}) AS {}").format(
                sql.SQL(", ").join(pairs),
                sql.Identifier(name),
            )
        else:
            expression = sql.Identifier(alias, name)
        parts.append(expression)
    return sql.SQL(", ").join(parts)


def _attempt_links(alias: str) -> tuple[sql.Composed, list[tuple[str, str]], list[str]]:
    joins: list[sql.Composable] = []
    pairs: list[tuple[str, str]] = []
    direct: list[str] = []
    for prefix in ("activation", "sign_in"):
        direct.append(prefix + "_user_id")
        for suffix, table, pk in (
            ("external_identity_id", "external_identities", "external_identity_id"),
            ("session_id", "application_sessions", "session_id"),
        ):
            column = prefix + "_" + suffix
            joined = alias + "_" + column
            joins.append(
                sql.SQL(" LEFT JOIN gmi.{} {} ON {} = {} ").format(
                    sql.Identifier(table),
                    sql.Identifier(joined),
                    sql.Identifier(joined, pk),
                    sql.Identifier(alias, column),
                )
            )
            pairs.append((column, joined))
    return sql.SQL("").join(joins), pairs, direct


def validate_links(row: dict[str, Any], owner: UUID, *, audit: bool) -> None:
    """Every non-null relation participates; absent targets and conflicts fail."""
    owners: list[UUID] = []
    prefix = "attempt__" if audit else ""
    for name in ("activation_user_id", "sign_in_user_id"):
        value = row[prefix + name]
        if value is not None:
            owners.append(value)
    for name in (
        "activation_external_identity_id",
        "activation_session_id",
        "sign_in_external_identity_id",
        "sign_in_session_id",
    ):
        if row[prefix + name] is not None:
            resolved = row["resolved__" + name]
            if resolved is None:
                raise ExportError("integrity")
            owners.append(resolved)
    if audit:
        if (
            row["authorization_attempt_id"] is not None
            and row["attempt_exists"] is None
        ):
            raise ExportError("integrity")
        if row["subject_user_id"] is not None:
            owners.append(row["subject_user_id"])
        for name in ("external_identity_id", "application_session_id"):
            if row[name] is not None:
                resolved = row["resolved__" + name]
                if resolved is None:
                    raise ExportError("integrity")
                owners.append(resolved)
    if not owners or any(value != owner for value in owners):
        raise ExportError("integrity")


class PostgresqlAccountExportReader:
    def __init__(self, connect: ConnectionFactory) -> None:
        self._connect = connect

    def __repr__(self) -> str:
        return "PostgresqlAccountExportReader()"

    def read(self, request: ExportRequest, budget: ReadBudget) -> ExportSnapshot:
        connection: Connection | None = None
        snapshot: ExportSnapshot | None = None
        failure: ExportError | None = None
        try:
            budget.milliseconds_left()
            connection = self._connect()
            if not connection.autocommit:
                raise ExportError("denied")
            connection.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
            connection.execute("SET LOCAL row_security = on")
            connection.execute("SET LOCAL search_path = pg_catalog")
            connection.execute("SET LOCAL timezone = 'UTC'")
            connection.execute("SET LOCAL statement_timeout = '5s'")
            connection.execute("SET LOCAL lock_timeout = '2s'")
            connection.execute("SET LOCAL idle_in_transaction_session_timeout = '5s'")
            observed, revision = self._admit(connection, request.target, budget)
            rows: dict[str, list[dict[str, Any]]] = {}
            for table in fields.TABLE_PROFILES[revision]:
                rows[table] = self._read_table(
                    connection,
                    table,
                    request.owner,
                    budget,
                    columns=fields.TABLE_PROFILES[revision][table],
                )
                if table == "users" and not rows[table]:
                    raise ExportError("owner_not_found")
            budget.milliseconds_left()
            snapshot = ExportSnapshot(observed, datetime.now(UTC), rows, revision)
        except ExportError as error:
            failure = error
        except KeyboardInterrupt:
            failure = ExportError("interrupted")
        except Exception:
            failure = ExportError("unavailable")
        finally:
            if connection is not None:
                try:
                    connection.rollback()
                except BaseException:
                    failure = ExportError("unavailable")
                finally:
                    try:
                        connection.close()
                    except BaseException:
                        failure = ExportError("unavailable")
        if failure is not None:
            raise failure from None
        if snapshot is None:
            raise ExportError("unavailable")
        return snapshot

    @staticmethod
    def _query(
        connection: Connection,
        statement: sql.SQL | sql.Composed | str,
        params: Sequence[Any],
        budget: ReadBudget,
    ) -> list[dict[str, Any]]:
        timeout = budget.milliseconds_left()
        connection.execute(
            sql.SQL("SET LOCAL statement_timeout = {}").format(
                sql.Literal(str(timeout) + "ms"),
            )
        )
        with connection.cursor() as cursor:
            cursor.execute(statement, params)
            return list(cursor)

    def _admit(
        self,
        connection: Connection,
        target: ExportTarget,
        budget: ReadBudget,
    ) -> tuple[datetime, str]:
        state = self._query(
            connection,
            """
            SELECT current_database() AS database, current_user AS reader,
                   session_user AS login,
                   current_setting('transaction_isolation') AS isolation,
                   current_setting('transaction_read_only') AS read_only,
                   current_setting('row_security') AS row_security,
                   statement_timestamp() AS observed
        """,
            (),
            budget,
        )[0]
        if (
            state["database"] != target.database
            or state["reader"] != target.reader
            or state["login"] != state["reader"]
            or state["isolation"] != "repeatable read"
            or state["read_only"] != "on"
            or state["row_security"] != "on"
        ):
            raise ExportError("denied")
        roles = self._query(
            connection,
            """
            SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolreplication
            FROM pg_catalog.pg_roles WHERE rolname = current_user LIMIT 1
        """,
            (),
            budget,
        )
        if (
            len(roles) != 1
            or not roles[0]["rolcanlogin"]
            or any(
                roles[0][name]
                for name in (
                    "rolsuper",
                    "rolcreatedb",
                    "rolcreaterole",
                    "rolreplication",
                )
            )
        ):
            raise ExportError("denied")
        version = self._query(
            connection,
            """
            SELECT c.relowner = (SELECT oid FROM pg_catalog.pg_roles
                                    WHERE rolname=current_user) AS is_migration,
                   pg_catalog.pg_has_role(current_user,c.relowner,'USAGE') AS inherits,
                   pg_catalog.pg_has_role(current_user,c.relowner,'SET') AS can_set,
                   c.relkind, c.relrowsecurity, c.relforcerowsecurity,
                   pg_catalog.row_security_active(c.oid) AS filtered,
                   pg_catalog.has_column_privilege(
                       c.oid,'version_num','SELECT') AS can_read
            FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n
              ON n.oid=c.relnamespace
            WHERE n.nspname='public' AND c.relname='gmi_alembic_version' LIMIT 1
        """,
            (),
            budget,
        )
        if (
            len(version) != 1
            or any(
                version[0][key]
                for key in (
                    "is_migration",
                    "inherits",
                    "can_set",
                    "relrowsecurity",
                    "relforcerowsecurity",
                    "filtered",
                )
            )
            or version[0]["relkind"] != "r"
            or not version[0]["can_read"]
        ):
            raise ExportError("denied")
        forbidden = [role.name for role in CAPABILITY_ROLE_SPECIFICATIONS]
        memberships = self._query(
            connection,
            """
            SELECT rolname,
                   pg_catalog.pg_has_role(current_user,oid,'USAGE') AS inherits,
                   pg_catalog.pg_has_role(current_user,oid,'SET') AS can_set
            FROM pg_catalog.pg_roles WHERE rolname=ANY(%s) LIMIT 9
        """,
            (forbidden,),
            budget,
        )
        if len(memberships) != len(forbidden) or any(
            row["inherits"] or row["can_set"] or row["rolname"] == target.reader
            for row in memberships
        ):
            raise ExportError("denied")
        # ADMIN-only edges do not imply SET/INHERIT and are not misclassified.
        revisions = self._query(
            connection,
            "SELECT version_num FROM public.gmi_alembic_version LIMIT 2",
            (),
            budget,
        )
        if (
            len(revisions) != 1
            or revisions[0]["version_num"] not in fields.TABLE_PROFILES
        ):
            raise ExportError("denied")
        revision = str(revisions[0]["version_num"])
        if revision in {
            "r5ps0017",
            "r1lm0018",
            "r4oc0019",
            "r4jg0020",
            "r5su0021",
            "r5ir0022",
            "r5pc0023",
            "r5pt0024",
            "r5ae0025",
            "r5ri0026",
            "r5na0027",
            "r6sc0028",
            "r4tr0029",
        }:
            password_roles = self._query(
                connection,
                """
                SELECT rolname, pg_has_role(current_user,oid,'USAGE') AS inherits,
                       pg_has_role(current_user,oid,'SET') AS can_set
                FROM pg_roles WHERE rolname IN (
                    'gmi_password_receiver_runtime','gmi_password_function_owner')
                ORDER BY rolname LIMIT 3
                """,
                (),
                budget,
            )
            if len(password_roles) != 2 or any(
                row["inherits"] or row["can_set"] or row["rolname"] == target.reader
                for row in password_roles
            ):
                raise ExportError("denied")
        if revision in {
            "r5ir0022",
            "r5pc0023",
            "r5pt0024",
            "r5ae0025",
            "r5ri0026",
            "r5na0027",
            "r6sc0028",
            "r4tr0029",
        }:
            independent_roles = self._query(
                connection,
                """
                SELECT rolname, pg_has_role(current_user,oid,'USAGE') AS inherits,
                       pg_has_role(current_user,oid,'SET') AS can_set
                FROM pg_roles WHERE rolname='gmi_password_revalidation_runtime'
                LIMIT 2
                """,
                (),
                budget,
            )
            if len(independent_roles) != 1 or any(
                row["inherits"] or row["can_set"] or row["rolname"] == target.reader
                for row in independent_roles
            ):
                raise ExportError("denied")
        for table, columns in fields.TABLE_PROFILES[revision].items():
            catalog = self._query(
                connection,
                """
                SELECT c.relkind, c.relrowsecurity, c.relforcerowsecurity,
                       pg_catalog.row_security_active(c.oid) AS filtered,
                       owner.rolname AS owner,
                       a.attname, a.atttypid::regtype::text AS type,
                       pg_catalog.has_column_privilege(
                           c.oid,a.attnum,'SELECT') AS can_read
                FROM pg_catalog.pg_class c
                JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
                JOIN pg_catalog.pg_roles owner ON owner.oid=c.relowner
                JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid
                WHERE n.nspname='gmi' AND c.relname=%s
                  AND a.attname=ANY(%s) AND a.attnum>0 AND NOT a.attisdropped
                LIMIT %s
            """,
                (table, list(columns), len(columns) + 1),
                budget,
            )
            if {row["attname"] for row in catalog} != set(columns) or any(
                row["relkind"] != "r"
                or row["owner"] != "gmi_schema_owner"
                or not row["relrowsecurity"]
                or not row["relforcerowsecurity"]
                or row["filtered"]
                or not row["can_read"]
                for row in catalog
            ):
                raise ExportError("denied")
            model_types = _expected_types(table)
            if any(row["type"] != model_types[row["attname"]] for row in catalog):
                raise ExportError("denied")
            # Fixed server-described fields must also compile without substitution.
            self._query(
                connection,
                sql.SQL("SELECT {} FROM gmi.{} t LIMIT 0").format(
                    _columns(table, "t", columns),
                    sql.Identifier(table),
                ),
                (),
                budget,
            )
        observed: datetime = state["observed"]
        return observed, revision

    def _read_table(
        self,
        connection: Connection,
        table: str,
        owner: UUID,
        budget: ReadBudget,
        *,
        columns: tuple[str, ...] | None = None,
    ) -> list[dict[str, Any]]:
        if columns is None:
            columns = fields.KNOWN_TABLE_FIELDS[table]
        extra: list[sql.Composable] = []
        joins: sql.Composable = sql.SQL("")
        conditions: list[sql.Composable] = []
        if table in ("oidc_authorization_attempts", "security_audit_events"):
            audit = table == "security_audit_events"
            alias = "a" if audit else "t"
            attempt_joins, pairs, direct = _attempt_links(alias)
            joins = attempt_joins
            for name in direct:
                conditions.append(
                    sql.SQL("{} = %(owner)s").format(
                        sql.Identifier(alias, name),
                    )
                )
            for name, joined in pairs:
                extra.append(
                    sql.SQL("{} AS {}").format(
                        sql.Identifier(joined, "user_id"),
                        sql.Identifier("resolved__" + name),
                    )
                )
                conditions.append(
                    sql.SQL("{} = %(owner)s").format(
                        sql.Identifier(joined, "user_id"),
                    )
                )
            if audit:
                joins = (
                    sql.SQL("""
                    LEFT JOIN gmi.oidc_authorization_attempts a
                      ON a.authorization_attempt_id=t.authorization_attempt_id
                    LEFT JOIN gmi.external_identities ai
                      ON ai.external_identity_id=t.external_identity_id
                    LEFT JOIN gmi.application_sessions ass
                      ON ass.session_id=t.application_session_id
                """)
                    + joins
                )
                extra.extend(
                    (
                        sql.SQL("a.authorization_attempt_id AS attempt_exists"),
                        sql.SQL("ai.user_id AS resolved__external_identity_id"),
                        sql.SQL("ass.user_id AS resolved__application_session_id"),
                    )
                )
                for name in direct + [name for name, _ in pairs]:
                    extra.append(
                        sql.SQL("{} AS {}").format(
                            sql.Identifier("a", name),
                            sql.Identifier("attempt__" + name),
                        )
                    )
                conditions.extend(
                    sql.SQL(expression)
                    for expression in (
                        "t.subject_user_id = %(owner)s",
                        "ai.user_id = %(owner)s",
                        "ass.user_id = %(owner)s",
                    )
                )
        else:
            owner_key = (
                "user_id"
                if table
                in (
                    "users",
                    "external_identities",
                    "application_sessions",
                )
                else "owner_user_id"
            )
            conditions.append(
                sql.SQL("{} = %(owner)s").format(
                    sql.Identifier("t", owner_key),
                )
            )
        selected: sql.Composable = _columns(table, "t", columns)
        if extra:
            selected = selected + sql.SQL(", ") + sql.SQL(", ").join(extra)
        statement = sql.SQL(
            "SELECT {} FROM gmi.{} t {} WHERE ({}) LIMIT %(limit)s"
        ).format(
            selected,
            sql.Identifier(table),
            joins,
            sql.SQL(" OR ").join(conditions),
        )
        timeout = budget.milliseconds_left()
        connection.execute(
            sql.SQL("SET LOCAL statement_timeout = {}").format(
                sql.Literal(str(timeout) + "ms"),
            )
        )
        result: list[dict[str, Any]] = []
        with connection.cursor() as cursor:
            params = {"owner": owner, "limit": fields.MAX_RECORDS - budget.records + 1}
            # libpq single-row mode bounds client buffering without pagination,
            # extra transactions or DECLARE/explicit-lock statements.
            row_stream = cast(
                Generator[dict[str, Any], None, None],
                cursor.stream(statement, params, size=1),
            )
            with closing(row_stream) as stream:
                for row in stream:
                    if table in (
                        "oidc_authorization_attempts",
                        "security_audit_events",
                    ):
                        validate_links(
                            row, owner, audit=table == "security_audit_events"
                        )
                    projected = {key: row[key] for key in columns}
                    budget.include(projected)
                    result.append(projected)
        return result
