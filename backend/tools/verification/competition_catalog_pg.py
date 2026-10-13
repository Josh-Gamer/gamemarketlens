"""Explicit offline SC31 metadata preparation and migration verification."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.competition_catalog import (
    COMPETITION_SHA256,
    admit_competition_catalog,
    competition_snapshot,
)
from game_market_intel.storage.postgresql.competition_upgrade import TABLES, install
from game_market_intel.storage.postgresql.daily_product_completion_catalog import (
    admit_completion_catalog,
    completion_snapshot,
)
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


def prepare(resources, output, *, capture):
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
            pg._run_alembic(c, "upgrade", "r1bc0061")
        with admin.connect() as c:
            admit_completion_catalog(c)
            predecessor = completion_snapshot(c)
        before = snapshot_data(admin)
        # A drifted predecessor or open admission must refuse before any DDL.
        with admin.connect() as c:
            c.exec_driver_sql("GRANT SELECT ON gmi.daily_product_attempts TO PUBLIC")
            try:
                install(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Drifted SC30 catalog accepted.")
            c.rollback()
            for enabled, active in ((True, 0), (False, 1)):
                c.execute(
                    text(
                        "INSERT INTO gmi.research_cost_control"
                        "(singleton,policy,enabled,limit_units,max_active,"
                        "active_count) "
                        "VALUES(1,'{}',:enabled,1000000,2,:active)"
                    ),
                    dict(enabled=enabled, active=active),
                )
                try:
                    install(c)
                except DBAPIError as exc:
                    assert exc.orig.sqlstate == "P0001"
                else:
                    raise AssertionError("Open or active admission accepted.")
                c.rollback()
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            tx = c.begin()
            install(c)
            tx.rollback()
            admit_completion_catalog(c)
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            if capture:
                with c.begin():
                    install(c)
            else:
                pg._run_alembic(c, "upgrade", "r6bc0062")
        after = snapshot_data(admin)
        assert {
            k: v for k, v in after.items() if k not in (*TABLES, "alembic_version")
        } == {k: v for k, v in before.items() if k != "alembic_version"}
        assert all(not after[name] for name in TABLES)
        with admin.connect() as c:
            snapshot = competition_snapshot(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                "gml-security-v31-competition"
            )
        fingerprint = catalog_fingerprint(snapshot)
        if not capture:
            assert fingerprint == COMPETITION_SHA256
            verify_profiles(resources, "gml-security-v31-competition")
            for statement in (
                "GRANT SELECT ON gmi.competition_collection_runs TO PUBLIC",
                "GRANT CREATE ON SCHEMA gmi TO gmi_authenticated_runtime",
                "GRANT EXECUTE ON FUNCTION "
                "gmi.read_competition_publication(uuid,text,uuid) TO PUBLIC",
                "ALTER TABLE gmi.competition_collection_artifacts "
                "NO FORCE ROW LEVEL SECURITY",
            ):
                with admin.connect() as c:
                    c.exec_driver_sql(statement)
                    try:
                        admit_competition_catalog(c)
                    except ValueError:
                        pass
                    else:
                        raise AssertionError("Drifted SC31 catalog accepted.")
                    c.rollback()
                    admit_competition_catalog(c)
            assert snapshot_data(admin) == after
        result = dict(
            scope="preparation only" if capture else "actual migration",
            fingerprint=fingerprint,
            counts={
                k: len(v) for k, v in snapshot["catalog"].items() if isinstance(v, list)
            },
            relation_count=len(snapshot["relations"]),
            trigger_count=len(snapshot["triggers"]),
            rollback=True,
            predecessor_drift_and_open_admission_refused=True,
            restricted_principals_and_drift_refusal=not capture,
            business_data_unchanged=True,
            candidate_plans_configured=False,
            production_sql=0,
            live_calls=0,
        )
        (output / "competition-catalog.json").write_text(
            json.dumps(
                dict(result=result, snapshot=snapshot, predecessor=predecessor),
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--product", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.competition_catalog_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--capture"] if args.capture else []),
                *(["--product"] if args.product else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        prepare(resources, args.output, capture=args.capture and not args.product)
        if args.product:
            from tools.verification.competition_product_catalog_cases import verify

            verify(resources, args.output, capture=args.capture)


if __name__ == "__main__":
    main()
