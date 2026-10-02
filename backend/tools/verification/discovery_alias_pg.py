"""Restricted migration and retained-history proof for bounded alias discovery."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.discovery_alias_catalog import (
    ALIAS_SECURITY_CONTRACT,
    admit_alias_catalog,
)
from game_market_intel.storage.postgresql.discovery_recovery_catalog import (
    recovery_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.discovery_recovery_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_profiles import verify as verify_profiles

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, *, catalog_only):
    # This creates a real SC7 recovery receipt and an unfinished later operation.
    bootstrap(resources, output / "predecessor", catalog_only=False)
    admin, _, url, roles, *_ = resources
    before = snapshot_data(admin)
    assert len(before["discovery_recovery_receipts"]) == 1
    with admin.connect() as c:
        before_catalog = recovery_catalog_snapshot(c)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r8da0037")
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                ALIAS_SECURITY_CONTRACT
            )
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r8da0037"
            )
            snapshot = recovery_catalog_snapshot(c)
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2), encoding="utf-8"
        )
        (output / "predecessor-catalog.json").write_text(
            json.dumps(before_catalog, indent=2), encoding="utf-8"
        )
        print(
            json.dumps(
                dict(
                    alias_sha256=catalog_fingerprint(snapshot),
                    all_existing_rows_and_recovery_history_preserved=True,
                    production_sql=0,
                    real_provider_calls=0,
                    real_model_calls=0,
                )
            ),
            flush=True,
        )
        if not catalog_only:
            with admin.connect() as c:
                admit_alias_catalog(c)
            verify_profiles(resources, ALIAS_SECURITY_CONTRACT)
            from tools.verification.discovery_alias_cases import verify as verify_cases

            verify_cases(resources, migration)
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
                "tools.verification.discovery_alias_pg",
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
