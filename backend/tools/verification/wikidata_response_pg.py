"""Task-only PostgreSQL migration receipt for the Wikidata response bound."""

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
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_http import verify as verify_http
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.native_identity_pg import verify as bootstrap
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
    if not catalog_only:
        verify_profiles(resources, "gml-security-v4-native")
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r4wb0033")
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            snapshot = private_catalog_snapshot(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                "gml-security-v5-wikidata"
            )
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r4wb0033"
            )
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2), encoding="utf-8"
        )
        print(
            json.dumps(
                dict(
                    catalog_sha256=catalog_fingerprint(snapshot),
                    migration="r4wb0033",
                    all_existing_rows_preserved=True,
                    real_provider_calls=0,
                    real_model_calls=0,
                    production_sql=0,
                )
            ),
            flush=True,
        )
        if not catalog_only:
            verify_profiles(resources, "gml-security-v5-wikidata")
            asyncio.run(verify_http(resources, wikidata_bytes=644802))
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
                "tools.verification.wikidata_response_pg",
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
