"""Offline SC33 migration and real automatic product admission acceptance."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from functools import partial
from pathlib import Path

from tools.verification.automatic_plan_fixture import prepare
from tools.verification.automatic_research_catalog_cases import verify as catalog
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--report-custody", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.automatic_admission_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--capture"] if args.capture else []),
                *(["--report-custody"] if args.report_custody else []),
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
        attest_offline_cli_guards()
        selected_catalog = catalog
        if args.report_custody:
            from tools.verification.report_custody_catalog_cases import verify

            selected_catalog = verify
        prepared = prepare(
            resources,
            args.output,
            schema_preparation=partial(selected_catalog, capture=args.capture),
            approved_costs=not args.capture,
        )
        if not args.capture:
            from tools.verification.automatic_admission_cases import verify

            verify(resources, prepared, args.output)


if __name__ == "__main__":
    main()
