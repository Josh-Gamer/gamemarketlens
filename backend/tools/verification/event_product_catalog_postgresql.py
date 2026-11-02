"""SC47 candidate catalog capture and exact Alembic validation; offline only."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, cast

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql import create_postgresql_engine
from game_market_intel.storage.postgresql.commercial_product_catalog import (
    REVISION as PREDECESSOR,
)
from game_market_intel.storage.postgresql.commercial_product_catalog import (
    admit_commercial_catalog,
)
from game_market_intel.storage.postgresql.event_product_catalog import (
    CONTRACT,
    REVISION,
    admit_event_catalog,
    event_snapshot,
)
from game_market_intel.storage.postgresql.event_product_upgrade import install
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.commercial_catalog_equivalence import verify as verify_parity
from tools.verification.event_product_install_postgresql import catalog, save
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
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
            admit_commercial_catalog(connection)

    try:
        cast(Callable[..., Any], prepare)(
            resources, output / "foundation", schema_preparation=predecessor
        )
        before_rows = read_rows(admin)
        with admin.connect() as connection:
            before_functions = catalog(connection)
        save(output, "predecessor-catalog.json", before_functions)
        if not capture:
            with migration.connect() as connection:
                transaction = connection.begin()
                try:
                    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                    connection.exec_driver_sql(
                        "UPDATE gmi.research_cost_control SET enabled=true "
                        "WHERE singleton=1"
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
                admit_commercial_catalog(connection)
            with migration.connect() as connection:
                transaction = connection.begin()
                try:
                    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
                    connection.exec_driver_sql(
                        "CREATE TABLE gmi.unexpected_predecessor(value integer)"
                    )
                    try:
                        install(connection)
                    except ValueError as error:
                        assert str(error) == (
                            "Commercial catalog envelope is incomplete or oversized."
                        )
                    else:
                        raise AssertionError("Drifted predecessor admitted.")
                finally:
                    transaction.rollback()
                admit_commercial_catalog(connection)
            assert read_rows(admin) == before_rows
        with migration.connect() as connection:
            transaction = connection.begin()
            try:
                install(connection)
                from tools.verification.event_payload_boundary import verify as bounds

                connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                save(output, "payload-boundaries.json", bounds(connection))
                from tools.verification.event_capacity_policy_cases import (
                    verify as news_capacity,
                )

                save(output, "news-capacity-policy.json", news_capacity(connection))
                from tools.verification.event_excerpt_character_cases import (
                    verify as excerpt_characters,
                )

                save(output, "excerpt-characters.json", excerpt_characters(connection))
                connection.exec_driver_sql("RESET ROLE")
                full = event_snapshot(connection)
                compact = event_snapshot(connection, compact=True)
                cast(Callable[..., Any], verify_parity)(connection, full, compact)
                save(output, "candidate-full.json", full)
                save(output, "candidate-compact.json", compact)
                functions = catalog(connection)
                save(output, "candidate-functions.json", functions)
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
                if not capture:
                    admit_event_catalog(connection)
            finally:
                transaction.rollback()
            admit_commercial_catalog(connection)
        with admin.connect() as connection:
            assert catalog(connection) == before_functions
        assert read_rows(admin) == before_rows
        hashes = {
            "full": catalog_fingerprint(full),
            "compact": catalog_fingerprint(compact),
            "counts": compact["catalog"]["counts"],
            "relations": len(full["relations"]),
            "functions": len(functions),
            "function_names": len({s.split("(")[0] for s in functions}),
            "triggers": len(full["triggers"]),
        }
        save(output, "candidate-hashes.json", hashes)
        if capture:
            save(
                output,
                "result.json",
                {
                    "mode": "capture-only",
                    "rollback_exact": True,
                    "raw_compact_parity": True,
                    "production_changes": 0,
                    "live_calls": 0,
                    "whole_worker": False,
                },
            )
            print(json.dumps(hashes), flush=True)
            return
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", REVISION)
            admit_event_catalog(connection)
            assert (
                connection.scalar(
                    text("SELECT version_num FROM public.gmi_alembic_version")
                )
                == REVISION
            )
        with admin.connect() as connection:
            assert event_snapshot(connection) == full
        after_rows = read_rows(admin)
        for name, rows in before_rows.items():
            expected_rows = (
                [{**row, "assessed_units": 0} for row in rows]
                if name in {"research_cost_control", "research_cost_owners"}
                else rows
            )
            # Compare complete old rows plus only the approved zero-valued column.
            actual_values = sorted(
                json.dumps(row, sort_keys=True) for row in after_rows[name]
            )
            expected_values = sorted(
                json.dumps(row, sort_keys=True) for row in expected_rows
            )
            assert actual_values == expected_values, name
        assert all(
            not after_rows[name] for name in after_rows.keys() - before_rows.keys()
        )
        mutations = {
            "acl": "GRANT SELECT ON gmi.official_web_collection_records "
            "TO gmi_authenticated_runtime",
            "rls": "ALTER TABLE gmi.official_web_collection_records "
            "NO FORCE ROW LEVEL SECURITY",
            "extra-table": "CREATE TABLE gmi.unexpected_event_table(value integer)",
        }
        # A source-body mutation is deliberate; comments on objects are not hashed.
        with admin.connect() as connection:
            source = connection.scalar(
                text(
                    "SELECT pg_get_functiondef("
                    "'gmi.security_contract_version()'::regprocedure)"
                )
            )
        assert isinstance(source, str) and source.count("SELECT '") == 1
        mutations["function"] = source.replace("SELECT '", "SELECT /* drift */ '")
        refused = []
        for label, statement in mutations.items():
            with admin.connect() as connection:
                transaction = connection.begin()
                try:
                    connection.exec_driver_sql(statement)
                    try:
                        admit_event_catalog(connection)
                    except ValueError:
                        refused.append(label)
                    else:
                        raise AssertionError("Drift admitted: " + label)
                finally:
                    transaction.rollback()
                admit_event_catalog(connection)
        with admin.connect() as connection:
            assert event_snapshot(connection) == full
        assert read_rows(admin) == after_rows
        from tools.verification.event_consumer_cases import verify as consumers

        admitted_consumers = consumers(resources)
        from tools.verification.event_allowance_operator_cases import (
            verify as operator_allowance,
        )

        allowance_cases = operator_allowance(resources)
        receipt = {
            "mode": "frozen-alembic",
            "revision": REVISION,
            "restricted_migration_login": True,
            "rollback_exact": True,
            "committed_readback_exact": True,
            "prior_data_unchanged": True,
            "raw_compact_parity": True,
            "refused_active_and_drifted_predecessor": True,
            "rejected_drift": refused,
            "consumer_admissions": admitted_consumers,
            "operator_allowance": allowance_cases,
            "live_calls": 0,
            "production_changes": 0,
            "whole_worker": False,
            **hashes,
        }
        save(output, "result.json", receipt)
        print(json.dumps(receipt), flush=True)
    finally:
        migration.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    assert_canonical_offline_child_environment(os.environ, root)
    args.output.mkdir(exist_ok=False)
    fixture = cast(Callable[..., AbstractContextManager[tuple[Any, ...]]], database)
    with installed_offline_cli_guards(), fixture(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output, capture=args.capture)


if __name__ == "__main__":
    main()
