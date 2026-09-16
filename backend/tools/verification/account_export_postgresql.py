"""Exclusive synthetic PG/Windows acceptance; never takes a URL or real credentials."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from sqlalchemy import URL, insert, text, update

from game_market_intel import account_export_projection as fields
from game_market_intel.account_export import (
    ExportError,
    ExportSnapshot,
    ReadBudget,
    build_bundle,
    json_bytes,
)
from game_market_intel.account_export_bundle import publish_bundle
from game_market_intel.storage.postgresql.account_export import (
    PostgresqlAccountExportReader,
)
from game_market_intel.storage.postgresql.account_models import (
    ApplicationSessionRow,
)
from game_market_intel.storage.postgresql.auth_models import (
    OidcAuthorizationAttemptRow,
    SecurityAuditEventRow,
)
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from tests.unit.test_account_export import request_for, session_for
from tests.unit.test_research_cost_policy import synthetic_policy
from tools.verification import postgresql_foundation as pg


def rejected(action: Callable[[], object]) -> None:
    try:
        action()
    except ExportError:
        return
    raise AssertionError("Expected bounded export rejection")


def verify(container: str, output: Path) -> None:
    inspection = subprocess.check_output(
        [
            "docker",
            "inspect",
            "--format",
            "{{json .Config.Labels}}|"
            "{{json .State.Running}}|{{json .NetworkSettings.Ports}}",
            container,
        ],
        encoding="utf-8",
        timeout=15,
    )
    labels_raw, running, ports_raw = inspection.strip().split("|")
    labels, ports = json.loads(labels_raw), json.loads(ports_raw)
    task = UUID(labels["gmi.task"])
    suffix = task.hex[:12]
    assert labels["gmi.slice"] == "r4-owner-export"
    assert container == "gmi-r4-export-" + suffix and json.loads(running) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    port = int(bindings[0]["HostPort"])
    assert not output.exists()
    output.mkdir()
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r4-" + suffix,
        host="127.0.0.1",
        port=port,
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = create_postgresql_engine(url)
    with admin.connect() as connection:
        pg._assert_task_cluster_ownership(connection, url, suffix)
        pg._assert_initial_database_empty(connection)
    roles = pg._new_task_role_state(suffix)
    pg._provision_task_roles(admin, roles)
    pg._configure_schema_owner_database_create(admin, roles)
    pg._configure_migration_bootstrap_privileges(admin, roles, enabled=True)
    migration = create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration")),
    )
    opened: list[Any] = []
    sql_trace: list[str] = []
    counts = {"rollback": 0, "close": 0, "commit": 0}
    gates: list[str] = []

    def passed(name: str) -> None:
        gates.append(name)
        print(name + ": passed", flush=True)

    class TracedCursor(psycopg.Cursor[dict[str, Any]]):
        def execute(self, query: Any, params: Any = None, **kwargs: Any) -> Any:
            sql_trace.append(query if isinstance(query, str) else query.as_string(self))
            return super().execute(query, params, **kwargs)

        def stream(self, query: Any, params: Any = None, **kwargs: Any) -> Any:
            sql_trace.append(query if isinstance(query, str) else query.as_string(self))
            return super().stream(query, params, **kwargs)

    class TracedConnection(psycopg.Connection[dict[str, Any]]):
        def rollback(self) -> None:
            counts["rollback"] += 1
            super().rollback()

        def close(self) -> None:
            counts["close"] += 1
            super().close()

        def commit(self) -> None:
            counts["commit"] += 1
            raise AssertionError("Exporter may not commit")

    reader_name = "gmi_r4_reader_" + suffix
    reader_password = "synthetic-reader-" + suffix

    def connect(name: str = reader_name, password: str = reader_password) -> Any:
        conn = TracedConnection.connect(
            host="127.0.0.1",
            port=port,
            dbname=url.database,
            user=name,
            password=password,
            autocommit=True,
            row_factory=dict_row,
            cursor_factory=TracedCursor,
            connect_timeout=5,
            sslmode="disable",
        )
        opened.append(conn)
        return conn

    reader = PostgresqlAccountExportReader(connect)
    try:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", fields.REVISION)
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=False)
        with admin.begin() as connection:
            for name, bypass, missing in (
                (reader_name, True, False),
                ("gmi_r4_filtered_" + suffix, False, False),
                ("gmi_r4_missing_" + suffix, True, True),
            ):
                connection.exec_driver_sql(
                    f"CREATE ROLE {name} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    f"NOREPLICATION {'BYPASSRLS' if bypass else 'NOBYPASSRLS'} "
                    f"PASSWORD '{reader_password}'",
                )
                connection.exec_driver_sql(f"GRANT USAGE ON SCHEMA gmi TO {name}")
                connection.exec_driver_sql(
                    f"GRANT SELECT ON public.gmi_alembic_version TO {name}",
                )
                for table, columns in fields.TABLE_FIELDS.items():
                    if missing and table == "application_sessions":
                        continue
                    connection.exec_driver_sql(
                        f"GRANT SELECT ({','.join(columns)}) ON gmi.{table} TO {name}",
                    )
            migration_name = pg._principal(roles, "migration").name
            connection.exec_driver_sql(
                f"GRANT {migration_name} TO {reader_name} "
                "WITH ADMIN TRUE, INHERIT FALSE, SET FALSE",
            )
        now = datetime.now(UTC) - timedelta(hours=3)
        a, ai = pg._seed_sign_in_identity(admin, seed=401, now=now)
        b, bi = pg._seed_sign_in_identity(admin, seed=402, now=now)
        request = request_for(output, a)
        request = request.model_copy(
            update={
                "target": request.target.model_copy(
                    update={
                        "database": url.database,
                        "reader": reader_name,
                    }
                ),
            }
        )
        fixtures: list[Any] = []
        sessions: list[dict[str, Any]] = []
        attempts: list[dict[str, Any]] = []
        policy = synthetic_policy().model_dump(mode="json")
        with admin.begin() as connection:
            for index, (owner, identity) in enumerate(((a, ai), (b, bi))):
                owner_sessions = []
                for state in ("active", "expired", "revoked"):
                    row = session_for(owner)
                    row["session_token_hash"] = hashlib.sha256(uuid4().bytes).digest()
                    row.update(
                        created_at=now,
                        last_seen_at=now + timedelta(minutes=1),
                        idle_expires_at=now + timedelta(hours=4),
                        absolute_expires_at=now + timedelta(hours=5),
                    )
                    if state == "expired":
                        row["idle_expires_at"] = now + timedelta(minutes=2)
                    if state == "revoked":
                        row.update(
                            revoked_at=now + timedelta(minutes=3),
                            revocation_reason="user_logout",
                        )
                    connection.execute(insert(ApplicationSessionRow), row)
                    owner_sessions.append(row)
                    sessions.append(row)
                attempt = pg._auth_attempt_parameters(10 + index, now, "sign_in")
                attempt.pop("authorization_started_event_id")
                attempt.pop("self_registration_started_event_id")
                attempt.update(
                    consumed_at=now,
                    completed_at=now,
                    sign_in_user_id=owner,
                    sign_in_external_identity_id=identity,
                    sign_in_session_id=owner_sessions[0]["session_id"],
                    sign_in_replay_digest=uuid4().bytes * 2,
                )
                connection.execute(insert(OidcAuthorizationAttemptRow), attempt)
                attempts.append(attempt)
                event = dict(
                    security_audit_event_id=uuid4(),
                    occurred_at=now,
                    event_name="login_succeeded",
                    outcome="succeeded",
                    reason_code=None,
                    authorization_attempt_id=attempt["authorization_attempt_id"],
                    provider_alias="auth0",
                    intent="sign_in",
                    correlation_id=uuid4(),
                    subject_user_id=owner,
                    external_identity_id=identity,
                    application_session_id=owner_sessions[0]["session_id"],
                )
                connection.execute(insert(SecurityAuditEventRow), event)
                for legacy in (False, True):
                    fixture = pg._report_fixture(
                        owner,
                        f"report-{index * 16 + int(legacy):012x}",
                        "research_report_igdb_game_profile_run",
                        legacy=legacy,
                    )
                    fixtures.append(fixture)
                    connection.execute(insert(AutomaticReportRow), fixture.row)
                    connection.execute(
                        insert(AutomaticReportArtifactRow),
                        list(fixture.artifacts),
                    )
                tombstone = pg._report_tombstone(
                    pg._report_child(
                        fixtures[-2],
                        f"report-{index * 16 + 2:012x}",
                    )
                )
                connection.execute(insert(AutomaticReportRow), tombstone)
                connection.execute(
                    text("""
                    INSERT INTO gmi.research_cost_owners
                    (owner_user_id,eligible,limit_units,spent_units,held_units,active_count,max_active)
                    VALUES (:owner,false,10000,12,100,1,2)
                """),
                    {"owner": owner},
                )
                for state in ("settled", "dispatched", "reserved", "released"):
                    connection.execute(
                        text("""
                        INSERT INTO gmi.research_cost_operations
                        (operation_id,owner_user_id,policy,closed,slot_released,
                         extraction_state,synthesis_state,extraction_reserved,
                         synthesis_reserved,extraction_spent,synthesis_spent)
                        VALUES (:id,:owner,CAST(:policy AS jsonb),:closed,:released,
                                :state,:state,100,100,:spent,:spent)
                    """),
                        {
                            "id": uuid4(),
                            "owner": owner,
                            "policy": json.dumps(policy),
                            "closed": state in ("settled", "released"),
                            "released": state in ("settled", "released"),
                            "state": state,
                            "spent": 6 if state == "settled" else None,
                        },
                    )
            unowned = pg._auth_attempt_parameters(19, now, "sign_in")
            unowned.pop("authorization_started_event_id")
            unowned.pop("self_registration_started_event_id")
            connection.execute(insert(OidcAuthorizationAttemptRow), unowned)
        passed("exclusive_existing_migrations_and_synthetic_fixture_setup")

        def read() -> ExportSnapshot:
            return reader.read(request, ReadBudget(monotonic()))

        def database_digest() -> str:
            data: list[Any] = []
            with admin.connect() as connection:
                for table in (*fields.TABLE_FIELDS, "research_cost_control"):
                    values = connection.execute(
                        text(
                            f"SELECT row_to_json(t)::text FROM gmi.{table} t",
                        )
                    ).scalars()
                    data.append(sorted(values))
                data.append(
                    connection.execute(
                        text(
                            "SELECT relname,relrowsecurity,relforcerowsecurity "
                            "FROM pg_class "
                            "WHERE relnamespace='gmi'::regnamespace ORDER BY relname",
                        )
                    ).all()
                )
            return hashlib.sha256(json.dumps(data, default=str).encode()).hexdigest()

        before = database_digest()
        snapshot = read()
        bundle = build_bundle(request, snapshot)
        assert str(b).encode() not in b"".join(bundle.members.values())
        assert len(snapshot.rows["application_sessions"]) == 3
        assert len(snapshot.rows["oidc_authorization_attempts"]) == 1
        assert len(snapshot.rows["security_audit_events"]) == 1
        assert len(snapshot.rows["research_cost_operations"]) == 4
        assert len(snapshot.rows["automatic_reports"]) == 3
        receipt = publish_bundle(bundle, output)
        assert database_digest() == before
        rejected(lambda: publish_bundle(bundle, output))
        passed("full_owner_projection_original_bytes_no_clobber_source_unchanged")

        for role_class in ("authenticated", "pre_auth", "auth", "migration"):
            principal = pg._principal(roles, role_class)
            bad = PostgresqlAccountExportReader(
                lambda: connect(principal.name, principal.credential)
            )
            target = request.target.model_copy(update={"reader": principal.name})
            rejected(
                lambda: bad.read(
                    request.model_copy(update={"target": target}),
                    ReadBudget(monotonic()),
                )
            )
        for prefix in ("gmi_r4_filtered_", "gmi_r4_missing_"):
            name = prefix + suffix
            bad = PostgresqlAccountExportReader(lambda: connect(name))
            target = request.target.model_copy(update={"reader": name})
            rejected(
                lambda: bad.read(
                    request.model_copy(update={"target": target}),
                    ReadBudget(monotonic()),
                )
            )
        for change in ({"database": "wrong"}, {"reader": "wrong"}):
            target = request.target.model_copy(update=change)
            rejected(
                lambda: reader.read(
                    request.model_copy(update={"target": target}),
                    ReadBudget(monotonic()),
                )
            )
        with admin.begin() as connection:
            connection.execute(
                text("UPDATE public.gmi_alembic_version SET version_num='wrong'")
            )
        rejected(read)
        with admin.begin() as connection:
            connection.execute(
                text("UPDATE public.gmi_alembic_version SET version_num='g18m0014'")
            )
        passed(
            "runtime_migration_missing_select_active_rls_wrong_identity_database_revision_denied"
        )

        for status in ("disabled", "deletion_pending", "deleted"):
            with admin.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE gmi.users SET status=:s,deleted_at=:d WHERE user_id=:o"
                    ),
                    {"s": status, "d": now if status == "deleted" else None, "o": a},
                )
            assert read().rows["users"][0]["status"] == status
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.users SET status='active',deleted_at=NULL "
                    "WHERE user_id=:o"
                ),
                {"o": a},
            )
        empty, _ = pg._seed_sign_in_identity(admin, seed=403, now=now)
        empty_snapshot = reader.read(
            request.model_copy(update={"owner": empty}), ReadBudget(monotonic())
        )
        assert not empty_snapshot.rows["research_cost_owners"]
        rejected(
            lambda: reader.read(
                request.model_copy(update={"owner": uuid4()}), ReadBudget(monotonic())
            )
        )
        passed("retained_inactive_users_missing_owner_and_cost_absence")

        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.oidc_authorization_attempts "
                    "SET sign_in_external_identity_id=:i "
                    "WHERE authorization_attempt_id=:a"
                ),
                {"i": bi, "a": attempts[0]["authorization_attempt_id"]},
            )
        rejected(read)
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.oidc_authorization_attempts "
                    "SET sign_in_external_identity_id=:i "
                    "WHERE authorization_attempt_id=:a"
                ),
                {"i": ai, "a": attempts[0]["authorization_attempt_id"]},
            )
        passed("contradictory_owner_links_rejected_without_success_package")

        artifact = fixtures[0].artifacts[0]
        with admin.begin() as connection:
            connection.execute(
                text(
                    "DELETE FROM gmi.automatic_report_artifacts "
                    "WHERE owner_user_id=:o AND report_id=:r AND artifact_kind=:k"
                ),
                {"o": a, "r": artifact["report_id"], "k": artifact["artifact_kind"]},
            )
        rejected(lambda: build_bundle(request, read()))
        with admin.begin() as connection:
            connection.execute(insert(AutomaticReportArtifactRow), artifact)
            connection.execute(
                text(
                    "UPDATE gmi.automatic_report_artifacts SET sha256=:h "
                    "WHERE owner_user_id=:o AND report_id=:r AND artifact_kind=:k"
                ),
                {
                    "o": a,
                    "r": artifact["report_id"],
                    "k": artifact["artifact_kind"],
                    "h": "0" * 64,
                },
            )
        rejected(lambda: build_bundle(request, read()))
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.automatic_report_artifacts SET sha256=:h "
                    "WHERE owner_user_id=:o AND report_id=:r AND artifact_kind=:k"
                ),
                {
                    "o": a,
                    "r": artifact["report_id"],
                    "k": artifact["artifact_kind"],
                    "h": artifact["sha256"],
                },
            )
            extra = {**artifact, "report_id": "report-000000000002"}
            connection.execute(insert(AutomaticReportArtifactRow), extra)
        rejected(lambda: build_bundle(request, read()))
        with admin.begin() as connection:
            connection.execute(
                text(
                    "DELETE FROM gmi.automatic_report_artifacts "
                    "WHERE owner_user_id=:o AND report_id='report-000000000002'"
                ),
                {"o": a},
            )
        passed("real_pg_missing_corrupt_and_tombstone_artifacts_rejected")

        # Bounded, local row-limit fixture: actual records, no repeated JOIN rows.
        with admin.begin() as connection:
            base = sessions[0]
            many = [
                {
                    **base,
                    "session_id": uuid4(),
                    "session_token_hash": hashlib.sha256(uuid4().bytes).digest(),
                }
                for _ in range(10001)
            ]
            connection.execute(insert(ApplicationSessionRow), many)
        rejected(read)
        with admin.begin() as connection:
            connection.execute(
                text("DELETE FROM gmi.application_sessions WHERE session_id=ANY(:ids)"),
                {"ids": [row["session_id"] for row in many]},
            )
        passed("real_pg_record_overflow_stream_aborted_and_connection_released")

        class SnapshotReader(PostgresqlAccountExportReader):
            def _read_table(
                self, connection: Any, table: str, owner: UUID, budget: ReadBudget
            ) -> list[dict[str, Any]]:
                result = super()._read_table(connection, table, owner, budget)
                if table == "automatic_reports":
                    with admin.begin() as writer:
                        writer.execute(
                            text(
                                "DELETE FROM gmi.automatic_report_artifacts "
                                "WHERE owner_user_id=:o AND report_id=:r"
                            ),
                            {"o": a, "r": fixtures[0].row["report_id"]},
                        )
                        tombstone = pg._report_tombstone(fixtures[0].row)
                        writer.execute(
                            update(AutomaticReportRow)
                            .where(
                                AutomaticReportRow.owner_user_id == a,
                                AutomaticReportRow.report_id
                                == fixtures[0].row["report_id"],
                            )
                            .values(**tombstone)
                        )
                        writer.execute(
                            text(
                                "UPDATE gmi.application_sessions "
                                "SET rotation_counter=rotation_counter+1 "
                                "WHERE user_id=:o"
                            ),
                            {"o": a},
                        )
                        writer.execute(
                            text(
                                "UPDATE gmi.research_cost_owners "
                                "SET spent_units=spent_units+1 WHERE owner_user_id=:o"
                            ),
                            {"o": a},
                        )
                return result

        consistent = SnapshotReader(connect).read(request, ReadBudget(monotonic()))
        assert len(consistent.rows["automatic_report_artifacts"]) == 4
        assert consistent.rows["research_cost_owners"][0]["spent_units"] == 12
        assert all(
            s["rotation_counter"] == 2 for s in consistent.rows["application_sessions"]
        )
        build_bundle(request, consistent)
        later = read()
        assert len(later.rows["automatic_report_artifacts"]) == 2
        assert later.rows["research_cost_owners"][0]["spent_units"] == 13
        build_bundle(request, later)
        passed("two_real_connections_explicit_sync_repeatable_read_snapshot")
        assert counts["commit"] == 0
        assert counts["rollback"] == counts["close"] == len(opened)
        assert all(c.closed for c in opened)
        forbidden = (
            "INSERT ",
            "UPDATE ",
            "DELETE ",
            "FOR UPDATE",
            "FOR SHARE",
            "LOCK TABLE",
            "SET ROLE",
            "GRANT ",
            "REVOKE ",
            "COMMIT",
            "RESEARCH_COST_COMMAND",
            "CONFIGURE_RESEARCH_COST",
        )
        assert all(
            not any(token in statement.upper() for token in forbidden)
            for statement in sql_trace
        )
        passed("exporter_fixed_reads_only_zero_commits_all_rollback_close")
        evidence = {
            "gates": gates,
            "connections": counts,
            "zip_bytes": receipt.zip_bytes,
            "zip_sha256": receipt.zip_sha256,
            "fixture_and_synchronized_writer_writes": True,
            "production_database_operations": 0,
            "live_tls": "NOT RUN",
        }
        (output / "acceptance.json").write_bytes(json_bytes(evidence) + b"\n")
    finally:
        for connection in opened:
            if not connection.closed:
                connection.close()
        migration.dispose()
        admin.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    verify(arguments.container, arguments.output)
