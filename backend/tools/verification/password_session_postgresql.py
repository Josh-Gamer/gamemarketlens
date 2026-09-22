"""Task-owned PostgreSQL 18.6 acceptance for the default-closed R5 candidate."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from uuid import UUID

from sqlalchemy import URL, text
from sqlalchemy.exc import DBAPIError

from alembic import command
from tools.verification import postgresql_foundation as pg


def verify(container: str, output: Path) -> None:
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
    labels_raw, running, ports_raw = raw.strip().split("|")
    labels, ports = json.loads(labels_raw), json.loads(ports_raw)
    suffix = UUID(labels["gmi.task"]).hex[:12]
    assert labels["gmi.slice"] == "phase-6g-r5-password-session"
    assert container == "gmi-r5-password-" + suffix and json.loads(running) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    assert not output.exists()
    output.mkdir()
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r5-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = pg.create_postgresql_engine(url)
    migration = None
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
        gates.append("predecessor_r4it0016")
        from game_market_intel.api.bff_application_database import (
            admit_application_database,
        )
        from game_market_intel.storage.postgresql.password_recovery_catalog import (
            require_policy_configuration,
        )
        from tools.verification.password_session_scenarios import CONFIG, rejected

        legacy = pg._build_role_specific_runtime(url, roles)
        try:
            for category, engine in (
                ("authenticated", legacy.authenticated_engine),
                ("auth", legacy.auth_engine),
                ("pre_auth", legacy.pre_auth_engine),
            ):
                assert admit_application_database(engine, category) == "r4it0016"
                assert require_policy_configuration(engine, None) is False
                rejected(
                    lambda: require_policy_configuration(engine, CONFIG),
                    (ValueError,),
                )
        finally:
            legacy.dispose()
        gates.append("actual_r4_disabled_admitted_candidate_rejected_without_migration")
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
            command.upgrade(pg._alembic_config(connection), "r5ps0017")
        with admin.connect() as connection:
            assert (
                connection.execute(
                    text("SELECT version_num FROM public.gmi_alembic_version")
                ).scalar_one()
                == "r5ps0017"
            )
            assert (
                connection.execute(
                    text("SELECT active FROM gmi.password_security_policy")
                ).scalar_one()
                is False
            )
            assert (
                connection.execute(
                    text("SELECT count(*) FROM gmi.password_change_receipts")
                ).scalar_one()
                == 0
            )
        gates.append("additive_default_inactive_migration")
        from game_market_intel.storage.postgresql.password_recovery_catalog import (
            password_catalog_snapshot,
        )
        from game_market_intel.storage.postgresql.research_cost_catalog import (
            catalog_fingerprint,
        )

        with admin.connect() as connection:
            snapshot = password_catalog_snapshot(connection)
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print("CATALOG: " + catalog_fingerprint(snapshot), flush=True)

        def passed(name: str) -> None:
            gates.append(name)
            (output / "evidence.json").write_text(
                json.dumps(
                    {
                        "revision": "r5ps0017",
                        "gates": gates,
                        "production_sql": 0,
                        "live_provider_calls": 0,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            print("PASS: " + name, flush=True)

        receiver_name = "gmi_r5_receiver_" + suffix
        receiver_password = "synthetic-r5-receiver-" + suffix
        with admin.begin() as connection:
            connection.exec_driver_sql(
                f"CREATE ROLE {receiver_name} LOGIN NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOREPLICATION NOBYPASSRLS "
                f"PASSWORD '{receiver_password}'"
            )
            connection.exec_driver_sql(
                f"GRANT gmi_password_receiver_runtime TO {receiver_name} "
                "WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
            )
        receiver = pg.create_postgresql_engine(
            url.set(
                username=receiver_name,
                password=receiver_password,
            )
        )
        runtime = pg._build_role_specific_runtime(url, roles)
        try:
            from tools.verification.password_session_scenarios import (
                verify as scenarios,
            )

            scenarios(admin, runtime, receiver, migration, output, passed)
        finally:
            receiver.dispose()
            runtime.dispose()
    except DBAPIError as error:
        # Task fixtures only; emit SQLSTATE and the primary diagnostic, not SQL,
        # bound parameters, credentials or an exception traceback.
        original = error.orig
        state = getattr(original, "sqlstate", None)
        diagnostic = getattr(getattr(original, "diag", None), "message_primary", None)
        (output / "failure.json").write_text(
            json.dumps(
                {
                    "passed_before_failure": gates,
                    "sqlstate": state,
                    "diagnostic": diagnostic,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        raise RuntimeError(
            "Task PostgreSQL acceptance failed; inspect failure.json."
        ) from None
    except Exception as error:
        (output / "failure.json").write_text(
            json.dumps(
                {"passed_before_failure": gates, "error_class": type(error).__name__},
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        raise
    finally:
        if migration is not None:
            migration.dispose()
        admin.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    verify(args.container, args.output)
