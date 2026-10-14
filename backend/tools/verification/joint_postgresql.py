"""Task-owned PostgreSQL 18.6 evidence for durable joint source admission."""

from __future__ import annotations

import argparse
import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import URL, text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointStop,
)
from game_market_intel.storage.postgresql.joint_registry import (
    JointPermissionSnapshot,
    JointRegistryConfiguration,
    JointSourceGrant,
    configure_joint_registry,
)
from game_market_intel.storage.postgresql.joint_sources import (
    JointRun,
    JointSourceAdmission,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    TRANSITION_FUNCTIONS,
    TRANSITION_TABLES,
)
from game_market_intel.storage.postgresql.report_family_catalog import REPORT_CHECK_SQL
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tests.unit.test_joint_game_evidence import scope
from tools.verification import postgresql_foundation as pg
from tools.verification.opencritic_pg_flow import configure, issue
from tools.verification.password_session_scenarios import CONFIG

TABLES = {
    "joint_identity_manifests",
    "joint_source_grants",
    "joint_runs",
    "joint_source_permits",
}
FUNCTIONS = {
    "joint_source_command",
    "configure_joint_sources",
    "read_joint_sources",
    "revoke_joint_sources",
}


def _safe_error_codes(error: BaseException) -> list[str]:
    if not isinstance(error, AssertionError) or len(error.args) != 1:
        return []
    try:
        value = json.loads(str(error.args[0]))
        return [
            item["code"]
            for item in value["errors"]
            if isinstance(item["code"], str) and item["code"].replace("_", "").isalpha()
        ]
    except (ValueError, TypeError, KeyError):
        return []


