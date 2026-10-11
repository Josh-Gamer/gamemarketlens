"""Offline controlled-policy component proof; production activation remains separate."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from game_market_intel.storage.postgresql.administration_catalog import (
    REVISION,
    admit_administration_catalog,
)
from game_market_intel.storage.postgresql.administration_principal import RUNTIME
from game_market_intel.storage.postgresql.controlled_policy_catalog import (
    controlled_policy_snapshot,
)
from game_market_intel.storage.postgresql.controlled_policy_migration import (
    install_successor,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import controlled_policy_catalog_cases
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, *, capture=False):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.begin() as c:
            c.exec_driver_sql(
                f"CREATE ROLE {RUNTIME} NOLOGIN NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
        with migration.begin() as c:
            pg._run_alembic(c, "upgrade", REVISION)
            admit_administration_catalog(c)
        if capture:
            with migration.begin() as c:
                install_successor(c)
            with admin.connect() as c:
                snapshot = controlled_policy_snapshot(c)
            result = dict(
                scope="isolated preparation; NOT migration acceptance",
                fingerprint=catalog_fingerprint(snapshot),
                snapshot=snapshot,
            )
            (output / "controlled-policy-capture.json").write_text(
                json.dumps(result, indent=2) + "\n", encoding="utf-8"
            )
            print(
                json.dumps(
                    dict(
                        scope=result["scope"],
                        fingerprint=result["fingerprint"],
                        counts={
                            key: len(value)
                            for key, value in snapshot["catalog"].items()
                            if isinstance(value, list)
                        },
                    )
                ),
                flush=True,
            )
            return
        result = controlled_policy_catalog_cases.verify(resources, migration)
        (output / "controlled-policy-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    if not args.child:
        completed = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.controlled_policy_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                *(["--capture"] if args.capture else []),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
            check=False,
        )
        raise SystemExit(completed.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert args.output.is_absolute() and not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(resources, args.output, capture=args.capture)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        chain = []
        current = error
        while current is not None and len(chain) < 5:
            frames = []
            trace = current.__traceback__
            while trace is not None:
                code = trace.tb_frame.f_code
                frames.append(
                    [Path(code.co_filename).name, code.co_name, trace.tb_lineno]
                )
                trace = trace.tb_next
            chain.append(
                dict(
                    failure=type(current).__name__,
                    sqlstate=getattr(getattr(current, "orig", None), "sqlstate", None),
                    frames=frames,
                )
            )
            current = current.__cause__ or current.__context__
        print(json.dumps(dict(failure_chain=chain)), flush=True)
        raise SystemExit(1) from None
