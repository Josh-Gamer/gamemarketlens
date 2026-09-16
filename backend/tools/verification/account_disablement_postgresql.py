"""Phase 6G - R4 exclusive synthetic PostgreSQL acceptance, never a DSN loader."""

from __future__ import annotations

import argparse
import json
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from sqlalchemy import URL, insert, text
from sqlalchemy.engine import Connection, Engine

from game_market_intel.account_disablement import (
    DisablementError,
    DisablementResult,
    InspectionResult,
)
from game_market_intel.api.bff_application_database import (
    ApplicationLogin,
    admit_application_database,
)
from game_market_intel.storage.postgresql.account_disablement import (
    PostgresqlAccountDisablement,
)
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from game_market_intel.storage.postgresql.security_roles import EnvironmentLoginClass
from tests.unit.test_account_disablement import request_for
from tests.unit.test_research_cost_policy import synthetic_policy
from tools.verification import postgresql_foundation as pg
from tools.verification.account_disablement_scenarios import (
    verify_bff,
    verify_export,
    verify_failures,
    verify_races,
)

DISABLE = "SELECT gmi.disable_account(:request,:owner,:action,:reason,:start,:end)"


def require_rejected(action: Callable[[], object]) -> None:
    try:
        action()
    except Exception:
        return
    raise AssertionError("Required rejection absent")


