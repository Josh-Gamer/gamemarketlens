"""Isolated restricted queue migration, recovery and protected capacity checks."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.model_queue_catalog import (
    MODEL_QUEUE_SECURITY_CONTRACT,
    admit_model_queue_catalog,
    model_queue_catalog_snapshot,
)
from game_market_intel.storage.postgresql.model_risk_catalog import (
    admit_model_risk_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.joint_recovery_pg import functions
from tools.verification.model_risk_pg import verify as bootstrap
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
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.begin() as c:
            c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
        before = snapshot_data(admin)
        with admin.connect() as c:
            admit_model_risk_catalog(c)
            prior_functions = functions(c)
        with migration.connect() as c:
            transaction = c.begin()
            pg._run_alembic(c, "upgrade", "r4fq0047")
            transaction.rollback()
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            admit_model_risk_catalog(c)
            assert functions(c) == prior_functions
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r4fq0047")
        after = snapshot_data(admin)
        added = {"model_queue", "model_queue_recoveries"}
        assert after.keys() - before.keys() == added
        assert {k: v for k, v in after.items() if k in before} == before
        assert all(after[k] == [] for k in added)
        with admin.connect() as c:
            snapshot = model_queue_catalog_snapshot(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                MODEL_QUEUE_SECURITY_CONTRACT
            )
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "model_queue_catalog_sha256": catalog_fingerprint(snapshot),
                    "counts": {
                        k: len(v)
                        for k, v in snapshot["model_queue"].items()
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
        if not catalog_only:
            with admin.connect() as c:
                admit_model_queue_catalog(c)
            from tools.verification.model_queue_cases import verify as cases
            from tools.verification.research_trial_profiles import verify as profiles

            profiles(resources, MODEL_QUEUE_SECURITY_CONTRACT)
            prepared = cases(resources, output)
            from tools.verification.model_queue_capacity import verify as capacity

            capacity(resources, output, prepared)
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
                "tools.verification.model_queue_pg",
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
