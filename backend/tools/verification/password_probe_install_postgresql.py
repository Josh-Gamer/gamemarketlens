"""Restricted SC55-to-SC56 catalog, ACL, conservation and rollback proof."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from game_market_intel.storage.postgresql import password_probe_catalog as target
from game_market_intel.storage.postgresql import root_wait_catalog as parent
from game_market_intel.storage.postgresql.password_probe_read import BASIS, PROBE
from game_market_intel.storage.postgresql.password_probe_upgrade import install
from tools.verification import event_semantic_install_postgresql as proof
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.password_probe_cases import verify as verify_cases
from tools.verification.r6_browser_database import database


def verify(resources, output, *, capture):
    # Existing complete-function/ACL/data and exact rollback assertions remain.
    helper = dict(
        signature=BASIS,
        owner="gmi_password_function_owner",
        acl="{gmi_password_function_owner=X/gmi_password_function_owner}",
        definer=True,
        configuration=["search_path=pg_catalog, gmi, pg_temp"],
        runtime=False,
        operator=False,
    )
    original_prepare = proof.prepare
    prepared = []

    def prepare_fixture(*args, **kwargs):
        result = original_prepare(*args, **kwargs)
        prepared.append(result)
        return result

    with patch.multiple(
        proof,
        prepare=prepare_fixture,
        CONTRACT=target.CONTRACT,
        REVISION=target.REVISION,
        PREDECESSOR=parent.REVISION,
        TRANSFORMS={PROBE: None},
        install=install,
        admit_strategic_wait_catalog=parent.admit_root_wait_catalog,
        admit_event_semantic_catalog=target.admit_password_probe_catalog,
    ):
        proof.verify(
            resources, output, capture=capture, added_functions={BASIS: helper}
        )
    if not capture:
        assert len(prepared) == 1
        proof.save(output, "probe-cases.json", verify_cases(resources, prepared[0][0]))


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
            "tools.verification.password_probe_install_postgresql",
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
