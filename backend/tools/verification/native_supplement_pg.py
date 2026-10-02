"""Native C17 HTTP/save/readback against a fresh, isolated current-schema task PG."""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
from pathlib import Path

from tools.verification.native_identity_http import verify as verify_http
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
                "tools.verification.native_supplement_pg",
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
        asyncio.run(verify_http(resources, supplement=True))
    print("Native supplement PG: PASS; live source/model calls=0; production SQL=0")


if __name__ == "__main__":
    main()
