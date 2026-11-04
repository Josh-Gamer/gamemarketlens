"""Restricted SC48-to-SC49 install, exact rollback and catalog capture; offline."""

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
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuing_web_allowance_catalog import (
    REVISION as PREDECESSOR,
)
from game_market_intel.storage.postgresql.continuing_web_allowance_catalog import (
    admit_continuing_web_catalog,
)
from game_market_intel.storage.postgresql.event_product_catalog import event_snapshot
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    CONTRACT,
    REVISION,
    admit_web_wait_catalog,
    web_wait_snapshot,
)
from game_market_intel.storage.postgresql.official_web_wait_definitions import (
    FUNCTIONS,
    RUNTIME_SIGNATURES,
    TRANSFORMS,
)
from game_market_intel.storage.postgresql.official_web_wait_schema import TABLES
from game_market_intel.storage.postgresql.official_web_wait_upgrade import install
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.commercial_catalog_equivalence import verify as parity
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
    rows = cast(Callable[[Any], dict[str, Any]], snapshot_data)

    def predecessor(_resources: object, _output: object) -> None:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", PREDECESSOR)
            admit_continuing_web_catalog(connection)

    try:
        cast(Callable[..., Any], prepare)(
            resources, output / "foundation", schema_preparation=predecessor
        )
        before_rows = rows(admin)
        with admin.connect() as connection:
            before_functions = catalog(connection)
            before_full = event_snapshot(connection)
            before_roles = connection.exec_driver_sql(
                "SELECT rolname,rolcanlogin,rolsuper,rolbypassrls "
                "FROM pg_roles ORDER BY 1"
            ).all()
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
            admit_continuing_web_catalog(connection)
        assert rows(admin) == before_rows
        with migration.connect() as connection:
            transaction = connection.begin()
            try:
                install(connection)
                full = web_wait_snapshot(connection)
                compact = web_wait_snapshot(connection, compact=True)
                cast(Callable[..., Any], parity)(connection, full, compact)
                functions = catalog(connection)
                added = set(functions) - set(before_functions)
                assert added == {signature for signature, _ in FUNCTIONS}
                assert set(before_functions) <= set(functions)
                changed = {
                    name
                    for name in before_functions
                    if functions[name]["definition"]
                    != before_functions[name]["definition"]
                }
                assert changed == {
                    *TRANSFORMS,
                    *PASSWORD_HELPERS,
                    "security_contract_version()",
                }
                for name, original in before_functions.items():
                    assert {
                        k: v for k, v in functions[name].items() if k != "definition"
                    } == {k: v for k, v in original.items() if k != "definition"}, name
                connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
                for name in added:
                    found = functions[name]
                    assert found["owner"] == "gmi_auth_function_owner", name
                    assert found["runtime"] is (name in RUNTIME_SIGNATURES), name
                    assert found["operator"] is False, name
                    assert (
                        connection.scalar(
                            text(
                                "SELECT count(*) FROM pg_proc p, LATERAL "
                                "aclexplode(coalesce(p.proacl,"
                                "acldefault('f',p.proowner))) a "
                                "WHERE p.oid=to_regprocedure(:n) AND a.grantee=0"
                            ),
                            {"n": "gmi." + name},
                        )
                        == 0
                    ), name
                for table in TABLES:
                    for role in (
                        "gmi_authenticated_runtime",
                        "gmi_operator_runtime",
                        "gmi_auth_runtime",
                        "gmi_preauth_runtime",
                    ):
                        assert (
                            connection.scalar(
                                text(
                                    "SELECT has_table_privilege(:r,:t,"
                                    "'SELECT,INSERT,UPDATE,DELETE')"
                                ),
                                {"r": role, "t": "gmi." + table},
                            )
                            is False
                        ), (role, table)
                    assert connection.execute(
                        text(
                            "SELECT relrowsecurity,relforcerowsecurity FROM pg_class "
                            "WHERE oid=to_regclass(:t)"
                        ),
                        {"t": "gmi." + table},
                    ).one() == (True, True)
                assert (
                    connection.exec_driver_sql(
                        "SELECT rolname,rolcanlogin,rolsuper,rolbypassrls "
                        "FROM pg_roles ORDER BY 1"
                    ).all()
                    == before_roles
                )
                assert full["schema"] == before_full["schema"]
                assert full["extra_types"] == before_full["extra_types"]
                assert len(full["triggers"]) == len(before_full["triggers"]) + 2
                assert all(row in full["triggers"] for row in before_full["triggers"])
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
                    admit_web_wait_catalog(connection)
            finally:
                transaction.rollback()
            admit_continuing_web_catalog(connection)
        with admin.connect() as connection:
            assert catalog(connection) == before_functions
            assert event_snapshot(connection) == before_full
        assert rows(admin) == before_rows
        hashes = {
            "full": catalog_fingerprint(full),
            "compact": catalog_fingerprint(compact),
            "counts": compact["catalog"]["counts"],
            "relations": len(full["relations"]),
            "triggers": len(full["triggers"]),
            "function_names": len({name.split("(")[0] for name in functions}),
            "added_functions": sorted(added),
            "changed_functions": sorted(changed),
        }
        save(output, "candidate-hashes.json", hashes)
        if not capture:
            with migration.connect() as connection:
                pg._run_alembic(connection, "upgrade", REVISION)
                admit_web_wait_catalog(connection)
                assert (
                    connection.scalar(
                        text("SELECT version_num FROM public.gmi_alembic_version")
                    )
                    == REVISION
                )
            with admin.connect() as connection:
                assert web_wait_snapshot(connection) == full
            after_rows = rows(admin)
            assert all(after_rows[name] == value for name, value in before_rows.items())
            assert set(after_rows) - set(before_rows) == set(TABLES)
            assert all(after_rows[name] == [] for name in TABLES)
        save(
            output,
            "result.json",
            {
                "mode": "capture-only" if capture else "frozen-alembic",
                "restricted_migration_login": True,
                "rollback_exact": True,
                "active_migration_refused": True,
                "raw_compact_parity": True,
                "existing_function_acl_unchanged": True,
                "existing_data_unchanged": True,
                "new_runtime_functions": len(RUNTIME_SIGNATURES),
                "no_new_login_or_direct_runtime_table_grants": True,
                "workflow_recovery": "NOT RUN by this catalog verifier",
                "live_calls": 0,
                "production_changes": 0,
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
