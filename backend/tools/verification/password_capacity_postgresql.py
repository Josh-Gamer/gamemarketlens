"""Task-owned PG 18.6 capacity discovery/acceptance; no live provider requests."""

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

from game_market_intel.storage.postgresql.password_recovery_catalog import (
    USABILITY_FUNCTIONS,
    USABILITY_TABLES,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    REVALIDATION_FUNCTIONS,
    REVALIDATION_TABLES,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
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


def verify(container: str, output: Path, discover: bool, *, exercise=None) -> None:
    raw = subprocess.check_output(
        [
            "docker",
            "inspect",
            "--format",
            "{{json .Config.Labels}}|{{json .State.Running}}"
            "|{{json .NetworkSettings.Ports}}",
            container,
        ],
        encoding="utf-8",
        timeout=15,
    )
    labels_raw, running, ports_raw = raw.strip().split("|")
    labels, ports = json.loads(labels_raw), json.loads(ports_raw)
    suffix = UUID(labels["gmi.task"]).hex[:12]
    assert labels["gmi.slice"] == "phase-6g-r5-public-test-capacity"
    assert container == "gmi-r5-capacity-" + suffix
    assert json.loads(running) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    assert output.is_absolute() and not output.exists()
    output.mkdir(parents=True)
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r5capacity-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = pg.create_postgresql_engine(url)
    migration = runtime = None
    extras = []
    gates = []

    def passed(name: str) -> None:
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
        for seed in range(2700, 2800):
            owner, identity = pg._seed_sign_in_identity(
                admin, seed=seed, now=datetime.now(UTC) - timedelta(hours=1)
            )
            with admin.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE gmi.external_identities SET issuer=:i,subject=:s "
                        "WHERE external_identity_id=:e"
                    ),
                    dict(i=ISSUER, s="auth0|capacity-" + str(seed), e=identity),
                )
            owners.append(owner)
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
                    tuple(owners[:2]),
                    320,
                    24,
                ),
            )
            transaction.commit()
        from game_market_intel.api.bff_application_database import (
            admit_application_database,
        )

        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("auth", runtime.auth_engine),
            ("pre_auth", runtime.pre_auth_engine),
        ):
            assert admit_application_database(engine, category) == "r5ir0022"
        passed("code_first_compatibility_with_adopted_predecessor_database")
        with admin.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO gmi.password_revalidation_budget"
                    "(day,user_count,token_count,next_user_at,next_token_at) VALUES"
                    "((clock_timestamp() AT TIME ZONE 'UTC')::date,19,2,"
                    "clock_timestamp(),clock_timestamp())"
                )
            )
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5pc0023")
        with admin.connect() as connection:
            policy = connection.scalar(text("SELECT gmi.password_revalidation_state()"))
            assert policy["required"] is True
            assert policy["owners"] == [str(o) for o in owners[:2]]
            assert (policy["coverage"], policy["max_inflight"]) == ("allowlist", 1)
            assert (policy["daily_users"], policy["daily_tokens"]) == (320, 24)
            assert policy["usage"]["user_count"] == 19
            assert policy["usage"]["token_count"] == 2
            assert policy["request_id"] == str(predecessor)
            snapshot = connection.scalar(
                text(
                    _CATALOG_TEMPLATE.format(
                        **CatalogLimits(40, 400, 600, 100, 120, 70)._asdict()
                    )
                ),
                {
                    "tables": sorted(USABILITY_TABLES | REVALIDATION_TABLES),
                    "functions": sorted(USABILITY_FUNCTIONS | REVALIDATION_FUNCTIONS),
                },
            )
            triggers = connection.execute(
                text(
                    "SELECT c.relname,t.tgname,pg_get_triggerdef(t.oid) "
                    "FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid "
                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE n.nspname='gmi' AND NOT t.tgisinternal "
                    "ORDER BY c.relname,t.tgname LIMIT 4"
                )
            ).all()
            catalog = {"catalog": snapshot, "triggers": [list(r) for r in triggers]}
            (output / "catalog.json").write_text(
                json.dumps(catalog, indent=2) + "\n", encoding="utf-8"
            )
            print("DISCOVERY ONLY: " + catalog_fingerprint(catalog), flush=True)
            print(
                "COUNTS: "
                + json.dumps(
                    {k: len(v) for k, v in snapshot.items() if isinstance(v, list)}
                ),
                flush=True,
            )
        passed("additive_upgrade_preserves_adopted_v2_scope_and_daily_usage")
        if discover:
            return
        for purpose, capability in (
            ("receiver", "gmi_password_receiver_runtime"),
            ("checker", "gmi_password_revalidation_runtime"),
        ):
            login = "gmi_pc_" + purpose + "_" + suffix
            password = "synthetic-pc-" + purpose + "-" + suffix
            with admin.begin() as connection:
                connection.exec_driver_sql(
                    f"CREATE ROLE {login} LOGIN NOSUPERUSER NOCREATEDB "
                    "NOCREATEROLE NOREPLICATION NOBYPASSRLS "
                    f"PASSWORD '{password}'"
                )
                connection.exec_driver_sql(
                    f"GRANT {capability} TO {login} "
                    "WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
                )
            extras.append(
                pg.create_postgresql_engine(url.set(username=login, password=password))
            )
        from tools.verification.password_capacity_cases import verify as cases

        cases(admin, runtime, extras[0], extras[1], owners, predecessor, passed, output)
        if exercise is not None:
            exercise(admin, runtime, url, roles, extras[0], extras[1], owners, output)
    finally:
        (output / "gates.json").write_text(
            json.dumps(gates, indent=2) + "\n", encoding="utf-8"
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
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--discover", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if args.child:
        try:
            assert_canonical_offline_child_environment(os.environ, BACKEND)
            with installed_offline_cli_guards():
                attest_offline_cli_guards()
                verify(args.container, args.output, args.discover)
        except Exception as error:
            while error is not None:
                print("FAIL: " + type(error).__name__, flush=True)
                for frame in traceback.extract_tb(error.__traceback__):
                    path = Path(frame.filename)
                    if path.is_relative_to(BACKEND):
                        print(
                            f"{path.relative_to(BACKEND)}:{frame.lineno} {frame.name}",
                            flush=True,
                        )
                error = error.__context__
            raise SystemExit(1) from None
        return
    args_list = [
        sys.executable,
        "-m",
        "tools.verification.password_capacity_postgresql",
        "--child",
        "--container",
        args.container,
        "--output",
        str(args.output),
    ]
    if args.discover:
        args_list.append("--discover")
    result = subprocess.run(
        args_list,
        cwd=BACKEND,
        env=build_offline_child_environment(BACKEND),
        timeout=240,
        check=False,
    )
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
