"""Restricted SC52-to-SC53 capture and rollback, without live sources or models."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql import create_postgresql_engine
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.event_semantic_catalog import (
    CONTRACT,
    REVISION,
    admit_event_semantic_catalog,
)
from game_market_intel.storage.postgresql.event_semantic_publication import TRANSFORMS
from game_market_intel.storage.postgresql.event_semantic_upgrade import install
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.strategic_wait_catalog import (
    REVISION as PREDECESSOR,
)
from game_market_intel.storage.postgresql.strategic_wait_catalog import (
    admit_strategic_wait_catalog,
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


def verify(
    resources,
    output,
    *,
    capture,
    constraint_change=None,
    added_functions=None,
    policy_change=None,
):
    added_functions = {} if added_functions is None else added_functions
    admin, _runtime, url, roles, *_rest = resources
    migration = create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )

    def predecessor(_resources, _output):
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", PREDECESSOR)
            admit_strategic_wait_catalog(connection)

    try:
        prepare(resources, output / "foundation", schema_preparation=predecessor)
        rows = snapshot_data(admin)
        with admin.connect() as connection:
            functions = catalog(connection)
            full = web_wait_snapshot(connection)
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
                    raise AssertionError("Active work admitted for migration.")
            finally:
                transaction.rollback()
            admit_strategic_wait_catalog(connection)
        assert snapshot_data(admin) == rows
        with migration.connect() as connection:
            transaction = connection.begin()
            try:
                install(connection)
                observed = catalog(connection)
                current = web_wait_snapshot(connection)
                compact = web_wait_snapshot(connection, compact=True)
                verify_parity(connection, current, compact)
                assert observed.keys() == functions.keys() | added_functions.keys()
                assert not functions.keys() & added_functions.keys()
                for key, expected in added_functions.items():
                    assert {
                        field: value
                        for field, value in observed[key].items()
                        if field != "definition"
                    } == expected, key
                changed = {
                    key
                    for key in functions
                    if functions[key]["definition"] != observed[key]["definition"]
                }
                assert changed == {
                    *TRANSFORMS,
                    *PASSWORD_HELPERS,
                    "security_contract_version()",
                }
                for key in functions:
                    assert {
                        field: value
                        for field, value in functions[key].items()
                        if field != "definition"
                    } == {
                        field: value
                        for field, value in observed[key].items()
                        if field != "definition"
                    }, key
                for key in ("relations", "schema", "extra_types", "triggers"):
                    assert current[key] == full[key], key
                for key in ("tables", "columns", "indexes"):
                    assert current["catalog"][key] == full["catalog"][key], key
                if policy_change is None:
                    assert current["catalog"]["policies"] == full["catalog"]["policies"]
                else:
                    policy_change(
                        full["catalog"]["policies"], current["catalog"]["policies"]
                    )
                expected_constraints = full["catalog"]["constraints"]
                if constraint_change is not None:
                    table, name, before, after = constraint_change
                    selected = [
                        row
                        for row in expected_constraints
                        if (row["name"], row["conname"]) == (table, name)
                    ]
                    assert len(selected) == 1 and selected[0]["definition"] == before
                    expected_constraints = [
                        {**row, "definition": after} if row == selected[0] else row
                        for row in expected_constraints
                    ]
                assert current["catalog"]["constraints"] == expected_constraints
                assert (
                    connection.scalar(
                        text(
                            "SELECT p.prosrc FROM pg_catalog.pg_proc p "
                            "JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace "
                            "WHERE n.nspname='gmi' "
                            "AND p.proname='security_contract_version' "
                            "AND p.pronargs=0"
                        )
                    ).strip()
                    == f"SELECT '{CONTRACT}'::text"
                )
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
                    admit_event_semantic_catalog(connection)
                save(output, "candidate-functions.json", observed)
                save(output, "candidate-full.json", current)
                save(output, "candidate-compact.json", compact)
            finally:
                transaction.rollback()
            admit_strategic_wait_catalog(connection)
        with admin.connect() as connection:
            assert catalog(connection) == functions
            assert web_wait_snapshot(connection) == full
        assert snapshot_data(admin) == rows
        if not capture:
            with migration.connect() as connection:
                pg._run_alembic(connection, "upgrade", REVISION)
                admit_event_semantic_catalog(connection)
                assert (
                    connection.scalar(
                        text("SELECT version_num FROM public.gmi_alembic_version")
                    )
                    == REVISION
                )
            with admin.connect() as connection:
                assert web_wait_snapshot(connection) == current
            assert snapshot_data(admin) == rows
            from tools.verification.event_consumer_cases import verify as consumers

            save(output, "consumer-cases.json", consumers(resources, contract=CONTRACT))
        result = dict(
            mode="capture-only" if capture else "frozen-alembic",
            full=catalog_fingerprint(current),
            compact=catalog_fingerprint(compact),
            changed_functions=sorted(changed),
            added_functions=sorted(added_functions),
            active_migration_refused=True,
            rollback_exact=True,
            raw_compact_parity=True,
            acl_and_data_unchanged=True,
            live_calls=0,
            production_changes=0,
            committed_migration="not tested"
            if capture
            else "independent readback passed",
            runtime_semantics="separate workflow proof required",
            exact_constraint_change=constraint_change,
        )
        save(output, "result.json", result)
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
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
            "tools.verification.event_semantic_install_postgresql",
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
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output, capture=args.capture)


if __name__ == "__main__":
    main()
