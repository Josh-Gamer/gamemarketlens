"""Exclusive synthetic PG catalog and report acceptance for Phase 6G R4."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from uuid import UUID

from sqlalchemy import URL, text

from game_market_intel.storage.postgresql.password_recovery_catalog import (
    TRANSITION_CATALOG_SHA256,
    password_catalog_snapshot,
)
from game_market_intel.storage.postgresql.report_family_catalog import REPORT_CHECK_SQL
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.opencritic_pg_export import verify as verify_export
from tools.verification.opencritic_pg_flow import configure, run_exercise
from tools.verification.password_session_scenarios import CONFIG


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
    assert labels["gmi.slice"] == "phase-6g-r4-opencritic"
    assert container == "gmi-r4-opencritic-" + suffix
    assert json.loads(running) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    assert not output.exists()
    output.mkdir()
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r4oc-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = pg.create_postgresql_engine(url)
    migration = runtime = receiver_engine = None
    records = {"owners": []}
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
            pg._run_alembic(connection, "upgrade", "r1lm0018")
        runtime = pg._build_role_specific_runtime(url, roles)
        with admin.connect() as connection:
            assert catalog_fingerprint(password_catalog_snapshot(connection)) == (
                TRANSITION_CATALOG_SHA256
            )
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
            policy = connection.execute(
                text("SELECT row_to_json(p) FROM gmi.password_security_policy p")
            ).scalar_one()
            assert policy["active"] is True
        gates.append("r1lm0018_with_synthetic_active_R5")
        receiver_name = "gmi_r4oc_receiver_" + suffix
        receiver_password = "synthetic-r4oc-receiver-" + suffix
        with admin.begin() as connection:
            connection.exec_driver_sql(
                f"CREATE ROLE {receiver_name} LOGIN NOSUPERUSER NOCREATEDB "
                f"NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD '{receiver_password}'"
            )
            connection.exec_driver_sql(
                f"GRANT gmi_password_receiver_runtime TO {receiver_name} "
                "WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
            )
        receiver_url = url.set(username=receiver_name, password=receiver_password)
        receiver_engine = pg.create_postgresql_engine(receiver_url)
        configure(runtime, None)
        for seed, action in ((11, "closed"), (12, "old_schema")):
            run_exercise(
                admin, runtime, url, roles, receiver_url, output, seed, action, records
            )
            gates.append("r1lm0018_" + action + "_zero_critic_work_active_R5")
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r4oc0019")
        with admin.connect() as connection:
            assert (
                connection.execute(
                    text("SELECT row_to_json(p) FROM gmi.password_security_policy p")
                ).scalar_one()
                == policy
            )
            assert (
                connection.scalar(
                    text("SELECT version_num FROM public.gmi_alembic_version")
                )
                == "r4oc0019"
            )
            # Same bounded catalog shape; new CHECK contents are observed here.
            catalog = password_catalog_snapshot(connection, revision="r1lm0018")
            checks = [list(row) for row in connection.execute(text(REPORT_CHECK_SQL))]
        hashes = {
            "password_catalog_sha256": catalog_fingerprint(catalog),
            "report_checks_sha256": hashlib.sha256(
                json.dumps(
                    checks,
                    separators=(",", ":"),
                    ensure_ascii=True,
                ).encode("utf-8")
            ).hexdigest(),
        }
        gates.append("additive_r4oc0019_preserves_active_R5_policy")
        for seed, action in enumerate(
            (
                "closed",
                "missing_key",
                "root_child",
                "partial",
                "isolation",
                "source_revoke",
                "source_rotation",
                "model_rotation",
                "source_deadline",
                "model_deadline",
                "initial_root",
                "missing_type",
                "model_unknown",
            ),
            start=21,
        ):
            run_exercise(
                admin, runtime, url, roles, receiver_url, output, seed, action, records
            )
            gates.append("r4oc0019_" + action + "_actual_BFF_PG")
            print(gates[-1] + ": PASS", flush=True)
        gates.extend(verify_export(admin, url, suffix, output))
        for name in ("root", "child", "partial", "missing_type"):
            rid = records[name]
            (output / (name + "_run.json")).write_text(
                json.dumps(records[rid + ":run"], ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            (output / (name + "_detail.json")).write_text(
                json.dumps(records[rid], ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        (output / "catalog.json").write_text(
            json.dumps(catalog, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        (output / "evidence.json").write_text(
            json.dumps(
                {
                    "gates": gates,
                    "observed_hashes": hashes,
                    "real_source_calls": 0,
                    "real_model_calls": 0,
                    "production_sql": 0,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(json.dumps({"gates": gates, "observed_hashes": hashes}), flush=True)
    except BaseException as error:
        cause = error
        chain = []
        while cause is not None:
            chain.append((type(cause).__name__, str(cause)[:400]))
            cause = cause.__context__
        print(json.dumps({"synthetic_failure_chain": chain}), flush=True)
        (output / "failure.json").write_text(
            json.dumps(
                {
                    "passed_before_failure": gates,
                    "failure_type": type(error).__name__,
                }
            )
            + "\n",
            encoding="utf-8",
        )
        raise
    finally:
        if receiver_engine is not None:
            receiver_engine.dispose()
        if runtime is not None:
            runtime.dispose()
        if migration is not None:
            migration.dispose()
        admin.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    verify(args.container, args.output)
