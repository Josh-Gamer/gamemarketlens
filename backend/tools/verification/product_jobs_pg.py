"""Isolated PostgreSQL queue components, not production or capacity acceptance."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.product_job_execution_install import HOOKS
from game_market_intel.storage.postgresql.product_job_install import install_components
from game_market_intel.storage.postgresql.product_job_recovery import (
    CLAIM_SIGNATURE as RECOVERY_CLAIM_SIGNATURE,
)
from game_market_intel.storage.postgresql.product_job_recovery import (
    SETTLEMENT_SIGNATURE,
    WAKEUP_SIGNATURE,
)
from game_market_intel.storage.postgresql.product_job_resume import (
    INSPECTION_SIGNATURE,
    PLAN_SESSION_HOOKS,
)
from game_market_intel.storage.postgresql.product_job_schema import TABLES
from game_market_intel.storage.postgresql.semantic_validation_catalog import (
    REVISION,
    admit_semantic_validation_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.product_job_accounting_cases import verify as accounting_cases
from tools.verification.product_job_admission_cases import verify as admission_cases
from tools.verification.product_job_cancel_cases import (
    verify as cancel_cases,
)
from tools.verification.product_job_claim_lock_cases import verify_fee_idle
from tools.verification.product_job_endpoint_cases import verify as endpoint_cases
from tools.verification.product_job_extension_cases import verify as extension_cases
from tools.verification.product_job_schema_cases import verify as schema_cases
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]


def function_inventory(connection):
    return {
        row[0]: tuple(row[1:])
        for row in connection.execute(
            text(
                "SELECT p.proname||'('||"
                "replace(oidvectortypes(p.proargtypes),', ', ',')||')',"
                "pg_get_functiondef(p.oid),pg_get_userbyid(p.proowner),"
                "p.proacl::text,p.prosecdef,p.proconfig "
                "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                "WHERE n.nspname='gmi' ORDER BY p.proname,p.oid"
            )
        )
    }


def verify(resources, output):
    admin, _runtime, url, roles, *_ = resources
    captured = {}

    def install(_resources, _output):
        migration = pg.create_postgresql_engine(
            pg._role_specific_url(url, pg._principal(roles, "migration"))
        )
        try:
            with migration.connect() as c:
                pg._run_alembic(c, "upgrade", REVISION)
                admit_semantic_validation_catalog(c)
            before = snapshot_data(admin)
            with admin.connect() as c:
                old_functions = function_inventory(c)
            with migration.connect() as c:
                transaction = c.begin()
                install_components(c)
                transaction.rollback()
                admit_semantic_validation_catalog(c)
            assert snapshot_data(admin) == before
            with migration.begin() as c:
                admit_semantic_validation_catalog(c)
                install_components(c)
            after = snapshot_data(admin)
            assert set(after) - set(before) == set(TABLES)
            assert all(after[name] == rows for name, rows in before.items())
            with admin.connect() as c:
                current_functions = function_inventory(c)
                changed = {
                    signature
                    for signature, definition in old_functions.items()
                    if current_functions[signature][0] != definition[0]
                }
                assert changed == (
                    {signature for signature, _ in HOOKS}
                    | {
                        SETTLEMENT_SIGNATURE,
                        WAKEUP_SIGNATURE,
                        RECOVERY_CLAIM_SIGNATURE,
                        INSPECTION_SIGNATURE,
                    }
                    | {signature for signature, *_ in PLAN_SESSION_HOOKS}
                    | {"claim_password_revalidation(uuid,uuid,text,uuid,bytea)"}
                )
                assert all(
                    current_functions[signature][1:] == definition[1:]
                    for signature, definition in old_functions.items()
                )
                captured["scoped_execution_hooks"] = sorted(changed)
                captured["nonselected_definitions_and_existing_acls_preserved"] = True
                try:
                    admit_semantic_validation_catalog(c)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Unfrozen queue admitted as SC38.")
                row = c.execute(
                    text(
                        "SELECT pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,"
                        "has_function_privilege('gmi_authenticated_runtime',"
                        "p.oid,'EXECUTE'),has_function_privilege("
                        "'gmi_operator_runtime',p.oid,'EXECUTE') "
                        "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                        "WHERE n.nspname='gmi' "
                        "AND p.proname='product_job_transition_guard'"
                    )
                ).one()
                assert row[0] == "gmi_auth_function_owner"
                assert row[1] is False
                assert row[2] == ["search_path=pg_catalog, gmi, pg_temp"]
                assert row[3:] == (False, False)
                functions = c.execute(
                    text(
                        "SELECT proname,pg_get_userbyid(proowner),proconfig,"
                        "has_function_privilege('gmi_authenticated_runtime',"
                        "p.oid,'EXECUTE'),has_function_privilege("
                        "'gmi_operator_runtime',p.oid,'EXECUTE') "
                        "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                        "WHERE n.nspname='gmi' AND proname=ANY(:names)"
                    ),
                    dict(
                        names=[
                            "product_job_transition_guard",
                            "product_job_public",
                            "read_product_job",
                            "replay_product_job",
                            "list_product_jobs",
                            "read_product_job_holds",
                            "product_job_daily_admission_guard",
                            "product_job_validate_quote",
                            "product_job_allowance",
                            "admit_product_job",
                            "cancel_product_job",
                            "product_job_authorization_state",
                            "preflight_product_job",
                            "resume_verified_product_job",
                            "claim_product_job",
                            "renew_product_job",
                            "reject_unstarted_product_job",
                            "reauthorize_product_job",
                            "start_product_job",
                            "product_job_resumable",
                            "product_job_plan_session",
                            "product_job_collection_checkpoint",
                            "product_job_extension_resumable",
                            "resume_product_job",
                            "require_product_job_lease",
                            "require_product_job_source",
                            "require_product_job_execution",
                            "require_product_job_operation",
                            "reconcile_product_jobs",
                            "require_product_job_application_write",
                            "product_job_daily_write_guard",
                            "require_product_job_report",
                            "product_job_report_write_guard",
                            "checkpoint_product_job",
                            "product_job_terminal_projection",
                            "read_product_queue_control",
                            "configure_product_queue_control",
                        ]
                    ),
                ).all()
                assert len(functions) == 37
                for name, owner, settings, authenticated, operator in functions:
                    assert owner == "gmi_auth_function_owner"
                    assert settings == ["search_path=pg_catalog, gmi, pg_temp"]
                    assert authenticated == (
                        name
                        in {
                            "read_product_job",
                            "replay_product_job",
                            "list_product_jobs",
                            "read_product_job_holds",
                            "admit_product_job",
                            "preflight_product_job",
                            "resume_verified_product_job",
                            "cancel_product_job",
                            "claim_product_job",
                            "renew_product_job",
                            "reject_unstarted_product_job",
                            "reauthorize_product_job",
                            "start_product_job",
                            "resume_product_job",
                            "reconcile_product_jobs",
                            "require_product_job_application_write",
                            "checkpoint_product_job",
                        }
                    )
                    assert operator == (
                        name
                        in {
                            "read_product_queue_control",
                            "configure_product_queue_control",
                        }
                    )
                assert not c.scalar(
                    text(
                        "SELECT has_schema_privilege("
                        "'gmi_auth_function_owner','gmi','CREATE')"
                    )
                )
                captured["private_tables"] = [
                    list(row)
                    for row in c.execute(
                        text(
                            "SELECT relname,relrowsecurity,relforcerowsecurity "
                            "FROM pg_class c JOIN pg_namespace n "
                            "ON n.oid=c.relnamespace WHERE n.nspname='gmi' "
                            "AND relname=ANY(:tables) ORDER BY relname"
                        ),
                        dict(tables=list(TABLES)),
                    )
                ]
                assert all(
                    row[1:] == [True, True] for row in captured["private_tables"]
                )
            captured["predecessor_data_preserved"] = True
            captured["atomic_install_rollback"] = True
            captured["old_runtime_rejects_unfrozen_queue"] = True
        finally:
            migration.dispose()

    proofs, originals, policy, cost, admission = prepare(
        resources, output, schema_preparation=install
    )
    passed = verify_fee_idle(resources)
    passed.extend(extension_cases(resources, proofs, originals, cost))
    passed.extend(schema_cases(resources))
    passed.extend(endpoint_cases(resources, proofs))
    # Cancellation fixtures deliberately seed two owners; the third belongs to
    # independent normal admission and must not acquire a fabricated prior job.
    passed.extend(cancel_cases((*resources[:-1], resources[-1][:2]), proofs[:2]))
    passed.extend(accounting_cases(resources, proofs, cost))
    passed.extend(admission_cases(resources, proofs, policy, cost, admission))
    result = dict(
        scope="protected queue components; HTTP/full recovery/capacity unfinished",
        cases=passed,
        production_sql=0,
        live_calls=0,
        **captured,
    )
    output.mkdir(parents=True, exist_ok=True)
    (output / "product-job-schema-result.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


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
                "tools.verification.product_jobs_pg",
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
        database(args.container, owner_seeds=(931, 932, 933, 934, 935)) as resources,
    ):
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()
