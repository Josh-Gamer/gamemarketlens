"""Offline task-PostgreSQL private-access migration and catalog probe."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.private_research_catalog import (
    private_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.visual_cache_schema import (
    upgrade_visual_cache_schema,
)
from game_market_intel.storage.postgresql.visual_schema import install_visual_schema
from tools.verification import (
    postgresql_foundation as pg,
)
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.private_research_cases import verify as verify_members
from tools.verification.private_research_http import verify as verify_http
from tools.verification.private_research_migration import seed as seed_migration
from tools.verification.private_research_migration import verify as verify_migration
from tools.verification.r6_browser_database import (
    database,
)
from tools.verification.research_trial_profiles import verify as verify_profiles

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, *, catalog_only=False):
    admin, _, url, roles, _, _, _ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.begin() as c:
            install_visual_schema(c)
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r4tr0029")
        with migration.begin() as c:
            upgrade_visual_cache_schema(c)
        verify_profiles(resources, "gml-security-v2-trial")
        prior_runs = seed_migration(resources)
        try:
            with migration.connect() as c:
                pg._run_alembic(c, "upgrade", "r4pa0030")
        except pg.FoundationVerificationError as error:
            original = getattr(error.__context__, "orig", None)
            diag = getattr(original, "diag", None)
            print(
                {
                    "migration_sqlstate": getattr(original, "sqlstate", None),
                    "column": getattr(diag, "column_name", None),
                    "table": getattr(diag, "table_name", None),
                },
                flush=True,
            )
            raise
        verify_migration(resources, prior_runs)
        with admin.connect() as c:
            snapshot = private_catalog_snapshot(c)
            count = c.scalar(text("SELECT count(*) FROM gmi.private_research_members"))
            assert count == 0
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.research_trials WHERE private_enabled"
                    )
                )
                == 0
            )
        output.mkdir(parents=True)
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2), encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "catalog_sha256": catalog_fingerprint(snapshot),
                    "counts": {
                        k: len(v)
                        for k, v in snapshot["private"].items()
                        if isinstance(v, list)
                    },
                    "migration": "r4pa0030; no memberships granted",
                    "stage": "catalog verified; behavior acceptance follows",
                    "real_provider_calls": 0,
                    "real_model_calls": 0,
                    "production_sql": 0,
                }
            ),
            flush=True,
        )
        if not catalog_only:
            verify_profiles(resources, "gml-security-v3-private")
            prior = verify_members(resources)
            with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
                runner.run(verify_http(resources, prior))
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
                "-m",
                "tools.verification.private_research_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--catalog-only"] if args.catalog_only else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=180,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.output, catalog_only=args.catalog_only)


if __name__ == "__main__":
    main()
