"""Restricted task-PG translation migration, rollback and preserved-source proof."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.report_translation_catalog import (
    TRANSLATION_SECURITY_CONTRACT,
    translation_catalog_snapshot,
)
from game_market_intel.storage.postgresql.report_translation_schema import TABLES
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.discovery_alias_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]
CHANGED_FUNCTIONS = {
    "adopt_password_revalidation",
    "expand_password_revalidation",
    "adopt_password_absence",
    "security_contract_version",
}
FUNCTIONS_SQL = """
SELECT p.proname,oidvectortypes(p.proargtypes),pg_get_functiondef(p.oid)
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname='gmi' AND p.prokind='f'
ORDER BY p.proname,oidvectortypes(p.proargtypes)
"""


def functions(connection):
    return {
        (name, args): body
        for name, args, body in connection.execute(text(FUNCTIONS_SQL))
        if name not in CHANGED_FUNCTIONS
    }


def verify(resources, output):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    from tools.verification.report_translation_cases import prepare
    from tools.verification.report_translation_cases import verify as verify_cases

    prepared = prepare(resources)
    before = snapshot_data(admin)
    with admin.connect() as c:
        before_functions = functions(c)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        # First run rolls back the entire additive schema and version marker.
        with migration.connect() as c:
            transaction = c.begin()
            pg._run_alembic(c, "upgrade", "r9rt0038")
            marker = c.scalar(
                text(
                    "SELECT prosrc FROM pg_proc WHERE oid="
                    "to_regprocedure('gmi.security_contract_version()')"
                )
            )
            assert marker.strip() == f"SELECT '{TRANSLATION_SECURITY_CONTRACT}'::text"
            transaction.rollback()
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            assert functions(c) == before_functions
            assert c.scalar(
                text("SELECT version_num FROM public.gmi_alembic_version")
            ) == ("r8da0037")
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r9rt0038")
        after = snapshot_data(admin)
        for table in TABLES:
            assert after.pop(table) == []
        assert after == before
        with admin.connect() as c:
            after_functions = functions(c)
            assert all(
                after_functions[key] == body for key, body in before_functions.items()
            )
            snapshot = translation_catalog_snapshot(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                TRANSLATION_SECURITY_CONTRACT
            )
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "translation_catalog_sha256": catalog_fingerprint(snapshot),
                    "counts": {
                        key: len(value)
                        for key, value in snapshot["translation"].items()
                        if isinstance(value, list)
                    },
                    "restricted_migration_and_rollback": "passed",
                    "all_existing_data_and_source_functions_preserved": True,
                    "translation_permissions_seeded": False,
                    "real_provider_calls": 0,
                    "real_model_calls": 0,
                    "production_sql": 0,
                }
            ),
            flush=True,
        )
        from tools.verification.research_trial_profiles import verify as verify_profiles

        verify_profiles(resources, TRANSLATION_SECURITY_CONTRACT)
        verify_cases(resources, prepared)  # Behavior follows capability admission.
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
                "tools.verification.report_translation_pg",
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
