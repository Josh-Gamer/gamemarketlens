"""Restricted SC51-to-SC52 capture/readback; no production or supplier IO."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, cast

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql import create_postgresql_engine
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.news_recovery_catalog import (
    REVISION as PREDECESSOR,
)
from game_market_intel.storage.postgresql.news_recovery_catalog import (
    admit_news_recovery_catalog,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.strategic_wait_catalog import (
    CONTRACT,
    REVISION,
    admit_strategic_wait_catalog,
)
from game_market_intel.storage.postgresql.strategic_wait_execution import (
    TRANSFORMS,
)
from game_market_intel.storage.postgresql.strategic_wait_upgrade import (
    install,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.commercial_catalog_equivalence import verify as verify_parity
from tools.verification.event_product_install_postgresql import catalog, save
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database


def verify(resources: tuple[Any, ...], output: Path, *, capture: bool) -> None:
    admin, _runtime, url, roles, *_rest = resources
    migration = create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    read_rows = cast(Callable[[Any], dict[str, Any]], snapshot_data)

    def predecessor(_resources: object, _output: object) -> None:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", PREDECESSOR)
            admit_news_recovery_catalog(connection)

    try:
        cast(Callable[..., Any], prepare)(
            resources, output / "foundation", schema_preparation=predecessor
        )
        before_rows = read_rows(admin)
        with admin.connect() as connection:
            before_functions = catalog(connection)
            before_full = web_wait_snapshot(connection)
        save(output, "predecessor-functions.json", before_functions)
        with migration.connect() as connection:
            transaction = connection.begin()
            try:
                connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                connection.exec_driver_sql(
                    "UPDATE gmi.research_cost_control "
                    "SET enabled=true WHERE singleton=1"
                )
                try:
                    install(connection)
                except DBAPIError as error:
                    assert getattr(error.orig, "sqlstate", None) == "P0001"
                    assert "Close and drain" in str(error.orig)
                else:
                    raise AssertionError("Active research admitted for migration.")
            finally:
                transaction.rollback()
            admit_news_recovery_catalog(connection)
        assert read_rows(admin) == before_rows
        with migration.connect() as connection:
            transaction = connection.begin()
            try:
                install(connection)
                full = web_wait_snapshot(connection)
                compact = web_wait_snapshot(connection, compact=True)
                cast(Callable[..., Any], verify_parity)(connection, full, compact)
                functions = catalog(connection)
                assert functions.keys() == before_functions.keys()
                changed = {
                    name
                    for name in functions
                    if functions[name]["definition"]
                    != before_functions[name]["definition"]
                }
                assert changed == {
                    *TRANSFORMS,
                    *PASSWORD_HELPERS,
                    "security_contract_version()",
                }
                for name, definition in functions.items():
                    assert {
                        k: v for k, v in definition.items() if k != "definition"
                    } == {
                        k: v
                        for k, v in before_functions[name].items()
                        if k != "definition"
                    }, name
                for name in ("relations", "schema", "extra_types", "triggers"):
                    assert full[name] == before_full[name], name
                for name in ("tables", "columns", "constraints", "indexes", "policies"):
                    assert full["catalog"][name] == before_full["catalog"][name], name
                connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                assert (
                    connection.scalar(text("SELECT gmi.security_contract_version()"))
                    == CONTRACT
                )
                connection.exec_driver_sql("RESET ROLE")
                assert (
                    connection.scalar(
                        text(
                            "SELECT has_schema_privilege("
                            "'gmi_auth_function_owner','gmi','CREATE')"
                        )
                    )
                    is False
                )
                save(output, "candidate-full.json", full)
                save(output, "candidate-compact.json", compact)
                save(output, "candidate-functions.json", functions)
                if not capture:
                    admit_strategic_wait_catalog(connection)
                    from tools.verification.strategic_wait_value_cases import (
                        verify as verify_values,
                    )

                    save(output, "value-cases.json", verify_values(connection))
            finally:
                transaction.rollback()
            admit_news_recovery_catalog(connection)
        with admin.connect() as connection:
            assert catalog(connection) == before_functions
            assert web_wait_snapshot(connection) == before_full
        assert read_rows(admin) == before_rows
        hashes = {
            "full": catalog_fingerprint(full),
            "compact": catalog_fingerprint(compact),
            "counts": compact["catalog"]["counts"],
            "changed_functions": sorted(changed),
        }
        save(output, "candidate-hashes.json", hashes)
        if capture:
            save(
                output,
                "result.json",
                {
                    "mode": "capture-only",
                    "rollback_exact": True,
                    "active_migration_refused": True,
                    "raw_compact_parity": True,
                    "acl_and_data_unchanged": True,
                    "live_calls": 0,
                    "production_changes": 0,
                },
            )
            print(json.dumps(hashes), flush=True)
            return
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", REVISION)
            admit_strategic_wait_catalog(connection)
            assert (
                connection.scalar(
                    text("SELECT version_num FROM public.gmi_alembic_version")
                )
                == REVISION
            )
        with admin.connect() as connection:
            assert web_wait_snapshot(connection) == full
        assert read_rows(admin) == before_rows
        from tools.verification.event_consumer_cases import verify as consumers

        consumer_cases = consumers(resources, contract=CONTRACT)
        save(output, "consumer-cases.json", consumer_cases)
        save(
            output,
            "result.json",
            {
                "mode": "frozen-alembic",
                "revision": REVISION,
                "restricted_migration_login": True,
                "committed_readback_exact": True,
                "rollback_exact": True,
                "acl_and_data_unchanged": True,
                "raw_compact_parity": True,
                "live_calls": 0,
                "production_changes": 0,
                "runtime_acceptance": (
                    "separate strategic waiting workflow proof required"
                ),
                **hashes,
            },
        )
        print(json.dumps(hashes), flush=True)
    finally:
        migration.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if not args.child:
        command = [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "tools.verification.strategic_wait_install_postgresql",
            "--container",
            args.container,
            "--output",
            str(args.output),
            "--child",
        ]
        if args.capture:
            command.append("--capture")
        result = subprocess.run(
            command, cwd=root, env=build_offline_child_environment(root), timeout=240
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, root)
    args.output.mkdir(exist_ok=False)
    fixture = cast(Callable[..., AbstractContextManager[tuple[Any, ...]]], database)
    with installed_offline_cli_guards(), fixture(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output, capture=args.capture)


if __name__ == "__main__":
    main()
