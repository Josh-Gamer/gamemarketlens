"""Isolated SC21 to SC22 migration, rollback and fixed catalog preparation."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.daily_product_catalog import (
    admit_daily_product_catalog,
    daily_product_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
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


def verify(resources, output, *, catalog_only=False):
    proofs, _ = bootstrap(resources, output / "predecessor", catalog_only=True)
    from tools.verification.research_trial_profiles import verify as profiles

    profiles(resources, "gml-security-v21-daily-product")
    admin, _, url, roles, _, _, _ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    with admin.connect() as connection:
        prior_body = connection.scalar(
            text(
                "SELECT pg_get_functiondef("
                "'gmi.model_queue_command(uuid,text,uuid,text)'::regprocedure)"
            )
        )
    before = snapshot_data(admin)
    try:
        with migration.connect() as connection:
            transaction = connection.begin()
            pg._run_alembic(connection, "upgrade", "r4qw0053")
            transaction.rollback()
        assert snapshot_data(admin) == before
        with migration.connect() as connection:
            admit_daily_product_catalog(connection)
            assert (
                connection.scalar(
                    text("SELECT version_num FROM public.gmi_alembic_version")
                )
                == "r1dp0052"
            )
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r4qw0053")
        assert snapshot_data(admin) == before
        with admin.connect() as connection:
            body = connection.scalar(
                text(
                    "SELECT pg_get_functiondef("
                    "'gmi.model_queue_command(uuid,text,uuid,text)'::regprocedure)"
                )
            )
            assert (
                prior_body.count("'waiting',clock_timestamp()+interval '60 seconds'")
                == 1
            )
            assert body == prior_body.replace(
                "'waiting',clock_timestamp()+interval '60 seconds'",
                "'waiting',clock_timestamp()+interval '330 seconds'",
            )
            assert (
                connection.scalar(text("SELECT gmi.security_contract_version()"))
                == "gml-security-v22-queue-budget"
            )
            assert (
                connection.scalar(
                    text("SELECT version_num FROM public.gmi_alembic_version")
                )
                == "r4qw0053"
            )
            catalog = daily_product_snapshot(connection)
        (output / "queue-budget-catalog.json").write_text(
            json.dumps(catalog, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "catalog_preparation": True,
                    "migration_rollback": True,
                    "data_unchanged": True,
                    "queue_wait_seconds": 330,
                    "remaining_queue_body_unchanged": True,
                    "catalog_sha256": catalog_fingerprint(catalog),
                    "production_sql": 0,
                    "live_calls": 0,
                    "scope": (
                        "catalog preparation only; runtime acceptance not executed"
                    ),
                }
            ),
            flush=True,
        )
        if not catalog_only:
            profiles(resources, "gml-security-v22-queue-budget")
            from tools.verification.model_queue_budget_cases import verify as cases

            cases(resources, proofs, output)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--catalog-only", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.model_queue_budget_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--catalog-only"] if args.catalog_only else []),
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
        verify(resources, args.output, catalog_only=args.catalog_only)


if __name__ == "__main__":
    main()
