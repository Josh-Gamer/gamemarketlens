"""Real SC46 component installation/readback/rollback; no provider or production IO."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, cast

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import create_postgresql_engine
from game_market_intel.storage.postgresql import (
    event_product_definitions as definitions,
)
from game_market_intel.storage.postgresql.commercial_product_catalog import (
    REVISION,
    admit_commercial_catalog,
)
from game_market_intel.storage.postgresql.event_product_install import (
    FUNCTION_TRANSFORMS,
    install_components,
)
from game_market_intel.storage.postgresql.event_product_transforms import (
    function_source,
    installed_successor,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database


def save(output: Path, name: str, value: object) -> None:
    (output / name).write_text(
        json.dumps(value, indent=2, default=str) + "\n", encoding="utf-8"
    )


def catalog(connection: Connection) -> dict[str, dict[str, Any]]:
    rows = (
        connection.execute(
            text(
                "SELECT p.proname||'('||replace(oidvectortypes(p.proargtypes),"
                "', ',',')||')' AS signature,pg_get_functiondef(p.oid) AS definition,"
                "pg_get_userbyid(p.proowner) AS owner,p.proacl::text AS acl,"
                "p.prosecdef AS definer,p.proconfig AS configuration,"
                "has_function_privilege('gmi_authenticated_runtime',p.oid,"
                "'EXECUTE') AS runtime, "
                "has_function_privilege('gmi_operator_runtime',p.oid,"
                "'EXECUTE') AS operator "
                "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                "WHERE n.nspname='gmi' ORDER BY 1"
            )
        )
        .mappings()
        .all()
    )
    return {row["signature"]: dict(row) for row in rows}


def verify(resources: tuple[Any, ...], output: Path) -> None:
    admin, _runtime, url, roles, *_rest = resources
    migration = create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )

    def predecessor(_resources: object, _output: object) -> None:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", REVISION)
            admit_commercial_catalog(connection)

    try:
        cast(Callable[..., Any], prepare)(
            resources, output / "foundation", schema_preparation=predecessor
        )
        read_rows = cast(Callable[[Any], dict[str, Any]], snapshot_data)
        before = read_rows(admin)
        with admin.connect() as connection:
            original = catalog(connection)
        with admin.connect() as connection:
            original_table_acls = connection.execute(
                text(
                    "SELECT c.relname,c.relacl::text FROM pg_class c "
                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE n.nspname='gmi' AND c.relname IN "
                    "('research_cost_control','research_cost_owners') ORDER BY 1"
                )
            ).all()
        save(output, "predecessor-catalog.json", original)
        save(
            output,
            "predecessor-cost-table-acls.json",
            [list(row) for row in original_table_acls],
        )
        expected = {}
        for signature, transform in FUNCTION_TRANSFORMS.items():
            assert signature in original, signature
            try:
                expected[signature] = function_source(
                    installed_successor(original[signature]["definition"], transform)
                )
            except ValueError:
                save(output, "failed-transform.json", {"signature": signature})
                raise
        expected.update(
            {
                signature: function_source(definition)
                for signature, definition in definitions.FUNCTIONS
            }
        )
        save(output, "expected-sources.json", expected)
        with migration.connect() as connection:
            transaction = connection.begin()
            try:
                assert (
                    connection.scalar(
                        text("SELECT rolsuper FROM pg_roles WHERE rolname=session_user")
                    )
                    is False
                )
                install_components(connection)
                observed = catalog(connection)
                assert (
                    set(observed) - set(original) == dict(definitions.FUNCTIONS).keys()
                )
                for signature, row in original.items():
                    after = observed[signature]
                    assert all(
                        after[key] == row[key]
                        for key in (
                            "owner",
                            "acl",
                            "definer",
                            "configuration",
                            "runtime",
                            "operator",
                        )
                    ), signature
                    if signature not in FUNCTION_TRANSFORMS:
                        assert after == row, signature
                for signature, source in expected.items():
                    assert (
                        function_source(observed[signature]["definition"]) == source
                    ), signature
                for signature, _definition in definitions.FUNCTIONS:
                    row = observed[signature]
                    assert row["owner"] == "gmi_auth_function_owner", signature
                    assert row["runtime"] == (
                        signature in definitions.RUNTIME_SIGNATURES
                    ), signature
                    grantees = {
                        grant.split("=")[0]
                        for grant in row["acl"].strip("{}").split(",")
                    }
                    allowed = {"gmi_auth_function_owner"}
                    if signature in definitions.RUNTIME_SIGNATURES:
                        allowed.add("gmi_authenticated_runtime")
                    if signature in definitions.OPERATOR_SIGNATURES:
                        allowed.add("gmi_operator_runtime")
                    assert row["operator"] == (
                        signature in definitions.OPERATOR_SIGNATURES
                    ), signature
                    assert grantees == allowed, signature
                table_rows = connection.execute(
                    text(
                        "SELECT c.relname,c.relrowsecurity,c.relforcerowsecurity,"
                        "has_table_privilege('gmi_authenticated_runtime',c.oid,"
                        "'SELECT,INSERT,UPDATE,DELETE'),"
                        "has_table_privilege('gmi_operator_runtime',c.oid,"
                        "'SELECT,INSERT,UPDATE,DELETE') "
                        "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                        "WHERE n.nspname='gmi' AND c.relname=ANY(:names) ORDER BY 1"
                    ),
                    {"names": list(definitions.TABLES)},
                ).all()
                assert len(table_rows) == len(definitions.TABLES)
                assert all(
                    row[1] and row[2] and not row[3] and not row[4]
                    for row in table_rows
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
                assessed_permissions = connection.execute(
                    text(
                        "SELECT table_name,grantee,privilege_type FROM "
                        "information_schema.column_privileges "
                        "WHERE table_schema='gmi' AND column_name='assessed_units' "
                        "AND grantee IN ('gmi_operator_function_owner',"
                        "'gmi_operator_runtime','gmi_authenticated_runtime') "
                        "ORDER BY 1,2,3"
                    )
                ).all()
                # information_schema filters by the caller's enabled roles.
                # Read stored column ACLs independently of that visibility filter.
                column_acl = connection.execute(
                    text(
                        "SELECT c.relname,pg_get_userbyid(x.grantee),"
                        "x.privilege_type FROM pg_attribute a "
                        "JOIN pg_class c ON c.oid=a.attrelid "
                        "JOIN pg_namespace n ON n.oid=c.relnamespace "
                        "CROSS JOIN LATERAL aclexplode(a.attacl) x "
                        "WHERE n.nspname='gmi' AND a.attname='assessed_units' "
                        "AND pg_get_userbyid(x.grantee) IN "
                        "('gmi_operator_function_owner','gmi_operator_runtime',"
                        "'gmi_authenticated_runtime') ORDER BY 1,2,3"
                    )
                ).all()
                save(
                    output,
                    "assessed-column-isolation.json",
                    {
                        "visible_information_schema": [
                            list(row) for row in assessed_permissions
                        ],
                        "stored_acl": [list(row) for row in column_acl],
                        "view_definition": connection.scalar(
                            text(
                                "SELECT pg_get_viewdef("
                                "'information_schema.column_privileges'::regclass)"
                            )
                        ),
                    },
                )
                assert [tuple(row) for row in column_acl] == [
                    ("research_cost_control", "gmi_operator_function_owner", "SELECT"),
                    ("research_cost_owners", "gmi_operator_function_owner", "SELECT"),
                ]
                current_table_acls = connection.execute(
                    text(
                        "SELECT c.relname,c.relacl::text FROM pg_class c "
                        "JOIN pg_namespace n ON n.oid=c.relnamespace "
                        "WHERE n.nspname='gmi' AND c.relname IN "
                        "('research_cost_control','research_cost_owners') ORDER BY 1"
                    )
                ).all()
                assert current_table_acls == original_table_acls
                effective_rows = []
                for table in ("research_cost_control", "research_cost_owners"):
                    for role in (
                        "gmi_operator_runtime",
                        "gmi_authenticated_runtime",
                        "gmi_administration_runtime",
                    ):
                        for privilege in ("SELECT", "INSERT", "UPDATE", "REFERENCES"):
                            effective = connection.execute(
                                text(
                                    "SELECT has_column_privilege(:role,c.oid,"
                                    "a.attnum,:privilege) FROM pg_attribute a "
                                    "JOIN pg_class c ON c.oid=a.attrelid "
                                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                                    "WHERE n.nspname='gmi' AND c.relname=:table "
                                    "AND a.attname='assessed_units'"
                                ),
                                {"role": role, "table": table, "privilege": privilege},
                            ).scalar_one()
                            effective_rows.append([table, role, privilege, effective])
                save(output, "effective-assessed-permissions.json", effective_rows)
                # The existing CLI operator has table-wide SELECT since G18M.
                # No new table grant or web/runtime direct read is introduced.
                assert all(
                    effective
                    is (role == "gmi_operator_runtime" and privilege == "SELECT")
                    for _table, role, privilege, effective in effective_rows
                )
                assert (
                    connection.scalar(
                        text(
                            "SELECT has_schema_privilege("
                            "'gmi_operator_function_owner','gmi','CREATE')"
                        )
                    )
                    is False
                )
                save(output, "installed-catalog.json", observed)
                save(output, "table-isolation.json", [list(row) for row in table_rows])
            finally:
                transaction.rollback()
            admit_commercial_catalog(connection)
        with admin.connect() as connection:
            assert catalog(connection) == original
        assert read_rows(admin) == before
        receipt = {
            "predecessor": REVISION,
            "new_functions": len(definitions.FUNCTIONS),
            "replaced_functions": len(FUNCTION_TRANSFORMS),
            "new_runtime_interfaces": len(definitions.RUNTIME_SIGNATURES),
            "new_operator_interfaces": len(definitions.OPERATOR_SIGNATURES),
            "new_private_tables": len(definitions.TABLES),
            "restricted_migration_login": True,
            "exact_sources_and_inherited_attributes": True,
            "rollback_catalog_and_all_rows": True,
            "source_model_calls": 0,
            "production_changes": 0,
            "whole_worker": False,
            "source_hashes": {
                key: hashlib.sha256(value.encode()).hexdigest()
                for key, value in expected.items()
            },
        }
        save(output, "result.json", receipt)
        print(
            json.dumps(
                {key: value for key, value in receipt.items() if key != "source_hashes"}
            ),
            flush=True,
        )
    finally:
        migration.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    assert_canonical_offline_child_environment(os.environ, root)
    args.output.mkdir(exist_ok=False)
    fixture = cast(Callable[..., AbstractContextManager[tuple[Any, ...]]], database)
    with installed_offline_cli_guards(), fixture(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()
