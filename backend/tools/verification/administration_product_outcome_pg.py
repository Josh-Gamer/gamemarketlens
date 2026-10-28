"""Bounded SC44 PostgreSQL component proof for truthful saved-result notices."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.administration_freshness_catalog import (
    CONTRACT,
    REVISION,
    admit_freshness_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.administration_product_outcome_cases import verify
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database


def run(resources, output):
    admin, _runtime, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )

    def predecessor(_resources, _output):
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", REVISION)
            admit_freshness_catalog(c)

    try:
        proofs, *_ = prepare(
            resources, output / "foundation", schema_preparation=predecessor
        )
        result = verify(resources, migration, proofs)
        with admin.connect() as c:
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == CONTRACT
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == REVISION
            )
            try:
                admit_freshness_catalog(c)
            except ValueError:
                result["unfrozen_candidate_rejected_by_predecessor_gate"] = True
            else:
                raise AssertionError("Changed component falsely admitted as SC44.")
        (output / "result.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[2]
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.administration_product_outcome_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=backend,
            env=build_offline_child_environment(backend),
            timeout=300,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, backend)
    args.output.mkdir(exist_ok=False)
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        run(resources, args.output)


if __name__ == "__main__":
    main()
