"""Restricted SC56-to-SC57 catalog, ACL, conservation and rollback proof."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text

from game_market_intel.storage.postgresql import password_probe_catalog as parent
from game_market_intel.storage.postgresql import (
    saved_image_read_catalog,
    visual_catalog,
)
from game_market_intel.storage.postgresql import saved_read_lock_catalog as target
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_read_lock_definitions import (
    CHANGED,
    GUARD,
    HELPERS,
)
from game_market_intel.storage.postgresql.saved_read_lock_upgrade import install
from tools.verification import event_semantic_install_postgresql as proof
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.saved_read_policy_cases import verify as verify_policies


def verify(resources, output, *, capture):
    owner = "gmi_password_function_owner"
    added = {}
    for signature in HELPERS:
        acl = f"{owner}=X/{owner}"
        if signature == GUARD:
            acl += f",gmi_auth_function_owner=X/{owner}"
            acl += f",gmi_authenticated_runtime=X/{owner}"
        added[signature] = dict(
            signature=signature,
            owner=owner,
            acl="{" + acl + "}",
            definer=True,
            configuration=["search_path=pg_catalog, gmi, pg_temp"],
            runtime=signature == GUARD,
            operator=False,
        )

    def install_and_capture(connection):
        install(connection)
        visual = connection.execute(
            text(visual_catalog.ARTWORK_SQL),
            {
                "tables": [visual_catalog.VISUAL_TABLE],
                "functions": sorted(visual_catalog.ARTWORK_FUNCTIONS),
            },
        ).scalar_one()
        proof.save(
            output,
            "reader-catalogs.json",
            dict(
                visual=catalog_fingerprint(visual),
                saved_image=catalog_fingerprint(
                    saved_image_read_catalog.snapshot(connection)
                ),
            ),
        )

    fixture = None
    prepare = proof.prepare

    def prepare_and_retain(*args, **kwargs):
        nonlocal fixture
        fixture = prepare(*args, **kwargs)
        return fixture

    with patch.multiple(
        proof,
        prepare=prepare_and_retain,
        CONTRACT=target.CONTRACT,
        REVISION=target.REVISION,
        PREDECESSOR=parent.REVISION,
        TRANSFORMS=dict.fromkeys(CHANGED),
        install=install_and_capture,
        admit_strategic_wait_catalog=parent.admit_password_probe_catalog,
        admit_event_semantic_catalog=target.admit_saved_read_catalog,
    ):
        proof.verify(
            resources,
            output,
            capture=capture,
            added_functions=added,
            policy_change=verify_policies,
        )
    if not capture:
        from tools.verification.saved_read_workflow_cases import verify as readers

        assert fixture is not None
        proof.save(output, "reader-workflows.json", readers(resources, fixture))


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
            "tools.verification.saved_read_install_postgresql",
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