def verify(container: str, output: Path, *, catalog_only: bool = False) -> None:
    raw = subprocess.check_output(
        [
            "docker",
            "inspect",
            "--format",
            "{{json .Config.Labels}}|{{json .State.Running}}|"
            "{{json .NetworkSettings.Ports}}",
            container,
        ],
        encoding="utf-8",
        timeout=15,
    )
    labels_json, running_json, ports_json = raw.strip().split("|")
    labels = json.loads(labels_json)
    ports = json.loads(ports_json)
    task = UUID(labels["gmi.task"])
    suffix = task.hex[:12]
    expected_slice = (
        "phase-6g-r4-catalog-completeness"
        if catalog_only
        else "phase-6g-r4-disablement"
    )
    expected_prefix = "gmi-r4-catalog-" if catalog_only else "gmi-r4-disable-"
    assert labels["gmi.slice"] == expected_slice
    assert json.loads(running_json)
    assert container == expected_prefix + suffix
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
    with admin.connect() as c:
        pg._assert_task_cluster_ownership(c, url, suffix)
        pg._assert_initial_database_empty(c)
        assert pg.is_supported_server_version(pg._read_server_version(c))
    roles = pg._new_task_role_state(suffix)
    pg._provision_task_roles(admin, roles)
    pg._configure_schema_owner_database_create(admin, roles)
    pg._configure_migration_bootstrap_privileges(admin, roles, enabled=True)
    migration = create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    runtime = pg._build_role_specific_runtime(url, roles)
    principal = pg._principal(roles, "operator")
    base = request_for(output)
    base = base.model_copy(
        update={
            "target": base.target.model_copy(
                update={"database": url.database, "operator": principal.name}
            )
        }
    )
    gates: list[str] = []

    def passed(name: str) -> None:
        gates.append(name)
        (output / "evidence.json").write_text(
            json.dumps(
                {
                    "phase": "Phase 6G - R4",
                    "gates": gates,
                    "production_database_operations": 0,
                    "provider_calls": 0,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(name + ": PASS", flush=True)

    def connect(
        kind: EnvironmentLoginClass = "operator", cls: Any = psycopg.Connection
    ) -> Any:
        role = pg._principal(roles, kind)
        return cls.connect(
            host="127.0.0.1",
            port=port,
            dbname=url.database,
            user=role.name,
            password=role.credential,
            sslmode="disable",
            connect_timeout=5,
            autocommit=True,
            row_factory=dict_row,
        )

    service = PostgresqlAccountDisablement(connect)

    def request(owner: UUID, operation: UUID | None = None) -> Any:
        now = datetime.now(UTC)
        return base.model_copy(
            update={
                "owner": owner,
                "operation_id": operation or uuid4(),
                "valid_from": now - timedelta(minutes=1),
                "valid_until": now + timedelta(minutes=10),
            }
        )

    def params(req: Any) -> dict[str, Any]:
        return dict(
            request=req.operation_id,
            owner=req.owner,
            action=req.action,
            reason=req.reason,
            start=req.valid_from,
            end=req.valid_until,
        )

    def raw_disable(c: Connection, req: Any) -> Any:
        return c.execute(text(DISABLE), params(req)).scalar_one()

    def disable(owner: UUID, req: Any = None) -> DisablementResult:
        result = service.run(req or request(owner), "disable")
        assert isinstance(result, DisablementResult)
        return result

    profiles: tuple[tuple[ApplicationLogin, Engine], ...] = (
        ("authenticated", runtime.authenticated_engine),
        ("pre_auth", runtime.pre_auth_engine),
        ("auth", runtime.auth_engine),
    )

    def all_admit() -> None:
        for category, engine in profiles:
            admit_application_database(engine, category)

    def rows(
        table: str, where: str = "true", values: dict[str, Any] | None = None
    ) -> list[str]:
        with admin.connect() as c:
            return sorted(
                c.execute(
                    text(
                        f"SELECT row_to_json(t)::text FROM gmi.{table} t WHERE {where}"
                    ),
                    values or {},
                ).scalars()
            )

    def seed(
        number: int, status: str = "active", role: str = "user"
    ) -> tuple[UUID, UUID]:
        return pg._seed_sign_in_identity(
            admin,
            seed=number,
            now=datetime.now(UTC) - timedelta(hours=1),
            status=status,
            role=role,
        )

    def state(*, include_audit: bool = True) -> dict[str, list[str]]:
        tables = (
            "users",
            "external_identities",
            "application_sessions",
            "automatic_reports",
            "automatic_report_artifacts",
            "research_cost_control",
            "research_cost_owners",
            "research_cost_operations",
            "account_disablement_operations",
        )
        selected = tables if include_audit else tables[:-1]
        return {table: rows(table) for table in selected}

    def cost(c: Connection, owner: UUID, operation: UUID, action: str) -> Any:
        c.execute(
            text("SELECT set_config('app.current_user_id',:owner,true)"),
            {"owner": str(owner)},
        )
        return c.execute(
            text(
                "SELECT gmi.research_cost_command(:owner,:operation,:action,"
                "'extraction',CAST(:policy AS jsonb),440)"
            ),
            dict(
                owner=owner,
                operation=operation,
                action=action,
                policy=json.dumps(synthetic_policy().model_dump(mode="json")),
            ),
        ).scalar_one()

    try:
        if catalog_only:
            from tools.verification.account_disablement_catalog_postgresql import (
                verify_catalog,
            )

            verify_catalog(admin, migration, runtime, roles, url, connect, base, output)
            return
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "g18m0014")
        all_admit()
        for mode in ("disable", "inspect"):
            old_users = rows("users")
            try:
                service.run(request(uuid4()), mode)
            except DisablementError as error:
                assert error.outcome == "schema_not_ready"
            else:
                raise AssertionError("Old schema accepted new action")
            assert old_users == rows("users")
        passed("old_g18m0014_three_admissions_new_cli_schema_not_ready")
        owner_a, _ = seed(1)
        owner_b, _ = seed(2)
        now = datetime.now(UTC) - timedelta(hours=1)
        for owner, n in ((owner_a, 1), (owner_b, 2)):
            for offset in range(3):
                pg._seed_sign_in_session(
                    admin,
                    user_id=owner,
                    now=now,
                    token_seed=n * 10 + offset,
                    revoked=offset == 2,
                    idle_delta=timedelta(minutes=2)
                    if offset == 1
                    else timedelta(hours=12),
                )
            fixture = pg._report_fixture(
                owner, f"report-{n:012x}", "research_report_igdb_game_profile_run"
            )
            with admin.begin() as c:
                c.execute(insert(AutomaticReportRow), fixture.row)
                c.execute(insert(AutomaticReportArtifactRow), list(fixture.artifacts))
                c.execute(
                    insert(AutomaticReportRow),
                    pg._report_tombstone(
                        pg._report_child(fixture, f"report-{n + 10:012x}")
                    ),
                )
        policy = json.dumps(synthetic_policy().model_dump(mode="json"))
        with runtime.operator_engine.begin() as c:
            c.execute(
                text(
                    "SELECT gmi.configure_research_cost("
                    "CAST(:p AS jsonb),10000000,16,true,NULL,0,1,false)"
                ),
                {"p": policy},
            )
            for owner in (owner_a, owner_b):
                c.execute(
                    text(
                        "SELECT gmi.configure_research_cost("
                        "NULL,0,1,false,:owner,1000000,4,true)"
                    ),
                    {"owner": owner},
                )
        completed = uuid4()
        with runtime.authenticated_engine.begin() as c:
            for action, expected_outcome in (
                ("reserve", "reserved"),
                ("dispatch", "authorized"),
                ("settle", "settled"),
                ("close", "closed"),
            ):
                assert (
                    cost(c, owner_a, completed, action)["outcome"] == expected_outcome
                )
        in_flight = uuid4()
        with runtime.authenticated_engine.begin() as c:
            assert cost(c, owner_a, in_flight, "reserve")["outcome"] == "reserved"
            assert cost(c, owner_a, in_flight, "dispatch")["outcome"] == "authorized"
        legacy = state(include_audit=False)
        for direction, revision in (
            ("upgrade", "r4ad0015"),
            ("downgrade", "g18m0014"),
            ("upgrade", "r4ad0015"),
        ):
            with migration.connect() as c:
                pg._run_alembic(c, direction, revision)
            assert legacy == state(include_audit=False)
            all_admit()
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=False)
        passed("new_three_admissions_business_bytes_preserved_upgrade_downgrade")
        before = state()
        req = request(owner_a)
        result = disable(owner_a, req)
        assert (
            result.outcome == "disabled"
            and result.revoked_count == 2
            and result.eligibility_changed
        )
        after = state()
        for table in (
            "external_identities",
            "automatic_reports",
            "automatic_report_artifacts",
            "research_cost_control",
            "research_cost_operations",
        ):
            assert before[table] == after[table]
        for table, key in (
            ("users", "user_id"),
            ("application_sessions", "user_id"),
            ("research_cost_owners", "owner_user_id"),
        ):
            old = {
                json.loads(x)[
                    key if table != "application_sessions" else "session_id"
                ]: json.loads(x)
                for x in before[table]
            }
            for raw in after[table]:
                row = json.loads(raw)
                original = old[
                    row[key if table != "application_sessions" else "session_id"]
                ]
                if row[key] == str(owner_a):
                    expected = dict(original)
                    if table == "users":
                        expected.update(status="disabled", updated_at=row["updated_at"])
                    if table == "research_cost_owners":
                        expected["eligible"] = False
                    if (
                        table == "application_sessions"
                        and original["revoked_at"] is None
                    ):
                        expected.update(
                            revoked_at=row["revoked_at"],
                            revocation_reason="author_account_disabled",
                        )
                    assert row == expected
                else:
                    assert row == original
        replay = disable(owner_a, req)
        assert replay.replayed and replay.occurred_at == result.occurred_at
        assert before["research_cost_operations"] == rows("research_cost_operations")
        with runtime.authenticated_engine.begin() as c:
            assert cost(c, owner_a, in_flight, "settle")["outcome"] == "settled"
            assert cost(c, owner_a, in_flight, "close")["outcome"] == "closed"

        def denied_cost(owner: UUID, operation: UUID, action: str) -> None:
            with runtime.authenticated_engine.begin() as c:
                cost(c, owner, operation, action)

        require_rejected(lambda: denied_cost(owner_a, uuid4(), "reserve"))
        require_rejected(lambda: denied_cost(owner_a, in_flight, "dispatch"))
        assert disable(owner_a).outcome == "already_disabled"
        observed = service.run(req, "inspect")
        assert isinstance(observed, InspectionResult)
        assert (
            observed.invariants_satisfied and observed.historical_outcome == "disabled"
        )
        missing_history = service.run(request(owner_a), "inspect")
        assert isinstance(missing_history, InspectionResult)
        assert missing_history.historical_outcome == "uncertain"
        passed("a_b_raw_data_isolation_all_retained_sessions_no_refund_settle_close")
        before = state()
        require_rejected(
            lambda: disable(owner_b, req.model_copy(update={"owner": owner_b}))
        )
        with runtime.operator_engine.begin() as c:
            require_rejected(
                lambda: raw_disable(c, req.model_copy(update={"reason": "different"}))
            )
        assert before == state()
        for n, status, target_role, outcome in (
            (3, "disabled", "user", "repaired"),
            (4, "active", "operator_admin", "rejected"),
            (5, "deletion_pending", "user", "rejected"),
            (6, "deleted", "user", "rejected"),
        ):
            owner, _ = seed(n, status, target_role)
            pg._seed_sign_in_session(admin, user_id=owner, now=now, token_seed=n * 10)
            original = rows("users", "user_id=:owner", {"owner": owner})
            assert disable(owner).outcome == outcome
            assert original == rows("users", "user_id=:owner", {"owner": owner})
            assert (
                rows("research_cost_owners", "owner_user_id=:owner", {"owner": owner})
                == []
            )
        assert disable(uuid4()).outcome == "not_found"
        limited, _ = seed(7)
        with admin.begin() as c:
            c.execute(
                text("""INSERT INTO gmi.application_sessions
                (session_id,user_id,session_token_hash,created_at,last_seen_at,
                 idle_expires_at,absolute_expires_at,rotation_counter,safe_client_metadata)
                SELECT gen_random_uuid(),:owner,sha256(convert_to(n::text,'UTF8')),
                    now()-interval '1 hour',now()-interval '1 hour',
                    now()+interval '1 hour',now()+interval '2 hours',0,'{}'::jsonb
                    FROM generate_series(1,10001) n"""),
                {"owner": limited},
            )
        before = state()
        require_rejected(lambda: disable(limited))
        assert before == state()
        passed("states_no_seed_limits_id_target_intent_conflicts")
        for kind in ("authenticated", "pre_auth", "auth", "migration"):
            role = pg._principal(roles, kind)
            wrong = request(owner_b)
            wrong = wrong.model_copy(
                update={
                    "target": wrong.target.model_copy(update={"operator": role.name})
                }
            )
            require_rejected(
                lambda: PostgresqlAccountDisablement(lambda: connect(kind)).run(
                    wrong, "disable"
                )
            )
            engine = create_postgresql_engine(pg._role_specific_url(url, role))
            try:
                with engine.connect() as c:
                    require_rejected(lambda: raw_disable(c, wrong))
            finally:
                engine.dispose()
        with admin.connect() as c:
            assert not c.execute(
                text("""SELECT EXISTS (SELECT 1 FROM pg_proc p,
                LATERAL aclexplode(p.proacl) a WHERE p.pronamespace='gmi'::regnamespace
                AND p.proname IN ('disable_account','inspect_account_disablement')
                AND a.grantee=0 AND a.privilege_type='EXECUTE')""")
            ).scalar_one()
        passed("operator_independent_admission_web_migration_public_denied")
        before = state()
        for field in ("database", "operator"):
            wrong = request(owner_b)
            wrong = wrong.model_copy(
                update={
                    "target": wrong.target.model_copy(update={field: "wrong_target"})
                }
            )
            require_rejected(lambda: service.run(wrong, "disable"))
        expired = request(owner_b).model_copy(
            update={
                "valid_from": datetime.now(UTC) - timedelta(minutes=5),
                "valid_until": datetime.now(UTC) - timedelta(minutes=1),
            }
        )
        with runtime.operator_engine.connect() as c:
            require_rejected(lambda: raw_disable(c, expired))
        conflict = service.run(req.model_copy(update={"owner": owner_b}), "inspect")
        assert isinstance(conflict, InspectionResult)
        assert conflict.historical_outcome == "conflict"
        assert not conflict.invariants_satisfied
        for corrupt, restore in (
            (
                "UPDATE public.gmi_alembic_version SET version_num='future0016'",
                "UPDATE public.gmi_alembic_version SET version_num='r4ad0015'",
            ),
            (
                "ALTER TABLE gmi.account_disablement_operations RENAME TO r4_hidden",
                "ALTER TABLE gmi.r4_hidden RENAME TO account_disablement_operations",
            ),
            (
                "REVOKE EXECUTE ON FUNCTION "
                "gmi.inspect_account_disablement(uuid,uuid,text,text) "
                "FROM gmi_operator_runtime",
                "GRANT EXECUTE ON FUNCTION "
                "gmi.inspect_account_disablement(uuid,uuid,text,text) "
                "TO gmi_operator_runtime",
            ),
            (
                "GRANT UPDATE(status) ON gmi.users TO gmi_operator_runtime",
                "REVOKE UPDATE(status) ON gmi.users FROM gmi_operator_runtime",
            ),
        ):
            with admin.begin() as c:
                c.execute(text(corrupt))
            try:
                require_rejected(lambda: disable(owner_b))
                for category, engine in profiles:
                    require_rejected(
                        lambda: admit_application_database(engine, category)
                    )
            finally:
                with admin.begin() as c:
                    c.execute(text(restore))
            all_admit()
        assert before == state()
        passed("wrong_target_window_revision_partial_schema_acl_inspect_conflict")
        for table in (
            "users",
            "application_sessions",
            "research_cost_owners",
            "account_disablement_operations",
        ):
            with admin.begin() as c:
                c.execute(
                    text(
                        "CREATE FUNCTION gmi.r4_test_fault() RETURNS trigger "
                        "LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION "
                        "'Synthetic fault'; END $$"
                    )
                )
                c.execute(
                    text(
                        "CREATE TRIGGER r4_test_fault BEFORE INSERT OR UPDATE "
                        f"ON gmi.{table} FOR EACH ROW "
                        "EXECUTE FUNCTION gmi.r4_test_fault()"
                    )
                )
            before = state()
            try:
                with runtime.operator_engine.connect() as c:
                    require_rejected(lambda: raw_disable(c, request(owner_b)))
                assert before == state()
            finally:
                with admin.begin() as c:
                    c.execute(text(f"DROP TRIGGER r4_test_fault ON gmi.{table}"))
                    c.execute(text("DROP FUNCTION gmi.r4_test_fault()"))
        all_admit()
        passed("each_mutation_step_and_audit_failure_atomic_rollback")
        verify_races(admin, runtime, seed, request, raw_disable, cost, disable)
        passed(
            "two_connections_lock_observed_both_orders_login_rotation_touch_report_cost"
        )
        verify_failures(connect, request, seed, service, output)
        passed("real_commit_uncertainty_read_only_reconcile_close_receipt_no_retry")
        verify_export(admin, connect, url, roles, output, owner_a)
        passed("disabled_owner_export_new_audit_manifest_original_artifact_bytes")
        verify_bff(admin, runtime, seed, disable)
        passed("real_bff_services_synthetic_pg_disabled_old_session_guard_b_isolation")
        before = state()
        with migration.connect() as c:
            require_rejected(lambda: pg._run_alembic(c, "downgrade", "g18m0014"))
        assert before == state()
        all_admit()
        passed("nonempty_downgrade_refused_retained_state_unchanged")
    finally:
        runtime.dispose()
        migration.dispose()
        admin.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--catalog-only", action="store_true")
    args = parser.parse_args()
    verify(args.container, args.output, catalog_only=args.catalog_only)


if __name__ == "__main__":
    main()
