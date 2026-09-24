"""Task-owned loopback PG acceptance with the canonical offline isolation."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import traceback
from pathlib import Path
from uuid import UUID

from sqlalchemy import URL, text

from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)

BACKEND = Path(__file__).resolve().parents[2]


def verify(container: str, output: Path) -> None:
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
    assert labels["gmi.slice"] == "phase-6g-r5-independent-revalidation"
    assert container == "gmi-r5-independent-" + suffix
    assert json.loads(running) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    assert output.is_absolute() and not output.exists()
    output.mkdir(parents=True)
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r5independent-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = pg.create_postgresql_engine(url)
    migration = None
    runtime = None
    extra_engines = []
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
            pg._run_alembic(connection, "upgrade", "r4oc0019")
        from tools.verification.password_revalidation_compat import verify as compat

        runtime = pg._build_role_specific_runtime(url, roles)
        compat(admin, runtime, url, roles, passed)
        runtime.dispose()
        runtime = None
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5su0021")
            pg._run_alembic(connection, "upgrade", "r5ir0022")
        print("PASS: additive_migration_chain", flush=True)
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

        with admin.connect() as connection:
            catalog = connection.execute(
                text(
                    _CATALOG_TEMPLATE.format(
                        **CatalogLimits(40, 400, 600, 100, 120, 70)._asdict()
                    )
                ),
                {
                    "tables": sorted(USABILITY_TABLES | REVALIDATION_TABLES),
                    "functions": sorted(USABILITY_FUNCTIONS | REVALIDATION_FUNCTIONS),
                },
            ).scalar_one()
            triggers = connection.execute(
                text(
                    "SELECT c.relname,t.tgname,pg_get_triggerdef(t.oid) "
                    "FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid "
                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE n.nspname='gmi' AND NOT t.tgisinternal "
                    "ORDER BY c.relname,t.tgname LIMIT 4"
                )
            ).all()
            snapshot = {"catalog": catalog, "triggers": [list(r) for r in triggers]}
            (output / "catalog.json").write_text(
                json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
            )
            print("DISCOVERY ONLY: " + catalog_fingerprint(snapshot), flush=True)
            print(
                "COUNTS: "
                + json.dumps(
                    {k: len(v) for k, v in catalog.items() if isinstance(v, list)}
                ),
                flush=True,
            )
            assert (
                connection.execute(
                    text("SELECT version FROM gmi.password_security_policy")
                ).scalar_one()
                == "r5-fresh-auth-300-v1"
            )
            assert (
                connection.execute(
                    text("SELECT required FROM gmi.password_revalidation_policy")
                ).scalar_one()
                is False
            )
        passed("upgrade_does_not_adopt")
        runtime = pg._build_role_specific_runtime(url, roles)
        for purpose, capability in (
            ("receiver", "gmi_password_receiver_runtime"),
            ("checker", "gmi_password_revalidation_runtime"),
        ):
            login = "gmi_ir_" + purpose + "_" + suffix
            password = "synthetic-ir-" + purpose + "-" + suffix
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
            extra_engines.append(
                pg.create_postgresql_engine(url.set(username=login, password=password))
            )
        from tools.verification.password_revalidation_cases import verify as cases

        cases(
            admin,
            runtime,
            extra_engines[0],
            extra_engines[1],
            passed,
            url=url,
            roles=roles,
            output=output,
        )
        from tools.verification.password_revalidation_http import verify as http_cases

        http_cases(
            admin, runtime, url, roles, extra_engines[0], extra_engines[1], passed
        )
        from tools.verification.password_revalidation_limits import verify as limits

        limits(admin, extra_engines[1], passed)
    finally:
        (output / "gates.json").write_text(
            json.dumps(gates, indent=2) + "\n", encoding="utf-8"
        )
        for engine in extra_engines:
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
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if args.child:
        try:
            assert_canonical_offline_child_environment(os.environ, BACKEND)
            with installed_offline_cli_guards():
                attest_offline_cli_guards()
                verify(args.container, args.output)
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
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.verification.password_revalidation_postgresql",
            "--child",
            "--container",
            args.container,
            "--output",
            str(args.output),
        ],
        cwd=BACKEND,
        env=build_offline_child_environment(BACKEND),
        timeout=240,
        check=False,
    )
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
