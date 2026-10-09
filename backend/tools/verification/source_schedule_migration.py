"""Isolated SC22 to SC23 migration and exact projection, with no live requests."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    admit_queue_budget_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.source_schedule_catalog import (
    source_schedule_snapshot,
)
from game_market_intel.storage.postgresql.source_schedule_schema import TABLES
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output):
    proofs, _ = bootstrap(resources, output / "predecessor", catalog_only=True)
    from tools.verification.daily_product_startup import startup
    from tools.verification.research_trial_profiles import verify as profiles

    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r4qw0053")
        profiles(resources, "gml-security-v22-queue-budget")
        asyncio.run(startup(resources, daily=True))
        before = snapshot_data(admin)
        with migration.connect() as c:
            transaction = c.begin()
            pg._run_alembic(c, "upgrade", "r6ss0054")
            transaction.rollback()
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            admit_queue_budget_catalog(c)
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r4qw0053"
            )
        asyncio.run(startup(resources, daily=True))
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6ss0054")
        after = snapshot_data(admin)
        assert {k: v for k, v in after.items() if k not in TABLES} == before
        assert after["source_schedule_control"] == [
            {"singleton": 1, "next_position": 0}
        ]
        assert not after["source_schedule_owners"] and not after["source_turns"]
        with migration.connect() as c:
            catalog = source_schedule_snapshot(c)
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r6ss0054"
            )
        (output / "source-schedule-catalog.json").write_text(
            json.dumps(catalog, indent=2) + "\n", encoding="utf-8"
        )
        projection = catalog["source_schedule"]
        result = {
            "scope": "migration/catalog preparation; runtime acceptance pending",
            "catalog_sha256": catalog_fingerprint(catalog),
            "source_counts": {
                k: len(v) for k, v in projection.items() if isinstance(v, list)
            },
            "rollback": True,
            "predecessor_data_unchanged": True,
            "production_sql": 0,
            "provider_http": 0,
        }
        (output / "migration.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
        from tools.verification.source_report_cases import verify as report_cases

        profiles(resources, "gml-security-v23-source-schedule")
        asyncio.run(startup(resources, daily=True, source_schedule=True))
        from tools.verification.source_schedule_drift import verify as drift_cases

        drift_results = drift_cases(admin)
        (output / "catalog-drift.json").write_text(
            json.dumps(drift_results, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps({"drift_cases": drift_results}), flush=True)
        report_results = report_cases(resources, proofs)
        (output / "report-permits.json").write_text(
            json.dumps(report_results, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps({"report_cases": report_results}), flush=True)
    finally:
        migration.dispose()
    return proofs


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
                "tools.verification.source_schedule_migration",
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
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(resources, args.output)


if __name__ == "__main__":
    main()
