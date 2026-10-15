"""Offline SC35-to-SC36 migration and scheduled product maintenance acceptance."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    admit_ordinary_research_catalog,
    ordinary_research_snapshot,
)
from game_market_intel.storage.postgresql.product_expiry_recovery_catalog import (
    CONTRACT,
    PRODUCT_EXPIRY_SHA256,
    REVISION,
    admit_product_expiry_catalog,
)
from game_market_intel.storage.postgresql.product_expiry_recovery_upgrade import install
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_profiles import verify as verify_profiles

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, *, capture=False):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.begin() as c:
            c.exec_driver_sql(
                "CREATE ROLE gmi_administration_runtime NOLOGIN NOSUPERUSER "
                "NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r5or0066")
        with admin.begin() as c:
            c.execute(
                text(
                    "INSERT INTO gmi.research_cost_control"
                    "(singleton,policy,enabled,limit_units,max_active,active_count) "
                    "VALUES(1,'{}',false,100000000000,2,0)"
                )
            )
        before = snapshot_data(admin)
        with admin.connect() as c:
            predecessor = ordinary_research_snapshot(c)
            claim = c.scalar(
                text(
                    "SELECT pg_get_functiondef("
                    "'gmi.claim_model_recovery(uuid)'::regprocedure)"
                )
            )
            assert "gmi.reap_daily_products(" not in claim
            for enabled, active in ((True, 0), (False, 1)):
                c.execute(
                    text(
                        "UPDATE gmi.research_cost_control "
                        "SET enabled=:e,active_count=:a"
                    ),
                    dict(e=enabled, a=active),
                )
                try:
                    install(c)
                except DBAPIError as exc:
                    assert exc.orig.sqlstate == "P0001"
                else:
                    raise AssertionError("Open or busy predecessor accepted.")
                c.rollback()
        with migration.connect() as c:
            tx = c.begin()
            install(c)
            tx.rollback()
            admit_ordinary_research_catalog(c)
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            if capture:
                with c.begin():
                    install(c)
            else:
                pg._run_alembic(c, "upgrade", REVISION)
        after = snapshot_data(admin)
        assert after.keys() == before.keys()
        assert all(after[k] == v for k, v in before.items() if k != "alembic_version")
        with admin.connect() as c:
            snap = ordinary_research_snapshot(c)
            fingerprint = catalog_fingerprint(snap)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == CONTRACT
        prior_functions = {
            (f["name"], f["args"]): f for f in predecessor["catalog"]["functions"]
        }
        current_functions = {
            (f["name"], f["args"]): f for f in snap["catalog"]["functions"]
        }
        assert prior_functions.keys() == current_functions.keys()
        changed = []
        for signature, old in prior_functions.items():
            new = current_functions[signature]
            assert {k: v for k, v in old.items() if k != "prosrc"} == {
                k: v for k, v in new.items() if k != "prosrc"
            }
            if old != new:
                changed.append(signature[0])
        assert set(changed) == {
            "claim_model_recovery",
            "security_contract_version",
            "adopt_password_absence",
            "adopt_password_revalidation",
            "expand_password_revalidation",
            "transition_research_session_policy",
        }
        assert {k: v for k, v in predecessor.items() if k != "catalog"} == {
            k: v for k, v in snap.items() if k != "catalog"
        }
        assert {
            k: v for k, v in predecessor["catalog"].items() if k != "functions"
        } == {k: v for k, v in snap["catalog"].items() if k != "functions"}
        result = dict(
            scope="capture only" if capture else "SC36 product maintenance acceptance",
            fingerprint=fingerprint,
            unchanged_tables=len(before),
            rollback=True,
            changed_functions=changed,
            unchanged_permissions=True,
            production_sql=0,
            live_calls=0,
            counts={
                k: len(v) for k, v in snap["catalog"].items() if isinstance(v, list)
            },
        )
        output.mkdir(parents=True, exist_ok=True)
        (output / "product-expiry-catalog.json").write_text(
            json.dumps(
                dict(result=result, snapshot=snap, predecessor=predecessor), indent=2
            )
            + "\n",
            encoding="utf-8",
        )
        print(json.dumps(result), flush=True)
        if capture:
            return
        assert fingerprint == PRODUCT_EXPIRY_SHA256
        with migration.connect() as first, admin.connect() as second:
            admit_product_expiry_catalog(first)
            admit_product_expiry_catalog(second)
            assert ordinary_research_snapshot(first) == ordinary_research_snapshot(
                second
            )
        verify_profiles(resources, CONTRACT)
        assert snapshot_data(admin) == after
        from tools.verification.product_expiry_recovery_cases import verify as cases

        cases(resources, output)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        completed = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.product_expiry_recovery_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--capture"] if args.capture else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(completed.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output, capture=args.capture)


if __name__ == "__main__":
    main()
