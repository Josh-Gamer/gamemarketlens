"""Isolated durable-source queue preparation; not SC23 adoption or HTTP acceptance."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql import source_permit_bindings as permits
from game_market_intel.storage.postgresql import source_schedule_binding as binding
from game_market_intel.storage.postgresql import source_schedule_schema as schema
from game_market_intel.storage.postgresql import source_unknown_scope as unknowns
from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    admit_queue_budget_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.source_schedule_cases import verify as cases

BACKEND = Path(__file__).resolve().parents[2]
FUNCTION_BODY = text(
    "SELECT pg_get_functiondef(p.oid) FROM pg_proc p "
    "JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='gmi' "
    "AND p.proname||'('||replace(oidvectortypes(p.proargtypes),', ', ',')||')'=:s"
)


def install_bound(connection):
    definitions = []
    for signature, transform in (
        (permits.DISCOVERY_SIGNATURE, permits.discovery_body),
        (permits.JOINT_SIGNATURE, permits.joint_body),
    ):
        body = connection.scalar(FUNCTION_BODY, {"s": signature})
        assert isinstance(body, str)
        definitions.append(transform(body))
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    for body in (binding.PARENT, binding.DISPATCH, binding.BOUND_COMMAND, *definitions):
        connection.execute(text(body))
    for signature in (binding.PARENT_SIGNATURE, binding.DISPATCH_SIGNATURE):
        connection.execute(text(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"))
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"))


def install_scoped(connection):
    definitions = []
    for signature, transform in (
        (permits.DISCOVERY_SIGNATURE, unknowns.discovery_body),
        (unknowns.JOINT_SIGNATURE, unknowns.joint_body),
    ):
        body = connection.scalar(FUNCTION_BODY, {"s": signature})
        assert isinstance(body, str)
        definitions.append(transform(body))
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    for body in (unknowns.HELPER, *definitions):
        connection.execute(text(body))
    connection.execute(
        text(f"REVOKE ALL ON FUNCTION gmi.{unknowns.SIGNATURE} FROM PUBLIC")
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"))


def install(connection):
    """Install queue storage and the unbound command for its isolated cases."""
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.DDL))
    for statement in schema.security_statements():
        connection.execute(text(statement))
    connection.execute(text("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(text(schema.COMMAND))
    connection.execute(
        text(f"REVOKE ALL ON FUNCTION gmi.{schema.SIGNATURE} FROM PUBLIC")
    )
    connection.execute(
        text(
            f"GRANT EXECUTE ON FUNCTION gmi.{schema.SIGNATURE} "
            "TO gmi_authenticated_runtime"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"))


def verify(resources, output):
    proofs, _ = bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r4qw0053")
        with migration.connect() as connection:
            admit_queue_budget_catalog(connection)
        before = snapshot_data(admin)
        with migration.connect() as connection:
            transaction = connection.begin()
            install(connection)
            transaction.rollback()
        assert snapshot_data(admin) == before
        with migration.connect() as connection:
            admit_queue_budget_catalog(connection)
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM pg_class c JOIN pg_namespace n "
                        "ON n.oid=c.relnamespace "
                        "WHERE n.nspname='gmi' AND c.relname='source_turns'"
                    )
                )
                == 0
            )
        with migration.begin() as connection:
            install(connection)
        passed = cases(resources, proofs)
        after = snapshot_data(admin)
        assert {
            key: value for key, value in after.items() if key not in schema.TABLES
        } == before
        originals = {}
        with migration.connect() as connection:
            for signature in (
                schema.SIGNATURE,
                permits.DISCOVERY_SIGNATURE,
                permits.JOINT_SIGNATURE,
            ):
                originals[signature] = connection.scalar(
                    FUNCTION_BODY, {"s": signature}
                )
            connection.rollback()
            transaction = connection.begin()
            install_bound(connection)
            transaction.rollback()
            for signature, body in originals.items():
                assert connection.scalar(FUNCTION_BODY, {"s": signature}) == body
        assert snapshot_data(admin) == after
        with migration.begin() as connection:
            install_bound(connection)
        from tools.verification.source_binding_cases import verify as binding_cases

        bound_cases = binding_cases(resources, proofs)
        from tools.verification.source_runtime_cases import verify as runtime_cases

        async_cases = runtime_cases(resources, proofs)
        scoped_before = snapshot_data(admin)
        with migration.connect() as connection:
            originals = {
                signature: connection.scalar(FUNCTION_BODY, {"s": signature})
                for signature in (
                    permits.DISCOVERY_SIGNATURE,
                    unknowns.JOINT_SIGNATURE,
                )
            }
            connection.rollback()
            transaction = connection.begin()
            install_scoped(connection)
            transaction.rollback()
            for signature, body in originals.items():
                assert connection.scalar(FUNCTION_BODY, {"s": signature}) == body
        assert snapshot_data(admin) == scoped_before
        with migration.begin() as connection:
            install_scoped(connection)
        from tools.verification.source_unknown_cases import verify as unknown_cases

        scoped_cases = unknown_cases(resources, proofs)
        result = {
            "scope": "queue/discovery; SC23 reports verified separately",
            "runtime_cases": async_cases,
            "unknown_cases": scoped_cases,
            "unknown_install_rollback": True,
            "cases": passed,
            "binding_cases": bound_cases,
            "binding_install_rollback": True,
            "schema_install_rollback": True,
            "predecessor_data_unchanged": True,
            "production_sql": 0,
            "provider_http": 0,
        }
        (output / "source-queue.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.source_schedule_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(resources, args.output)


if __name__ == "__main__":
    main()
