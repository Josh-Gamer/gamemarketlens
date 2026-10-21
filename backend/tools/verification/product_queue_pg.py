"""Labelled offline queue catalog capture and forward-migration acceptance.

No production inputs, provider calls or capacity claim. A capture cannot admit
runtime code; the separately frozen catalog is verified on a second fresh cluster.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    ordinary_research_snapshot,
)
from game_market_intel.storage.postgresql.product_job_execution_install import HOOKS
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
from game_market_intel.storage.postgresql.product_queue_catalog import (
    CONTRACT,
    PRODUCT_QUEUE_SHA256,
    REVISION,
    admit_product_queue_catalog,
    product_queue_snapshot,
)
from game_market_intel.storage.postgresql.product_queue_upgrade import install
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.semantic_validation_catalog import (
    REVISION as PREDECESSOR,
)
from game_market_intel.storage.postgresql.semantic_validation_catalog import (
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
from tools.verification.product_queue_password_probe_cases import verify as probe_cases
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]
PRIVILEGES = """
SELECT c.relname,pg_get_userbyid(a.grantee),a.privilege_type,a.is_grantable
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
CROSS JOIN LATERAL aclexplode(c.relacl) a
WHERE n.nspname='gmi' ORDER BY 1,2,3,4
"""


def verify(resources, output, *, mode):
    admin, _runtime, url, roles, *_ = resources
    captured = {}
    passed = []

    def upgrade(_resources, _output):
        migration = create_postgresql_engine(
            pg._role_specific_url(url, pg._principal(roles, "migration"))
        )
        try:
            with migration.connect() as c:
                pg._run_alembic(c, "upgrade", PREDECESSOR)
                admit_semantic_validation_catalog(c)
            before = snapshot_data(admin)
            with admin.connect() as c:
                old = ordinary_research_snapshot(c)
                old_acl = set(c.execute(text(PRIVILEGES)).all())
            for enabled, active in ((True, 0), (False, 1)):
                with admin.connect() as c:
                    c.execute(
                        text(
                            "UPDATE gmi.research_cost_control "
                            "SET enabled=:e,active_count=:a WHERE singleton=1"
                        ),
                        dict(e=enabled, a=active),
                    )
                    try:
                        install(c)
                    except DBAPIError as error:
                        assert getattr(error.orig, "sqlstate", None) == "P0001"
                        assert "Close and drain" in str(error.orig)
                    else:
                        raise AssertionError("Open or busy migration accepted.")
                    c.rollback()
            assert snapshot_data(admin) == before
            with migration.connect() as c:
                tx = c.begin()
                install(c)
                tx.rollback()
                admit_semantic_validation_catalog(c)
            assert snapshot_data(admin) == before
            with migration.connect() as c:
                if mode == "migration":
                    pg._run_alembic(c, "upgrade", REVISION)
                else:
                    with c.begin():
                        install(c)
            after = snapshot_data(admin)
            assert set(after) - set(before) == set(TABLES)
            assert all(
                after[k] == v for k, v in before.items() if k != "alembic_version"
            )
            assert not after["product_jobs"] and not after["product_job_events"]
            with migration.connect() as c, admin.connect() as independent:
                snapshot = product_queue_snapshot(c)
                assert snapshot == product_queue_snapshot(independent)
                compact = product_queue_snapshot(c, compact=True)
                assert compact == product_queue_snapshot(independent, compact=True)
                assert {k: v for k, v in compact.items() if k != "catalog"} == {
                    k: v for k, v in snapshot.items() if k != "catalog"
                }
                # Independently serialize the captured full catalog in PostgreSQL;
                # prove the transfer optimization covers precisely the same bytes.
                full_digest = independent.scalar(
                    text(
                        "SELECT encode(sha256(convert_to("
                        "CAST(:catalog AS jsonb)::text,'UTF8')),'hex')"
                    ),
                    dict(catalog=json.dumps(snapshot["catalog"])),
                )
                assert compact["catalog"]["sha256"] == full_digest
                assert compact["catalog"]["counts"] == {
                    k: len(snapshot["catalog"][k]) for k in compact["catalog"]["counts"]
                }
                assert catalog_fingerprint(snapshot) == PRODUCT_QUEUE_SHA256
                assert (
                    independent.scalar(text("SELECT gmi.security_contract_version()"))
                    == CONTRACT
                )
                if mode == "migration":
                    admit_product_queue_catalog(c)
                    admit_product_queue_catalog(independent)
                    assert (
                        independent.scalar(
                            text("SELECT version_num FROM public.gmi_alembic_version")
                        )
                        == REVISION
                    )
                try:
                    admit_semantic_validation_catalog(c)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Queue successor admitted as SC38.")
                control = (
                    independent.execute(text("SELECT * FROM gmi.product_queue_control"))
                    .mappings()
                    .one()
                )
                assert control["revision"] == 1
                assert not control["accepting"] and not control["claiming"]
                assert all(
                    v is None
                    for k, v in control.items()
                    if k not in {"singleton", "revision", "accepting", "claiming"}
                )
                new_acl = set(independent.execute(text(PRIVILEGES)).all())
            predecessor_tables = {r["name"] for r in old["catalog"]["tables"]}
            retained_acl = {r for r in new_acl if r[0] in predecessor_tables}
            assert not old_acl - retained_acl
            assert retained_acl - old_acl == {
                ("daily_product_days", "gmi_auth_function_owner", "INSERT", False),
                ("daily_product_attempts", "gmi_auth_function_owner", "INSERT", False),
            }
            old_functions = {
                (r["name"], r["args"]): r for r in old["catalog"]["functions"]
            }
            new_functions = {
                (r["name"], r["args"]): r for r in snapshot["catalog"]["functions"]
            }
            assert len(new_functions) - len(old_functions) == 38
            preflight = new_functions[("preflight_product_job", "uuid, uuid, text")]
            replay = new_functions[("replay_product_job", "uuid, uuid, text")]
            assert {
                k: v for k, v in preflight.items() if k not in {"name", "prosrc"}
            } == {k: v for k, v in replay.items() if k not in {"name", "prosrc"}}
            changed = []
            for key, previous in old_functions.items():
                current = new_functions[key]
                assert {k: v for k, v in previous.items() if k != "prosrc"} == {
                    k: v for k, v in current.items() if k != "prosrc"
                }
                if current != previous:
                    changed.append(key[0])
            expected = [s.split("(")[0] for s, _ in HOOKS]
            expected += [
                RECOVERY_CLAIM_SIGNATURE.split("(")[0],
                WAKEUP_SIGNATURE.split("(")[0],
                SETTLEMENT_SIGNATURE.split("(")[0],
                INSPECTION_SIGNATURE.split("(")[0],
            ]
            expected += [s.split("(")[0] for s, *_ in PLAN_SESSION_HOOKS]
            expected += [s.split("(")[0] for s in PASSWORD_HELPERS]
            expected += ["security_contract_version", "claim_password_revalidation"]
            assert sorted(changed) == sorted(expected)
            for field in ("columns", "constraints", "indexes", "policies"):
                assert [
                    r
                    for r in snapshot["catalog"][field]
                    if r["name"] in predecessor_tables
                ] == old["catalog"][field], field
            for field in ("schema", "extra_types"):
                assert snapshot[field] == old[field], field
            assert set(map(tuple, old["relations"])) <= set(
                map(tuple, snapshot["relations"])
            )
            assert set(map(tuple, old["triggers"])) <= set(
                map(tuple, snapshot["triggers"])
            )
            if mode == "migration":
                for statement in (
                    "ALTER TABLE gmi.product_jobs DISABLE ROW LEVEL SECURITY",
                    "GRANT SELECT ON gmi.product_jobs TO gmi_authenticated_runtime",
                    "ALTER TABLE gmi.product_jobs ADD COLUMN unexpected text",
                    "GRANT CREATE ON SCHEMA gmi TO gmi_authenticated_runtime",
                    "CREATE TYPE gmi.unexpected_queue_type AS ENUM ('extra')",
                    "ALTER FUNCTION gmi.check_password_revalidation("
                    "uuid,uuid,text,uuid,bytea) SET search_path=public",
                    "GRANT EXECUTE ON FUNCTION gmi.check_password_revalidation("
                    "uuid,uuid,text,uuid,bytea) TO PUBLIC",
                    "CREATE OR REPLACE FUNCTION gmi.check_password_revalidation("
                    "p_owner uuid,p_request uuid,p_client text,p_session uuid,"
                    "p_digest bytea) RETURNS jsonb LANGUAGE plpgsql VOLATILE "
                    "SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp "
                    "AS $changed$ BEGIN RETURN NULL; END $changed$",
                    "ALTER TABLE gmi.product_jobs "
                    "DISABLE TRIGGER product_job_transition_guard",
                    "CREATE FUNCTION gmi.zz_queue_catalog_unexpected() RETURNS integer "
                    "LANGUAGE sql AS 'SELECT 1'",
                ):
                    with admin.connect() as c:
                        c.exec_driver_sql(statement)
                        try:
                            admit_product_queue_catalog(c)
                        except ValueError:
                            pass
                        else:
                            raise AssertionError("Changed queue catalog was admitted.")
                        finally:
                            c.rollback()
                        admit_product_queue_catalog(c)
                passed.append(
                    "compact/full equivalent; RLS, column, schema/type, function "
                    "body/config/ACL, trigger and overflow changes refuse startup"
                )
            captured.update(
                fingerprint=catalog_fingerprint(snapshot),
                compact_fingerprint=catalog_fingerprint(compact),
                compact_snapshot=compact,
                predecessor=old,
                snapshot=snapshot,
                changed_functions=sorted(changed),
                added_existing_table_privileges=[
                    list(row) for row in sorted(retained_acl - old_acl)
                ],
                counts={
                    k: len(v) for k, v in snapshot["catalog"].items() if type(v) is list
                }
                | dict(
                    relations=len(snapshot["relations"]),
                    triggers=len(snapshot["triggers"]),
                    function_names=len(
                        {r["name"] for r in snapshot["catalog"]["functions"]}
                    ),
                ),
            )
            passed.extend(
                [
                    "open/active execution refuses migration without changing data",
                    "atomic rollback preserves SC38 catalog and predecessor data",
                    "independent successor readback and old-runtime catalog refusal",
                    "three tables, 38 functions; "
                    "predecessor bodies/ACLs retained as declared",
                    "two owner INSERT grants; no direct runtime table privileges",
                    "closed queue with unset capacity; existing policies preserved",
                ]
            )
        finally:
            migration.dispose()

    prepared = prepare(resources, output, schema_preparation=upgrade)
    passed.extend(probe_cases(resources, prepared))
    if mode == "migration":
        from tools.verification.research_trial_profiles import verify as profiles

        profiles(resources, CONTRACT)
        passed.append("restricted application, password and operator startup consumers")
        from tools.verification.product_job_repository_cases import verify as repository

        passed.extend(repository(resources, prepared))
    output.mkdir(parents=True, exist_ok=True)
    (output / "product-queue-catalog.json").write_text(
        json.dumps(captured, indent=2) + "\n", encoding="utf-8"
    )
    result = dict(
        scope=f"isolated queue {mode}; not HTTP/recovery/load adoption",
        fingerprint=captured["fingerprint"],
        compact_fingerprint=captured["compact_fingerprint"],
        counts=captured["counts"],
        cases=passed,
        production_sql=0,
        live_calls=0,
    )
    (output / "product-queue-migration-result.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("capture", "migration"), required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.product_queue_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--mode",
                args.mode,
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
        attest_offline_cli_guards()
        verify(resources, args.output, mode=args.mode)


if __name__ == "__main__":
    main()
