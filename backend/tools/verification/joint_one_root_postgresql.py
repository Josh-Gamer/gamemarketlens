"""Fresh task-only PG18.6 for one-root acceptance on the adopted r5ae0025 schema."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import traceback
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import URL, text
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.storage.postgresql.password_capacity_transition import (
    expand_password_revalidation,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    password_catalog_snapshot,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    ACCOUNT_ERRORS_CATALOG_SHA256,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.research_session_transition import (
    PasswordRevalidationAdoption,
    transition_research_session_policy,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.password_revalidation_cases import CONFIG, ISSUER, MANAGEMENT

BACKEND = Path(__file__).resolve().parents[2]


def verify(container: str, output: Path, scenario: str) -> None:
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
    labels_raw, running, ports_raw = inspected.strip().split("|")
    labels, ports = json.loads(labels_raw), json.loads(ports_raw)
    suffix = UUID(labels["gmi.task"]).hex[:12]
    assert labels["gmi.slice"] == "phase-6g-r4-joint-one-root"
    assert container == "gmi-joint-one-root-" + suffix
    assert json.loads(running) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    assert output.is_absolute() and not output.exists()
    output.mkdir(parents=True)
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-joint-one-root-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5", "sslmode": "disable"},
    )
    admin = pg.create_postgresql_engine(url)
    migration = runtime = None
    extras = []
    gates = []

    def passed(name):
        gates.append(name)
        print("PASS: " + name, flush=True)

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
                "gmi_password_revalidation_runtime",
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
            pg._run_alembic(connection, "upgrade", "r5ir0022")
        runtime = pg._build_role_specific_runtime(url, roles)
        owners = []
        for seed in (930, 931):
            owner, identity = pg._seed_sign_in_identity(
                admin, seed=seed, now=datetime.now(UTC) - timedelta(hours=1)
            )
            with admin.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE gmi.external_identities SET issuer=:i,subject=:s "
                        "WHERE external_identity_id=:e"
                    ),
                    dict(i=ISSUER, s="auth0|independent-" + str(seed), e=identity),
                )
            owners.append((owner, identity, seed))
        with runtime.operator_engine.begin() as connection:
            assert connection.scalar(
                text("SELECT gmi.configure_password_security(:i,:t,:c,:o,true)"),
                dict(
                    i=ISSUER,
                    t=CONFIG.tenant,
                    c=CONFIG.connection_id,
                    o=CONFIG.target_origin,
                ),
            )
        predecessor = uuid4()
        with Session(runtime.operator_engine) as transaction:
            transition_research_session_policy(
                transaction,
                predecessor,
                CONFIG,
                revalidation=PasswordRevalidationAdoption(
                    MANAGEMENT.client_id,
                    MANAGEMENT.connection,
                    tuple(item[0] for item in owners),
                    320,
                    24,
                ),
            )
            transaction.commit()
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5pt0024")
        with Session(runtime.operator_engine) as transaction:
            expand_password_revalidation(
                transaction, request_id=uuid4(), expected_request_id=predecessor
            )
            transaction.commit()
        for purpose, capability in (
            ("receiver", "gmi_password_receiver_runtime"),
            ("checker", "gmi_password_revalidation_runtime"),
        ):
            login = "gmi_joint_" + purpose + "_" + suffix
            password = "synthetic-joint-" + purpose + "-" + suffix
            with admin.begin() as connection:
                connection.exec_driver_sql(
                    f"CREATE ROLE {login} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    f"NOREPLICATION NOBYPASSRLS PASSWORD '{password}'"
                )
                connection.exec_driver_sql(
                    f"GRANT {capability} TO {login} "
                    "WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
                )
            extras.append(
                pg.create_postgresql_engine(url.set(username=login, password=password))
            )
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5ae0025")
        with admin.connect() as connection:
            fingerprint = catalog_fingerprint(
                password_catalog_snapshot(connection, revision="r5ae0025")
            )
        assert fingerprint == ACCOUNT_ERRORS_CATALOG_SHA256
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("auth", runtime.auth_engine),
            ("pre_auth", runtime.pre_auth_engine),
        ):
            assert admit_application_database(engine, category) == "r5ae0025"
        passed("existing_r5ae0025_catalog_and_principals_unchanged")
        from tools.verification.joint_one_root_pg_flow import exercise

        with installed_offline_cli_guards():
            exercise(
                admin,
                runtime,
                url,
                roles,
                extras[0],
                extras[1],
                owners[1],
                scenario,
                output,
                passed,
            )
    finally:
        (output / "evidence.json").write_text(
            json.dumps(
                {
                    "scenario": scenario,
                    "gates": gates,
                    "real_source_calls": 0,
                    "real_model_calls": 0,
                    "production_sql": 0,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        for engine in extras:
            engine.dispose()
        if runtime is not None:
            runtime.dispose()
        if migration is not None:
            migration.dispose()
        admin.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--scenario", choices=("success", "concurrent", "uncertain"), required=True
    )
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if args.child:
        try:
            assert_canonical_offline_child_environment(os.environ, BACKEND)
            with installed_offline_cli_guards():
                attest_offline_cli_guards()
                verify(args.container, args.output, args.scenario)
        except Exception as error:
            print("FAIL: " + type(error).__name__, flush=True)
            for frame in traceback.extract_tb(error.__traceback__):
                print(f"{Path(frame.filename).name}:{frame.lineno} {frame.name}")
            raise SystemExit(1) from None
        return
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.verification.joint_one_root_postgresql",
            "--child",
            "--container",
            args.container,
            "--output",
            str(args.output),
            "--scenario",
            args.scenario,
        ],
        cwd=BACKEND,
        env=build_offline_child_environment(BACKEND),
        timeout=240,
        check=False,
    )
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
