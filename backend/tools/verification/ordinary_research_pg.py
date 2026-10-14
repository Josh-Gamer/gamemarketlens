"""Offline SC35 catalog, permission, replay and unchanged-risk acceptance."""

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
    CONTRACT,
    ORDINARY_RESEARCH_SHA256,
    REVISION,
    admit_ordinary_research_catalog,
    ordinary_research_snapshot,
)
from game_market_intel.storage.postgresql.ordinary_research_upgrade import install
from game_market_intel.storage.postgresql.report_custody_catalog import (
    admit_report_custody_catalog,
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
            pg._run_alembic(c, "upgrade", "r6rc0065")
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
            c.exec_driver_sql("GRANT SELECT ON gmi.private_research_members TO PUBLIC")
            try:
                install(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Drifted predecessor accepted.")
            c.rollback()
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
            admit_report_custody_catalog(c)
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            if capture:
                with c.begin():
                    install(c)
            else:
                pg._run_alembic(c, "upgrade", REVISION)
        after = snapshot_data(admin)
        assert after.keys() - before.keys() == {"ordinary_research_changes"}
        assert not after["ordinary_research_changes"]
        assert all(after[k] == v for k, v in before.items() if k != "alembic_version")
        with admin.connect() as c:
            snap = ordinary_research_snapshot(c)
            fingerprint = catalog_fingerprint(snap)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == CONTRACT
        result = dict(
            scope="capture only" if capture else "SC35 ordinary admission acceptance",
            fingerprint=fingerprint,
            counts={
                k: len(v) for k, v in snap["catalog"].items() if isinstance(v, list)
            },
            relation_count=len(snap["relations"]),
            unchanged_predecessor_tables=len(before),
            rollback=True,
            production_sql=0,
            live_calls=0,
        )
        output.mkdir(parents=True, exist_ok=True)
        (output / "ordinary-catalog.json").write_text(
            json.dumps(dict(result=result, snapshot=snap), indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(result), flush=True)
        if capture:
            return
        assert fingerprint == ORDINARY_RESEARCH_SHA256
        with migration.connect() as first, admin.connect() as second:
            admit_ordinary_research_catalog(first)
            admit_ordinary_research_catalog(second)
            assert ordinary_research_snapshot(first) == ordinary_research_snapshot(
                second
            )
        verify_profiles(resources, CONTRACT)
        assert snapshot_data(admin) == after
        from tools.verification.ordinary_research_cases import verify as cases

        cases(resources, migration, output)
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
                "tools.verification.ordinary_research_pg",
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
