"""Run the device-login candidate on an isolated, labelled PostgreSQL 18.7 fixture."""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from uuid import UUID

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.storage.postgresql import device_session_catalog as sc67
from game_market_intel.storage.postgresql import event_source_isolation_catalog as sc66
from game_market_intel.storage.postgresql.device_session_issuance import (
    DEADLINE_SIGNATURE,
)
from game_market_intel.storage.postgresql.device_session_upgrade import install
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.device_session_cases import verify
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.product_jobs_pg import function_inventory
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]


def _install(resources, _output):
    _, runtime, url, roles, _, checker, _ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", sc66.REVISION)
            sc66.admit_event_source_isolation_catalog(connection)
            before = function_inventory(connection)
            connection.rollback()
            with connection.begin() as trial:
                install(connection)
                sc67.admit_device_session_catalog(connection)
                after = function_inventory(connection)
                assert after.keys() - before.keys() == {DEADLINE_SIGNATURE}
                changed = {name for name in before if before[name][0] != after[name][0]}
                assert {name.split("(", 1)[0] for name in changed} == {
                    "password_session_insert",
                    "password_session_record",
                    "password_session_basis_guard",
                    "password_saved_read_basis",
                    "password_session_probe_basis",
                    "password_session_update",
                    "research_session_state",
                    "touch_current_application_session",
                    "rotate_application_session",
                    "administration_guard",
                    "begin_administration_challenge",
                    "complete_administration_challenge",
                    "read_administration_access",
                    "request_administration_recovery",
                    "adopt_password_revalidation",
                    "expand_password_revalidation",
                    "adopt_password_absence",
                    "transition_research_session_policy",
                    "security_contract_version",
                }
                assert len(changed) == 19
                assert all(after[name][1:] == row[1:] for name, row in before.items())
                trial.rollback()
            assert function_inventory(connection) == before
            sc66.admit_event_source_isolation_catalog(connection)
            connection.rollback()
            pg._run_alembic(connection, "upgrade", sc67.REVISION)
        with checker.connect() as connection:
            sc67.admit_device_session_catalog(connection)
            assert catalog_fingerprint(sc67.snapshot(connection)) == sc67.FULL_SHA256
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("auth", runtime.auth_engine),
            ("pre_auth", runtime.pre_auth_engine),
        ):
            assert admit_application_database(engine, category) == sc67.CONTRACT
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--namespace-task", type=UUID)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        command = [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "tools.verification.device_session_postgresql",
            "--container",
            args.container,
            "--output",
            str(args.output),
            "--child",
        ]
        if args.namespace_task is not None:
            command.extend(["--namespace-task", str(args.namespace_task)])
        result = subprocess.run(
            command,
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=300,
            check=False,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert args.output.is_absolute() and not args.output.exists()
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        with database(
            args.container, namespace_task=args.namespace_task, server_version=180007
        ) as resources:
            prepare(resources, args.output, schema_preparation=_install)
            verify(resources)
    print("Isolated login lifecycle checks passed.", flush=True)


if __name__ == "__main__":
    main()
