"""Restricted SC44-to-SC45 capture and rollback proof; never a runtime bypass."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql import product_outcome_catalog as target
from game_market_intel.storage.postgresql.administration_freshness_catalog import (
    REVISION as PREDECESSOR_REVISION,
)
from game_market_intel.storage.postgresql.administration_freshness_catalog import (
    admit_freshness_catalog,
)
from game_market_intel.storage.postgresql.administration_product_outcome_schema import (
    FUNCTIONS,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.product_evidence_refusal_schema import (
    IMMUTABLE_SIGNATURE,
    REQUIRE_SIGNATURE,
)
from game_market_intel.storage.postgresql.product_outcome_upgrade import install
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.product_jobs_pg import function_inventory
from tools.verification.r6_browser_database import database


def write(output, name, value):
    (output / name).write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def verify(resources, output):
    admin, _runtime, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )

    def predecessor(_resources, _output):
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", PREDECESSOR_REVISION)
            admit_freshness_catalog(c)

    try:
        prepare(resources, output / "foundation", schema_preparation=predecessor)
        before = snapshot_data(admin)
        with admin.connect() as c:
            previous = function_inventory(c)
        with migration.connect() as c:
            assert c.scalar(text("SELECT session_user=current_user")) is True
            assert (
                c.scalar(
                    text("SELECT rolsuper FROM pg_roles WHERE rolname=session_user")
                )
                is False
            )
            c.rollback()
            with c.begin() as trial:
                install(c)
                full = target.product_outcome_snapshot(c)
                compact = target.product_outcome_snapshot(c, compact=True)
                current = function_inventory(c)
                assert current.keys() - previous.keys() == {REQUIRE_SIGNATURE}
                assert not previous.keys() - current.keys()
                changed = {name for name in previous if current[name] != previous[name]}
                expected = (
                    set(PASSWORD_HELPERS)
                    | {name for name, _ in FUNCTIONS}
                    | {IMMUTABLE_SIGNATURE, "security_contract_version()"}
                )
                assert changed == expected, sorted(changed)
                assert all(current[name][1:] == previous[name][1:] for name in previous)
                assert (
                    f"SELECT '{target.CONTRACT}'::text"
                    in current["security_contract_version()"][0]
                )
                assert (
                    c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                    == PREDECESSOR_REVISION
                )
                trial.rollback()
            admit_freshness_catalog(c)
        assert snapshot_data(admin) == before
        captured = dict(
            full_sha256=catalog_fingerprint(full),
            compact_sha256=catalog_fingerprint(compact),
            changed_functions=sorted(changed),
            created_functions=[REQUIRE_SIGNATURE],
            existing_function_owners_acl_and_settings_unchanged=True,
            all_existing_rows_conserved_after_rollback=True,
            restricted_migration_login=True,
            component_only=True,
            runtime_and_durable_refusal_verified=False,
            production=False,
            live_calls=0,
        )
        write(output, "catalog.json", dict(full=full, compact=compact))
        write(output, "component.json", captured)
        print(json.dumps(captured), flush=True)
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
        completed = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.product_outcome_pg",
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
        raise SystemExit(completed.returncode)
    assert_canonical_offline_child_environment(os.environ, backend)
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()
