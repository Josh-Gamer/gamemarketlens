"""Offline, atomic SC30-to-SC33/34/35 adoption on a fresh task database."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.automatic_research_catalog import (
    AUTOMATIC_RESEARCH_SHA256,
    CONTRACT,
    admit_automatic_research_catalog,
    automatic_research_snapshot,
)
from game_market_intel.storage.postgresql.daily_product_completion_catalog import (
    admit_completion_catalog,
    completion_snapshot,
)
from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    CONTRACT as ORDINARY_CONTRACT,
)
from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    ORDINARY_RESEARCH_SHA256,
    admit_ordinary_research_catalog,
    ordinary_research_snapshot,
)
from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    REVISION as ORDINARY_REVISION,
)
from game_market_intel.storage.postgresql.report_custody_catalog import (
    CONTRACT as CUSTODY_CONTRACT,
)
from game_market_intel.storage.postgresql.report_custody_catalog import (
    REPORT_CUSTODY_SHA256,
    admit_report_custody_catalog,
    report_custody_snapshot,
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


def verify(resources, output, *, report_custody=False, ordinary_research=False):
    target = "r6rc0065" if report_custody else "r6ar0064"
    contract = CUSTODY_CONTRACT if report_custody else CONTRACT
    expected = REPORT_CUSTODY_SHA256 if report_custody else AUTOMATIC_RESEARCH_SHA256
    admit = (
        admit_report_custody_catalog
        if report_custody
        else admit_automatic_research_catalog
    )
    capture = report_custody_snapshot if report_custody else automatic_research_snapshot
    if ordinary_research:
        target, contract = ORDINARY_REVISION, ORDINARY_CONTRACT
        expected = ORDINARY_RESEARCH_SHA256
        admit, capture = admit_ordinary_research_catalog, ordinary_research_snapshot
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.begin() as connection:
            connection.exec_driver_sql(
                "CREATE ROLE gmi_administration_runtime NOLOGIN NOSUPERUSER "
                "NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r1bc0061")
        before = snapshot_data(admin)
        with admin.connect() as connection:
            admit_completion_catalog(connection)
            predecessor = completion_snapshot(connection)

        # A caller-owned transaction must roll back the entire migration chain.
        with migration.connect() as connection:
            transaction = connection.begin()
            pg._run_alembic(connection, "upgrade", target)
            admit(connection)
            assert (
                connection.scalar(
                    text("SELECT version_num FROM public.gmi_alembic_version")
                )
                == target
            )
            transaction.rollback()
        with admin.connect() as connection:
            admit_completion_catalog(connection)
            assert completion_snapshot(connection) == predecessor
        assert snapshot_data(admin) == before

        with migration.begin() as connection:
            pg._run_alembic(connection, "upgrade", target)
            admit(connection)

        # Two separate post-commit connections independently admit the catalog.
        with admin.connect() as first, admin.connect() as second:
            admit(first)
            admit(second)
            snapshot = capture(first)
            assert snapshot == capture(second)
            for connection in (first, second):
                assert (
                    connection.scalar(
                        text("SELECT version_num FROM public.gmi_alembic_version")
                    )
                    == target
                )
                assert (
                    connection.scalar(text("SELECT gmi.security_contract_version()"))
                    == contract
                )
        assert catalog_fingerprint(snapshot) == expected
        after = snapshot_data(admin)
        assert all(
            after[name] == rows
            for name, rows in before.items()
            if name != "alembic_version"
        )
        added = sorted(after.keys() - before.keys())
        assert added and all(not after[name] for name in added)
        verify_profiles(resources, contract)
        assert snapshot_data(admin) == after

        result = dict(
            scope="isolated atomic SC30-to-"
            + ("SC35" if ordinary_research else ("SC34" if report_custody else "SC33")),
            predecessor_revision="r1bc0061",
            target_revision=target,
            fingerprint=expected,
            whole_chain_rollback=True,
            independent_connections=2,
            prior_tables_preserved=len(before),
            added_empty_tables=added,
            restricted_startup_consumers=True,
            policy_seeded=False,
            production_sql=0,
            live_calls=0,
        )
        (output / "automatic-adoption.json").write_text(
            json.dumps(
                dict(result=result, predecessor=predecessor, snapshot=snapshot),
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
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--report-custody", action="store_true")
    parser.add_argument("--ordinary-research", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.automatic_adoption_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--report-custody"] if args.report_custody else []),
                *(["--ordinary-research"] if args.ordinary_research else []),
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
        verify(
            resources,
            args.output,
            report_custody=args.report_custody,
            ordinary_research=args.ordinary_research,
        )


if __name__ == "__main__":
    main()
