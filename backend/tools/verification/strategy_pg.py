"""Isolated SC13 migration/catalog and strategic ownership acceptance."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.strategy_catalog import (
    strategy_catalog_snapshot,
)
from game_market_intel.storage.postgresql.strategy_schema import TABLES
from game_market_intel.storage.postgresql.visual_read_catalog import (
    admit_visual_read_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.joint_recovery_pg import functions
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.native_identity_pg import verify as bootstrap
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]
NEW_TABLES = {*TABLES, "strategy_recoveries"}


def verify(resources, output, *, http=False, safety=False, catalog_only=False):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6vc0042")
        before = snapshot_data(admin)
        with admin.connect() as c:
            admit_visual_read_catalog(c)
            prior_functions = functions(c)
        with migration.connect() as c:
            tx = c.begin()
            pg._run_alembic(c, "upgrade", "r4sr0043")
            tx.rollback()
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            admit_visual_read_catalog(c)
            assert functions(c) == prior_functions
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r4sr0043")
        after = snapshot_data(admin)
        assert after.keys() - before.keys() == NEW_TABLES
        assert {k: v for k, v in after.items() if k not in NEW_TABLES} == before
        assert all(after[k] == [] for k in NEW_TABLES)
        with admin.connect() as c:
            snapshot = strategy_catalog_snapshot(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                "gml-security-v13-strategic-research"
            )
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r4sr0043"
            )
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "strategy_catalog_sha256": catalog_fingerprint(snapshot),
                    "counts": {
                        k: len(v)
                        for k, v in snapshot["strategy"].items()
                        if isinstance(v, list)
                    },
                    "restricted_migration_and_rollback": "passed",
                    "existing_data_preserved": True,
                    "new_authority_rows": 0,
                    "production_sql": 0,
                    "real_provider_calls": 0,
                }
            ),
            flush=True,
        )
        from game_market_intel.storage.postgresql.strategy_catalog import (
            STRATEGY_SECURITY_CONTRACT,
            admit_strategy_catalog,
        )
        from tools.verification.research_trial_profiles import verify as profiles

        with admin.connect() as c:
            admit_strategy_catalog(c)
        profiles(resources, STRATEGY_SECURITY_CONTRACT)
        if catalog_only:
            return
        if http:
            from tools.verification.strategy_http import verify as http_cases

            asyncio.run(http_cases(resources, output))
        elif safety:
            from tools.verification.strategy_safety import verify as safety_cases

            safety_cases(resources, output)
        else:
            from tools.verification.strategy_cases import verify as cases

            cases(resources, output)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--http", action="store_true")
    parser.add_argument("--safety", action="store_true")
    args = parser.parse_args()
    if args.http and args.safety:
        parser.error("Select one acceptance mode.")
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.strategy_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--http"] if args.http else []),
                *(["--safety"] if args.safety else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.output, http=args.http, safety=args.safety)


if __name__ == "__main__":
    main()
