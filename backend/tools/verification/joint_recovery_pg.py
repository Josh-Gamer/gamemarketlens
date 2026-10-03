"""Restricted SC9-to-SC10 migration, rollback and recovered research admission."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.joint_recovery_catalog import (
    JOINT_RECOVERY_SECURITY_CONTRACT,
    admit_joint_recovery_catalog,
)
from game_market_intel.storage.postgresql.report_translation_catalog import (
    translation_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.discovery_alias_pg import verify as bootstrap
from tools.verification.joint_recovery_cases import prepare, reproduce
from tools.verification.joint_recovery_cases import verify as cases
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.report_translation_pg import FUNCTIONS_SQL
from tools.verification.research_trial_profiles import verify as profiles

BACKEND = Path(__file__).resolve().parents[2]
CHANGED = {
    "joint_source_command",
    "security_contract_version",
    "adopt_password_revalidation",
    "expand_password_revalidation",
    "adopt_password_absence",
}


def functions(connection):
    return {
        (name, args): body
        for name, args, body in connection.execute(text(FUNCTIONS_SQL))
    }


def verify(resources, output, *, catalog_only):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r9rt0038")
        prepared = prepare(resources)
        reproduce(*prepared[:2])
        before = snapshot_data(admin)
        with admin.connect() as c:
            before_functions = functions(c)
            before_catalog = translation_catalog_snapshot(c)
        with migration.connect() as c:
            tx = c.begin()
            pg._run_alembic(c, "upgrade", "r10jr0039")
            tx.rollback()
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            assert functions(c) == before_functions
            assert translation_catalog_snapshot(c) == before_catalog
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r10jr0039")
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            after_functions = functions(c)
            assert after_functions.keys() == before_functions.keys()
            changed = {
                name
                for (name, args), body in before_functions.items()
                if after_functions[(name, args)] != body
            }
            assert changed == CHANGED
            snapshot = translation_catalog_snapshot(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                JOINT_RECOVERY_SECURITY_CONTRACT
            )
            revision = c.scalar(
                text("SELECT version_num FROM public.gmi_alembic_version")
            )
            assert revision == "r10jr0039"
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
        )
        (output / "predecessor-catalog.json").write_text(
            json.dumps(before_catalog, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "joint_recovery_catalog_sha256": catalog_fingerprint(snapshot),
                    "restricted_migration_and_rollback": "passed",
                    "changed_functions": sorted(changed),
                    "all_existing_rows_preserved": True,
                    "real_provider_calls": 0,
                    "real_model_calls": 0,
                    "production_sql": 0,
                }
            ),
            flush=True,
        )
        if not catalog_only:
            with admin.connect() as c:
                admit_joint_recovery_catalog(c)
            profiles(resources, JOINT_RECOVERY_SECURITY_CONTRACT)
            cases(resources, prepared)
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
                "tools.verification.joint_recovery_pg",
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
