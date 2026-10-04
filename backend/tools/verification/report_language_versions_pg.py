"""Restricted language migration and rollback; synthetic loopback PostgreSQL only."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.report_language_catalog import (
    LANGUAGE_SECURITY_CONTRACT,
    admit_language_catalog,
    language_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.joint_recovery_pg import functions
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.report_language_history_cases import verify as history_cases
from tools.verification.report_language_version_cases import prepare
from tools.verification.report_language_version_cases import verify as cases
from tools.verification.research_trial_profiles import verify as profiles
from tools.verification.test_account_pg import verify as bootstrap

BACKEND = Path(__file__).resolve().parents[2]
CHANGED = {
    "security_contract_version",
    "adopt_password_revalidation",
    "expand_password_revalidation",
    "adopt_password_absence",
}


def verify(resources, output):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    prepared = prepare(resources)
    before = snapshot_data(admin)
    with admin.connect() as c:
        prior_functions = functions(c)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            tx = c.begin()
            pg._run_alembic(c, "upgrade", "r12lv0041")
            tx.rollback()
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            assert functions(c) == prior_functions
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r11tp0040"
            )
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r12lv0041")
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            current = functions(c)
            changed = {
                name
                for (name, args), body in prior_functions.items()
                if current[(name, args)] != body
            }
            assert changed == CHANGED
            assert (
                c.scalar(text("SELECT gmi.security_contract_version()"))
                == LANGUAGE_SECURITY_CONTRACT
            )
            snapshot = language_catalog_snapshot(c)
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "language_catalog_sha256": catalog_fingerprint(snapshot),
                    "restricted_migration_and_rollback": "passed",
                    "all_existing_data_preserved": True,
                    "unchanged_legacy_translation_functions": True,
                    "production_sql": 0,
                    "real_provider_calls": 0,
                    "real_model_calls": 0,
                }
            ),
            flush=True,
        )
        with admin.connect() as c:
            admit_language_catalog(c)
        profiles(resources, LANGUAGE_SECURITY_CONTRACT)
        history_cases(resources, prepared)
        cases(resources, prepared)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.verification.report_language_versions_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=180,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.output)


if __name__ == "__main__":
    main()
