"""Restricted migration proof for append-only discovery recovery."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.discovery_recovery_catalog import (
    RECOVERY_SECURITY_CONTRACT,
    admit_recovery_catalog,
    recovery_catalog_snapshot,
)
from game_market_intel.storage.postgresql.discovery_recovery_schema import (
    RECOVERY_TABLE,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.preparation_visual_pg import verify as bootstrap
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_profiles import verify as verify_profiles

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, *, catalog_only):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    before = snapshot_data(admin)
    with admin.connect() as c:
        before_catalog = recovery_catalog_snapshot(c)["base"]
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r7dr0036")
        after = snapshot_data(admin)
        assert after.pop(RECOVERY_TABLE) == [] and after == before
        with admin.connect() as c:
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                RECOVERY_SECURITY_CONTRACT
            )
            assert c.scalar(
                text("SELECT version_num FROM public.gmi_alembic_version")
            ) == ("r7dr0036")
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
                    recovery_sha256=catalog_fingerprint(snapshot),
                    all_existing_rows_preserved=True,
                    recovery_counts={
                        key: len(value)
                        for key, value in snapshot["recovery"].items()
                        if isinstance(value, list)
                    },
                    production_sql=0,
                    real_provider_calls=0,
                    real_model_calls=0,
                )
            ),
            flush=True,
        )
        if not catalog_only:
            with admin.connect() as c:
                admit_recovery_catalog(c)
            verify_profiles(resources, RECOVERY_SECURITY_CONTRACT)
            from tools.verification.discovery_recovery_cases import (
                verify as verify_cases,
            )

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
                "tools.verification.discovery_recovery_pg",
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
