"""Isolated migration and restricted HTTP proof for preparation artwork."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.preparation_visual_catalog import (
    TABLE,
    admit_preparation_visual_catalog,
    preparation_visual_snapshot,
)
from game_market_intel.storage.postgresql.private_research_catalog import (
    private_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.native_visual_pg import verify as bootstrap
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_profiles import verify as verify_profiles

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, *, catalog_only):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    before = snapshot_data(admin)
    with admin.connect() as c:
        before_catalog = private_catalog_snapshot(c)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6pv0035")
        after = snapshot_data(admin)
        assert after.pop(TABLE) == [] and after == before
        with admin.connect() as c:
            assert private_catalog_snapshot(c) == before_catalog
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                "gml-security-v6-native-visual"
            )
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r6pv0035"
            )
            snapshot = preparation_visual_snapshot(c)
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2), encoding="utf-8"
        )
        print(
            json.dumps(
                dict(
                    preparation_sha256=catalog_fingerprint(snapshot),
                    all_existing_rows_preserved=True,
                    security_contract_unchanged=True,
                    production_sql=0,
                    real_provider_calls=0,
                    real_model_calls=0,
                )
            ),
            flush=True,
        )
        if not catalog_only:
            with admin.connect() as c:
                admit_preparation_visual_catalog(c)
            verify_profiles(resources, "gml-security-v6-native-visual")
            from tools.verification.native_identity_http import verify as verify_http

            asyncio.run(verify_http(resources, visuals=True, preparation=True))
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
                "tools.verification.preparation_visual_pg",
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