def verify(container: str, output: Path, *, c17: bool = False) -> None:
    inspected = subprocess.check_output(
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
    raw_labels, running, raw_ports = inspected.strip().split("|")
    labels, ports = json.loads(raw_labels), json.loads(raw_ports)
    suffix = UUID(labels["gmi.task"]).hex[:12]
    prefix = "gmi-c17-" if c17 else "gmi-r4-joint-"
    assert labels["gmi.slice"] == ("phase-6g-c17" if c17 else "phase-6g-r4-joint")
    assert container == prefix + suffix and json.loads(running) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    assert not output.exists()
    output.mkdir()
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r4joint-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = pg.create_postgresql_engine(url)
    migration = runtime = None
    gates: list[str] = []
    try:
        with admin.connect() as connection:
            pg._assert_task_cluster_ownership(connection, url, suffix)
            pg._assert_initial_database_empty(connection)
            assert pg._read_server_version(connection) == 180006
        roles = pg._new_task_role_state(suffix)
        pg._provision_task_roles(admin, roles)
        pg._configure_schema_owner_database_create(admin, roles)
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=True)
        migration = pg.create_postgresql_engine(
            pg._role_specific_url(url, pg._principal(roles, "migration"))
        )
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r4it0016")
        with admin.begin() as connection:
            for role in (
                "gmi_password_function_owner",
                "gmi_password_receiver_runtime",
            ):
                connection.exec_driver_sql(
                    f"CREATE ROLE {role} NOLOGIN NOSUPERUSER NOCREATEDB "
                    "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                )
            connection.exec_driver_sql(
                "GRANT gmi_password_function_owner TO gmi_schema_owner "
                "WITH INHERIT FALSE, SET TRUE, ADMIN FALSE"
            )
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r4oc0019")
        runtime = pg._build_role_specific_runtime(url, roles)
        from game_market_intel.api.bff_application_database import (
            admit_application_database,
        )

        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("pre_auth", runtime.pre_auth_engine),
            ("auth", runtime.auth_engine),
        ):
            assert admit_application_database(engine, category) == "r4oc0019"
        with runtime.operator_engine.begin() as connection:
            connection.execute(
                text("SELECT gmi.configure_password_security(:i,:t,:c,:o,true)"),
                dict(
                    i=CONFIG.issuer,
                    t=CONFIG.tenant,
                    c=CONFIG.connection_id,
                    o=CONFIG.target_origin,
                ),
            )
        with admin.connect() as connection:
            previous_policy = connection.execute(
                text("SELECT row_to_json(p) FROM gmi.password_security_policy p")
            ).scalar_one()
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r4jg0020")
        with admin.connect() as connection:
            assert (
                previous_policy
                == connection.execute(
                    text("SELECT row_to_json(p) FROM gmi.password_security_policy p")
                ).scalar_one()
            )
            assert (
                connection.scalar(text("SELECT count(*) FROM gmi.joint_source_grants"))
                == 0
            )
            assert (
                connection.scalar(
                    text("SELECT count(*) FROM gmi.joint_identity_manifests")
                )
                == 0
            )
            # Diagnostic bounds only; runtime fingerprints remain separately frozen.
            catalog = connection.execute(
                text(
                    _CATALOG_TEMPLATE.format(
                        **CatalogLimits(64, 512, 1024, 128, 128, 64)._asdict()
                    )
                ),
                {
                    "tables": sorted(TRANSITION_TABLES | TABLES),
                    "functions": sorted(TRANSITION_FUNCTIONS | FUNCTIONS),
                },
            ).scalar_one()
            triggers = [
                list(row)
                for row in connection.execute(
                    text(
                        "SELECT c.relname,t.tgname,pg_get_triggerdef(t.oid) "
                        "FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid "
                        "JOIN pg_namespace n ON n.oid=c.relnamespace "
                        "WHERE n.nspname='gmi' AND NOT t.tgisinternal "
                        "ORDER BY c.relname,t.tgname LIMIT 4"
                    )
                )
            ]
            checks = [list(row) for row in connection.execute(text(REPORT_CHECK_SQL))]
            from tools.verification.joint_report_checks import (
                verify_joint_report_checks,
            )

            verify_joint_report_checks(connection)
        gates.append("joint_contract_excludes_legacy_and_ORM_agrees")
        print(gates[-1] + ": PASS", flush=True)
        snapshot = {"catalog": catalog, "triggers": triggers}
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (output / "report_checks.json").write_text(
            json.dumps(checks, indent=2) + "\n", encoding="utf-8"
        )
        gates.append("migration_preserves_active_R5_and_seeds_no_grants")
        print(gates[-1] + ": PASS", flush=True)
        verify_source_budget(admin, runtime, gates)
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("pre_auth", runtime.pre_auth_engine),
            ("auth", runtime.auth_engine),
        ):
            assert admit_application_database(engine, category) == "r4jg0020"
        gates.append("old_and_joint_schema_admit_all_three_application_logins")
        print(gates[-1] + ": PASS", flush=True)
        from tools.verification.joint_pg_flow import run_joint_flow

        run_joint_flow(admin, runtime, url, roles, output, gates, c17=c17)
        from tools.verification.joint_pg_admission import verify as verify_admission
        from tools.verification.joint_pg_export import verify as verify_export

        verify_admission(admin, runtime, gates)
        verify_export(admin, url, output, gates)
        from tools.verification.joint_pg_history import verify as verify_history

        verify_history(admin, runtime, gates)
        from tools.verification.joint_pg_session import verify as verify_session

        verify_session(admin, runtime, gates)
        from tools.verification.joint_pg_model_boundaries import verify as verify_model
        from tools.verification.joint_pg_ordering import verify as verify_ordering

        verify_ordering(admin, runtime, gates)
        verify_model(admin, runtime, gates)
        from tools.verification.joint_pg_catalog import verify as verify_catalog

        verify_catalog(admin, gates)
        evidence = {
            "gates": gates,
            "catalog_sha256": catalog_fingerprint(snapshot),
            "projection_counts": {
                key: len(value)
                for key, value in catalog.items()
                if isinstance(value, list)
            },
            "real_source_calls": 0,
            "real_model_calls": 0,
            "production_sql": 0,
        }
        (output / "evidence.json").write_text(
            json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(evidence), flush=True)
    except BaseException as error:
        import traceback

        causes = []
        current: BaseException | None = error
        while current is not None and len(causes) < 8:
            causes.append(
                {
                    "type": type(current).__name__,
                    "http_error_codes": _safe_error_codes(current),
                    "frames": [
                        [Path(frame.filename).name, frame.lineno, frame.name]
                        for frame in traceback.extract_tb(current.__traceback__)
                    ],
                }
            )
            current = current.__cause__ or current.__context__
        (output / "failure.json").write_text(
            json.dumps(
                {
                    "passed_before_failure": gates,
                    "causes": causes,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        raise
    finally:
        if runtime is not None:
            runtime.dispose()
        if migration is not None:
            migration.dispose()
        admin.dispose()


def verify_source_budget(
    admin: pg.Engine,
    runtime: pg._RoleSpecificRuntime,
    gates: list[str],
) -> None:
    now = datetime.now(UTC)
    owner, identity = pg._seed_sign_in_identity(
        admin,
        seed=91,
        now=now - timedelta(hours=1),
    )
    configure(runtime, None)
    configure(runtime, owner)
    request, issued = issue(runtime, owner, identity, 91, b"J" * 32)
    proof = BusinessSessionAuthorization(
        owner,
        request.session_id,
        request.session_token_hash,
        issued.absolute_expires_at,
    )
    selected = scope(("opencritic",), at=now)
    manifest = JointIdentityManifest(
        manifest_id=uuid4(),
        scope=selected,
        verified_at=now,
        expires_at=now + timedelta(hours=1),
    )
    grant = JointSourceGrant(
        grant_id=uuid4(),
        owner_user_id=owner,
        provider="opencritic",
        account_reference="synthetic-account",
        window_reference=uuid4(),
        starts_at=now - timedelta(seconds=1),
        ends_at=now + timedelta(hours=1),
        scope_sha256=selected.sha256,
        request_limit=2,
        byte_limit=524288,
        permission_snapshot=JointPermissionSnapshot(
            entitlement="prepaid_allowance",
            plan="synthetic-plan",
            approval_reference="synthetic:joint-verification",
            incremental_spend_ceiling=0,
            overage_exposure=False,
            use_versions={"opencritic": "synthetic:use-v1"},
        ),
    )
    with Session(runtime.operator_engine) as session:
        configure_joint_registry(
            session,
            JointRegistryConfiguration(
                owner_user_id=owner,
                manifest=manifest,
                grants=(grant,),
            ),
        )
        session.commit()

    def factory(value: UUID) -> PostgresqlAuthenticatedPersistenceUnitOfWork:
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated,
            owner_user_id=value,
        )

    with authorization_scope(proof):
        for index in range(3):
            # Rebuilding both owners is intentional: the database owns the budget.
            costs = ResearchCostAdmission(factory)
            admission = JointSourceAdmission(factory)
            operation = costs.reserve(owner, current_cost_policy(synthetic=True).model)
            run = JointRun(
                owner, operation.operation_id, manifest.manifest_id, selected.sha256
            )
            assert admission.command(run, "admit")["outcome"] == "admitted"
            try:
                if index < 2:
                    permit, remaining = admission.permit(
                        run,
                        grant.grant_id,
                        "opencritic",
                        "detail",
                        262144,
                    )
                    assert remaining == 1 - index
                    admission.command(run, "observe", permit=permit, maximum_bytes=10)
                else:
                    try:
                        admission.permit(
                            run,
                            grant.grant_id,
                            "opencritic",
                            "detail",
                            262144,
                        )
                    except JointStop as error:
                        assert error.reason == "quota_exhausted"
                    else:
                        raise AssertionError("New run reset the durable source budget.")
            finally:
                admission.command(run, "close")
                costs.close(operation)
    with admin.connect() as connection:
        assert tuple(
            connection.execute(
                text(
                    "SELECT requests_occupied,bytes_occupied "
                    "FROM gmi.joint_source_grants"
                )
            ).one()
        ) == (2, 524288)
    gates.append("three_runs_rebuilt_resource_owners_share_two_nonrefundable_permits")
    print(gates[-1] + ": PASS", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--c17", action="store_true")
    args = parser.parse_args()
    verify(args.container, args.output, c17=args.c17)


if __name__ == "__main__":
    main()
