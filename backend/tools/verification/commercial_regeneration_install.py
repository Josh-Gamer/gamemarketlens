"""Reuse the exact catalog/rollback/conservation proof for SC53 to SC54."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from game_market_intel.storage.postgresql import (
    commercial_regeneration_catalog as target,
)
from game_market_intel.storage.postgresql import event_semantic_catalog as parent
from game_market_intel.storage.postgresql.commercial_regeneration_sql import TRANSFORMS
from game_market_intel.storage.postgresql.commercial_regeneration_upgrade import install
from tools.verification import event_semantic_install_postgresql as proof
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database


def verify(resources, output, *, capture):
    # Substitute only the successor identity/installer, not any proof assertion.
    with patch.multiple(
        proof,
        CONTRACT=target.CONTRACT,
        REVISION=target.REVISION,
        PREDECESSOR=parent.REVISION,
        TRANSFORMS=TRANSFORMS,
        install=install,
        admit_strategic_wait_catalog=parent.admit_event_semantic_catalog,
        admit_event_semantic_catalog=target.admit_commercial_regeneration_catalog,
    ):
        proof.verify(resources, output, capture=capture)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if not args.child:
        command = [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "tools.verification.commercial_regeneration_install",
            "--container",
            args.container,
            "--output",
            str(args.output),
            "--child",
        ]
        if args.capture:
            command.append("--capture")
        result = subprocess.run(
            command, cwd=root, env=build_offline_child_environment(root), timeout=240
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, root)
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output, capture=args.capture)


if __name__ == "__main__":
    main()
