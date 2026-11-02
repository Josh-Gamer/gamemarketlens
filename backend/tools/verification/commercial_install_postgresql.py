"""Restricted SC45-to-SC46 commercial installation and rollback; offline only."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql import (
    commercial_product_definitions as definitions,
)
from game_market_intel.storage.postgresql import (
    commercial_runtime_interfaces as interfaces,
)
from game_market_intel.storage.postgresql.commercial_product_catalog import (
    COMMERCIAL_COMPACT_SHA256,
    COMMERCIAL_SHA256,
    CONTRACT,
    REVISION,
    admit_commercial_catalog,
    commercial_snapshot,
)
from game_market_intel.storage.postgresql.commercial_product_upgrade import install
from game_market_intel.storage.postgresql.product_outcome_catalog import (
    REVISION as PREDECESSOR_REVISION,
)
from game_market_intel.storage.postgresql.product_outcome_catalog import (
    admit_product_outcome_catalog as admit_predecessor_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.commercial_catalog_equivalence import (
    reject_body_change,
)
from tools.verification.commercial_catalog_equivalence import (
    verify as verify_compact_rows,
)
from tools.verification.language_canonical_reuse import verify as verify_language_reuse
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database


def conserve(before, after):
    assert set(after) - set(before) == set(definitions.TABLES)
    assert all(after[name] == rows for name, rows in before.items())
    assert after["gamalytic_allowance_control"] == [{"singleton": 1, "revision": None}]
    assert all(
        not after[name]
        for name in definitions.TABLES
        if name != "gamalytic_allowance_control"
    )


def denied(connection, statement, parameters, expected):
    with connection.begin_nested() as transaction:
        try:
            connection.execute(text(statement), parameters).all()
        except DBAPIError as error:
            assert error.orig.sqlstate == expected, (statement, error.orig.sqlstate)
        else:
            raise AssertionError("Protected call accepted.")
        finally:
            transaction.rollback()


def outcome_functions(connection):
    """Read exact SC45 guards/projections that this migration must not replace."""
    signatures = (
        "daily_product_attempt_immutable()",
        "require_product_evidence_refusal(uuid,uuid,jsonb)",
        "project_product_incident()",
        "administration_notification_cues(text,jsonb)",
        "administration_attention_states(uuid[],timestamp with time zone)",
    )
    result = {}
    for signature in signatures:
        result[signature] = tuple(
            connection.execute(
                text(
                    "SELECT pg_get_functiondef(p.oid),pg_get_userbyid(p.proowner),"
                    "p.proacl::text,p.prosecdef,p.proconfig FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid=p.pronamespace "
                    "WHERE n.nspname||'.'||p.proname||'('||"
                    "replace(oidvectortypes(p.proargtypes),', ',',')||')'=:signature"
                ),
                {"signature": "gmi." + signature},
            ).one()
        )
    return result


def verify_catalog_rejection(admin):
    mutations = (
        "GRANT EXECUTE ON FUNCTION gmi.read_gamalytic_phase_result_internal"
        "(uuid,uuid,text,text) TO gmi_authenticated_runtime",
        "GRANT SELECT ON gmi.gamalytic_collection_records TO gmi_authenticated_runtime",
        "ALTER TABLE gmi.gamalytic_collection_records DISABLE ROW LEVEL SECURITY",
        "ALTER FUNCTION gmi.read_automatic_gamalytic_phase_result(uuid,uuid,text,text) "
        "SECURITY INVOKER",
        "DROP FUNCTION gmi.read_automatic_gamalytic_phase_result(uuid,uuid,text,text)",
        "CREATE FUNCTION gmi.unreviewed_commercial_helper() RETURNS integer "
        "LANGUAGE sql AS 'SELECT 1'",
    )
    for mutation in mutations:
        with admin.connect() as connection:
            transaction = connection.begin()
            connection.exec_driver_sql(mutation)
            try:
                admit_commercial_catalog(connection)
            except ValueError:
                pass
            else:
                raise AssertionError("Altered commercial catalog admitted.")
            transaction.rollback()
            admit_commercial_catalog(connection)


def verify(resources, output, *, prepared=False, calibrate=False):
    admin, runtime, url, roles, _receiver, _checker, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )

    def predecessor(_resources, _output):
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", PREDECESSOR_REVISION)
            admit_predecessor_catalog(connection)

    try:
        if prepared:
            with migration.connect() as connection:
                admit_predecessor_catalog(connection)
        else:
            prepare(resources, output / "foundation", schema_preparation=predecessor)
        before = snapshot_data(admin)
        with admin.connect() as connection:
            inherited_outcomes = outcome_functions(connection)
            old_acl = connection.execute(
                text(
                    "SELECT p.oid::regprocedure::text,p.proacl::text FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='gmi' "
                    "ORDER BY 1"
                )
            ).all()
        with migration.connect() as connection:
            transaction = connection.begin()
            assert (
                connection.scalar(
                    text("SELECT rolsuper FROM pg_roles WHERE rolname=session_user")
                )
                is False
            )
            install(connection)
            assert outcome_functions(connection) == inherited_outcomes
            full = commercial_snapshot(connection)
            compact = commercial_snapshot(connection, compact=True)
            verify_compact_rows(connection, full, compact)
            with connection.begin_nested():
                connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                verify_language_reuse(connection, output)
                connection.exec_driver_sql("RESET ROLE")
            if not calibrate:
                admit_commercial_catalog(connection)
            transaction.rollback()
            admit_predecessor_catalog(connection)
        assert snapshot_data(admin) == before
        captured = {
            "full_sha256": catalog_fingerprint(full),
            "compact_sha256": catalog_fingerprint(compact),
            "predecessor_revision": PREDECESSOR_REVISION,
            "revision": REVISION,
            "restricted_migration_login": True,
            "existing_rows_conserved_after_rollback": True,
            "production_adoption": False,
            "source_model_calls": 0,
            "inherited_outcome_guards_and_projections_unchanged": True,
        }
        (output / "catalog-capture.json").write_text(
            json.dumps(
                {"full": full, "compact": compact, "receipt": captured}, indent=2
            )
            + "\n",
            encoding="utf-8",
        )
        if calibrate:
            print(json.dumps({"component_only": captured}), flush=True)
            return
        assert captured["full_sha256"] == COMMERCIAL_SHA256
        assert captured["compact_sha256"] == COMMERCIAL_COMPACT_SHA256
        passed = [
            "restricted complete installation rolls back to exact SC45 and prior data"
        ]
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", REVISION)
        with migration.connect() as connection:
            admit_commercial_catalog(connection)
            assert (
                connection.scalar(
                    text("SELECT version_num FROM public.gmi_alembic_version")
                )
                == REVISION
            )
            full = commercial_snapshot(connection)
            compact = commercial_snapshot(connection, compact=True)
            assert catalog_fingerprint(full) == COMMERCIAL_SHA256
            assert catalog_fingerprint(compact) == COMMERCIAL_COMPACT_SHA256
        (output / "catalog.json").write_text(
            json.dumps({"full": full, "compact": compact}, indent=2) + "\n",
            encoding="utf-8",
        )
        conserve(before, snapshot_data(admin))
        with admin.connect() as connection:
            assert (
                connection.scalar(text("SELECT gmi.security_contract_version()"))
                == CONTRACT
            )
            # A partially wired candidate must never be mistaken for SC45.
            try:
                admit_predecessor_catalog(connection)
            except ValueError:
                pass
            else:
                raise AssertionError("Commercial candidate admitted as predecessor.")
            new_acl = dict(
                connection.execute(
                    text(
                        "SELECT p.oid::regprocedure::text,p.proacl::text "
                        "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                        "WHERE n.nspname='gmi'"
                    )
                ).all()
            )
            assert all(new_acl[key] == value for key, value in old_acl)
            functions = (
                *definitions.FUNCTIONS,
                (interfaces.READ_SIGNATURE, interfaces.READ),
            )
            for signature, _definition in functions:
                row = connection.execute(
                    text(
                        "SELECT pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,"
                        "has_function_privilege('gmi_authenticated_runtime',"
                        "p.oid,'EXECUTE'),"
                        "has_function_privilege('gmi_operator_runtime',p.oid,'EXECUTE'),"
                        "EXISTS(SELECT 1 FROM aclexplode(COALESCE(p.proacl,"
                        "acldefault('f',p.proowner))) a WHERE a.grantee=0) "
                        "FROM pg_proc p WHERE p.oid=to_regprocedure(:signature)"
                    ),
                    {"signature": "gmi." + signature},
                ).one()
                assert row[0] == "gmi_auth_function_owner"
                assert row[2] == ["search_path=pg_catalog, gmi, pg_temp"]
                assert row[3] == (signature in interfaces.INTERFACES), signature
                assert row[4] == (signature in interfaces.OPERATOR_INTERFACES), (
                    signature
                )
                assert row[5] is False, signature
                if row[3] or row[4]:
                    assert row[1] is True
            for name in definitions.TABLES:
                assert connection.execute(
                    text(
                        "SELECT pg_get_userbyid(relowner),relrowsecurity,"
                        "relforcerowsecurity FROM pg_class WHERE oid=to_regclass(:name)"
                    ),
                    {"name": "gmi." + name},
                ).one() == ("gmi_schema_owner", True, True)
        with admin.connect() as connection:
            assert outcome_functions(connection) == inherited_outcomes
        passed.append("SC45 refusal guards and outcome projections remain exact")
        passed.append(
            "commit preserves every prior row and function ACL; six private RLS tables"
        )
        with runtime.authenticated_engine.connect() as connection:
            for name in definitions.TABLES:
                assert not connection.scalar(
                    text(
                        "SELECT has_table_privilege(current_user,:name,"
                        "'SELECT,INSERT,UPDATE,DELETE')"
                    ),
                    {"name": "gmi." + name},
                )
            for signature in interfaces.INTERFACES:
                name, types = signature[:-1].split("(")
                statement = (
                    "SELECT gmi."
                    + name
                    + "("
                    + ",".join("NULL::" + kind for kind in types.split(","))
                    + ")"
                )
                denied(connection, statement, {}, "P0001")
            denied(
                connection,
                "SELECT gmi.read_gamalytic_phase_result_internal(NULL,NULL,NULL,NULL)",
                {},
                "42501",
            )
            denied(
                connection,
                "SELECT gmi.configure_gamalytic_allowance(NULL,NULL)",
                {},
                "42501",
            )
            # A forged owner GUC is not an authenticated application session.
            connection.execute(
                text("SELECT set_config('app.current_user_id',:owner,true)"),
                {"owner": str(owners[0])},
            )
            denied(
                connection,
                "SELECT gmi.read_automatic_gamalytic_phase_result(:owner,:attempt,"
                "'commercial_target',:binding)",
                {"owner": owners[0], "attempt": owners[1], "binding": "a" * 64},
                "P0001",
            )
        passed.append(
            "runtime denies direct tables, private helpers, configuration "
            "and unbound calls"
        )
        with runtime.operator_engine.connect() as connection:
            denied(
                connection,
                "SELECT gmi.configure_gamalytic_allowance(NULL,NULL)",
                {},
                "P0001",
            )
        verify_catalog_rejection(admin)
        reject_body_change(admin)
        from tools.verification.commercial_consumer_cases import verify as consumers

        passed.extend(consumers(resources))
        conserve(before, snapshot_data(admin))
        passed.append("raw/compact row parity and seven altered-catalog refusals")
        receipt = {
            "passed": passed,
            "new_functions": len(functions),
            "runtime_interfaces": len(interfaces.INTERFACES),
            "operator_interfaces": len(interfaces.OPERATOR_INTERFACES),
            "replaced_functions": len(definitions.TRANSFORMS) + 1,
            "source_model_calls": 0,
            "production_adoption": False,
            "catalog_sha256": COMMERCIAL_SHA256,
            "compact_sha256": COMMERCIAL_COMPACT_SHA256,
            "revision": REVISION,
            "unverified": ["whole worker", "live suppliers"],
        }
        (output / "result.json").write_text(
            json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(receipt), flush=True)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--calibrate", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[2]
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.commercial_install_postgresql",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ]
            + (["--calibrate"] if args.calibrate else []),
            cwd=backend,
            env=build_offline_child_environment(backend),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, backend)
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output, calibrate=args.calibrate)


if __name__ == "__main__":
    main()
