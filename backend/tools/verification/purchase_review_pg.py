"""Current-schema, isolated purchase scope/save round trip with no live providers."""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
from pathlib import Path

from game_market_intel.storage.postgresql.report_language_catalog import (
    admit_language_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_http import verify as verify_http
from tools.verification.native_identity_pg import verify as bootstrap
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]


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
                "tools.verification.purchase_review_pg",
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
        bootstrap(resources, args.output, catalog_only=True)
        admin, _, url, roles, *_ = resources
        migration = pg.create_postgresql_engine(
            pg._role_specific_url(url, pg._principal(roles, "migration"))
        )
        try:
            with migration.connect() as connection:
                pg._run_alembic(connection, "upgrade", "r12lv0041")
            with admin.connect() as connection:
                admit_language_catalog(connection)
            asyncio.run(
                verify_http(resources, visuals=True, edition=True, purchase=True)
            )
        finally:
            migration.dispose()


if __name__ == "__main__":
    main()
