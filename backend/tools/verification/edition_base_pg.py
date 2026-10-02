"""Isolated current-schema edition/base manifest and saved-export verification."""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
from pathlib import Path

from game_market_intel.storage.postgresql.preparation_visual_catalog import (
    admit_preparation_visual_catalog,
)
from tools.verification.native_identity_http import verify
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.preparation_visual_pg import verify as bootstrap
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
                "tools.verification.edition_base_pg",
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
        with resources[0].connect() as connection:
            admit_preparation_visual_catalog(connection)
        asyncio.run(verify(resources, visuals=True, edition=True))


if __name__ == "__main__":
    main()
