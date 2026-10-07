"""Restricted SC20 migration and durable automatic recovery acceptance."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from game_market_intel.storage.postgresql.automatic_recovery_catalog import (
    automatic_recovery_snapshot,
)
from game_market_intel.storage.postgresql.automatic_recovery_schema import TABLES
from game_market_intel.storage.postgresql.cost_input_catalog import (
    admit_cost_input_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.cost_input_pg import verify as bootstrap
from tools.verification.joint_recovery_pg import functions
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, *, catalog_only=False):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    proofs = None
    if not catalog_only:
        from tools.verification.automatic_recovery_cases import prepare_before_migration

        proofs = prepare_before_migration(resources)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        before = snapshot_data(admin)
        with admin.connect() as c:
            prior_functions = functions(c)
            admit_cost_input_catalog(c)
        with migration.connect() as c:
            transaction = c.begin()
            pg._run_alembic(c, "upgrade", "r1ar0051")
            transaction.rollback()
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            assert functions(c) == prior_functions
            admit_cost_input_catalog(c)
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r1ar0051")
        after = snapshot_data(admin)
        assert {
            key: value for key, value in after.items() if key not in TABLES
        } == before
        assert after["model_recovery_control"] == [
            {
                "singleton": 1,
                "enabled": False,
                "policy_version": "bound-model-recovery-v1",
            }
        ]
        assert all(
            after[name] == [] for name in TABLES if name != "model_recovery_control"
        )
        with admin.connect() as c:
            snapshot = automatic_recovery_snapshot(c)
            current_functions = functions(c)
        added = current_functions.keys() - prior_functions.keys()
        changed = {
            name
            for name in prior_functions
            if prior_functions[name] != current_functions[name]
        }
        assert len(added) == 6, added
        assert len(changed) == 5, changed
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "automatic_recovery_sha256": catalog_fingerprint(snapshot),
                    "added_functions": sorted(added),
                    "changed_functions": sorted(changed),
                    "rollback_and_prior_data_preserved": True,
                    "automatic_enabled": False,
                    "production_sql": 0,
                    "real_provider_calls": 0,
                }
            ),
            flush=True,
        )
        if not catalog_only:
            from tools.verification.automatic_recovery_cases import verify as cases
            from tools.verification.research_trial_profiles import verify as profiles

            profiles(resources, "gml-security-v20-auto-recovery")
            cases(resources, output, proofs)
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
                "tools.verification.automatic_recovery_pg",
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
