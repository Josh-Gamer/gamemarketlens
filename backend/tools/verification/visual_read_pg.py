"""SC12 restricted migration, rollback and image contention; offline task PG."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from functools import partial
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text

from game_market_intel.storage.postgresql.report_language_catalog import (
    LANGUAGE_SECURITY_CONTRACT,
    admit_language_catalog,
    language_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.visual_read_catalog import (
    VISUAL_READ_SECURITY_CONTRACT,
    admit_visual_read_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.joint_recovery_pg import functions
from tools.verification.native_identity_http import verify as verify_http
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.native_identity_pg import verify as bootstrap
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.provider_entry_parity_http import ParityFixtures
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_profiles import verify as profiles
from tools.verification.visual_read_http import verify as image_cases

BACKEND = Path(__file__).resolve().parents[2]
CHANGED = {
    "private_report_visual",
    "security_contract_version",
    "adopt_password_revalidation",
    "expand_password_revalidation",
    "adopt_password_absence",
}


def upgrade_populated(resources, output):
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r12lv0041")
        with admin.connect() as c:
            admit_language_catalog(c)
            old_functions = functions(c)
        before = snapshot_data(admin)
        with migration.connect() as c:
            tx = c.begin()
            pg._run_alembic(c, "upgrade", "r6vc0042")
            tx.rollback()
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            assert functions(c) == old_functions
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r12lv0041"
            )
            admit_language_catalog(c)
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6vc0042")
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            current = functions(c)
            assert current.keys() == old_functions.keys()
            changed = {
                name
                for (name, args), body in old_functions.items()
                if current[name, args] != body
            }
            assert changed == CHANGED, changed
            snapshot = language_catalog_snapshot(c)
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "visual_read_catalog_sha256": catalog_fingerprint(snapshot),
                    "restricted_migration_and_rollback": "passed",
                    "exact_five_function_delta": True,
                    "all_existing_data_preserved": True,
                    "production_sql": 0,
                    "real_provider_calls": 0,
                    "real_model_calls": 0,
                }
            ),
            flush=True,
        )
        with admin.connect() as c:
            admit_visual_read_catalog(c)
        profiles(resources, VISUAL_READ_SECURITY_CONTRACT)
    finally:
        migration.dispose()


def verify(resources, output, *, catalog_only):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    _, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r12lv0041")
    finally:
        migration.dispose()
    if catalog_only:
        upgrade_populated(resources, output)
        return
    profiles(resources, LANGUAGE_SECURITY_CONTRACT)
    # Populate reports, consumed grants and image bytes before rollback/upgrade.
    # The older native visual fixture lacks the now-required Q7889 claim.
    cases = partial(
        image_cases, upgrade_after_cache=partial(upgrade_populated, resources, output)
    )
    with (
        patch("tools.verification.native_identity_http.TrialFixtures", ParityFixtures),
        patch("tools.verification.native_visual_http.verify_visuals", cases),
    ):
        asyncio.run(verify_http(resources, visuals=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--catalog-only", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        command = [
            sys.executable,
            "-m",
            "tools.verification.visual_read_pg",
            "--container",
            args.container,
            "--output",
            str(args.output),
            "--child",
        ]
        if args.catalog_only:
            command.append("--catalog-only")
        result = subprocess.run(
            command,
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.output, catalog_only=args.catalog_only)


if __name__ == "__main__":
    main()
