"""Dedicated R5 task-PG acceptance; reuse the foundation and R5 verification owners."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from uuid import UUID

from sqlalchemy import URL, text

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
    assert labels["gmi.slice"] == "phase-6g-r5-session-usability"
    assert container == "gmi-r5-usability-" + suffix and json.loads(running) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    assert not output.exists()
    output.mkdir()
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r5usability-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = pg.create_postgresql_engine(url)
    migration = None
    runtime = None
    receiver = None
    gates: list[str] = []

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
            url.set(username=receiver_name, password=receiver_password)
        )
        runtime = pg._build_role_specific_runtime(url, roles)
        from tools.verification.research_session_boundaries import seed_historical
        from tools.verification.research_session_boundaries import (
            verify as verify_boundaries,
        )
        from tools.verification.research_session_scenarios import verify_v1, verify_v2

        historical = seed_historical(admin)

        verify_v1(admin, runtime, receiver, "r4oc0019", 801, passed)
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r4jg0020")
        verify_v1(admin, runtime, receiver, "r4jg0020", 802, passed)
        with admin.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT c.relname,k.conname,pg_get_constraintdef(k.oid) "
                    "FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid "
                    "WHERE c.relname IN ('password_security_policy',"
                    "'password_session_evidence','password_cost_bindings') "
                    "AND k.contype='c' ORDER BY c.relname,k.conname"
                )
            ).all()
            (output / "predecessor-constraints.json").write_text(
                json.dumps([list(row) for row in rows], indent=2) + "\n",
                encoding="utf-8",
            )
        gates.append("r4jg0020_synthetic_predecessor")
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5su0021")
        gates.append("additive_r5su0021_install")
        from game_market_intel.storage.postgresql.password_recovery_catalog import (
            password_catalog_snapshot,
        )

        with admin.connect() as connection:
            catalog = password_catalog_snapshot(connection, revision="r5su0021")
            (output / "catalog.json").write_text(
                json.dumps(catalog, indent=2) + "\n", encoding="utf-8"
            )
            assert (
                connection.execute(
                    text("SELECT version FROM gmi.password_security_policy")
                ).scalar_one()
                == "r5-fresh-auth-300-v1"
            )
            assert (
                connection.execute(
                    text("SELECT count(*) FROM gmi.session_policy_transition")
                ).scalar_one()
                == 0
            )
        gates.append("migration_does_not_adopt_v2")
        old = verify_v1(admin, runtime, receiver, "r5su0021", 803, passed)
        from tools.verification.research_session_additional import (
            issuance_and_intents,
            issuance_ordering,
            transition_negatives,
        )

        transition_negatives(admin, runtime, old, passed)
        verify_v2(admin, runtime, receiver, old, passed)
        verify_boundaries(admin, runtime, historical, passed)
        issuance_and_intents(admin, runtime, passed)
        import asyncio

        from tools.verification.research_session_oidc import verify as verify_oidc

        asyncio.run(verify_oidc(admin, runtime, passed))
        from tools.verification.research_session_http_cases import verify as verify_http

        asyncio.run(verify_http(admin, runtime, passed))
        issuance_ordering(admin, runtime, receiver, passed)
        from game_market_intel.authentication.research_session_policy import V2
        from tools.verification.joint_pg_flow import exercise_joint
        from tools.verification.joint_pg_session import _verify as verify_joint_session
        from tools.verification.opencritic_pg_flow import configure

        configure(runtime, None)
        asyncio.run(
            exercise_joint(
                admin,
                runtime,
                url,
                roles,
                receiver.url,
                output,
                gates,
                c17=True,
                session_policy=V2,
            )
        )
        asyncio.run(verify_joint_session(admin, runtime, gates, session_policy=V2))
        from tools.verification.research_session_serialization import (
            verify as verify_serialization,
        )

        verify_serialization(admin, runtime, receiver, passed)
    finally:
        (output / "gates.json").write_text(
            json.dumps(gates, indent=2) + "\n", encoding="utf-8"
        )
        if migration is not None:
            migration.dispose()
        admin.dispose()
        if receiver is not None:
            receiver.dispose()
        if runtime is not None:
            runtime.dispose()
    print(json.dumps(gates), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    verify(args.container, args.output)


if __name__ == "__main__":
    main()
