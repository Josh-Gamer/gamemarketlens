"""SC44 restricted migration, catalog and sensitive-expiry proof; offline only."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql import (
    administration_freshness_catalog as target,
)
from game_market_intel.storage.postgresql.administration_freshness_upgrade import (
    install,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.durable_artwork_catalog import (
    admit_artwork_catalog,
)
from game_market_intel.storage.postgresql.news_product_catalog import admit_news_catalog
from game_market_intel.storage.postgresql.news_product_upgrade import (
    install as install_news,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.c_product_admission_pg import conserve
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


def verify(resources, output, *, calibrate):
    admin, _runtime, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )

    def predecessor(_resources, _output):
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6da0073")
            admit_artwork_catalog(c)

    try:
        proofs, *_ = prepare(
            resources, output / "foundation", schema_preparation=predecessor
        )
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
                install_news(c)
                admit_news_catalog(c)
                intermediate = function_inventory(c)
                install(c)
                full = target.freshness_snapshot(c)
                compact = target.freshness_snapshot(c, compact=True)
                current = function_inventory(c)
                assert current.keys() == intermediate.keys()
                changed = {
                    name for name in current if current[name] != intermediate[name]
                }
                expected = set(PASSWORD_HELPERS) | {
                    "read_administration_access(uuid,uuid)",
                    "security_contract_version()",
                }
                assert changed == expected, sorted(changed)
                assert all(
                    current[name][1:] == intermediate[name][1:] for name in current
                )
                created = current.keys() - previous.keys()
                removed = previous.keys() - current.keys()
                combined = {
                    name for name in previous if current[name] != previous[name]
                }
                assert not removed
                assert len(created) == 50, sorted(created)
                assert len(combined) == 59, sorted(combined)
                assert all(current[name][1:] == previous[name][1:] for name in previous)
                if not calibrate:
                    target.admit_freshness_catalog(c)
                trial.rollback()
            admit_artwork_catalog(c)
        assert snapshot_data(admin) == before
        captured = dict(
            full_sha256=catalog_fingerprint(full),
            compact_sha256=catalog_fingerprint(compact),
            changed_functions=sorted(changed),
            combined_from_revision="r6da0073",
            combined_created_functions=sorted(created),
            combined_replaced_functions=sorted(combined),
            existing_function_owners_acl_and_settings_unchanged=True,
            all_existing_rows_conserved_after_rollback=True,
            restricted_migration_login=True,
            production=False,
            live_calls=0,
        )
        write(output, "catalog.json", dict(full=full, compact=compact))
        write(output, "component.json", captured)
        if calibrate:
            print(json.dumps({"component_only": captured}), flush=True)
            return
        assert captured["full_sha256"] == target.FRESHNESS_SHA256
        assert captured["compact_sha256"] == target.FRESHNESS_COMPACT_SHA256
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", target.REVISION)
        conserve(before, snapshot_data(admin))
        captured["all_existing_fields_conserved_after_commit"] = True
        captured["five_new_tables_empty_and_c_inactive"] = True
        with migration.connect() as c:
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == target.REVISION
            )
            target.admit_freshness_catalog(c)
        from tools.verification.administration_freshness_cases import verify as cases

        passed = cases(resources, proofs)
        write(
            output,
            "result.json",
            dict(
                passed=passed,
                profile=target.CONTRACT,
                revision=target.REVISION,
                component=captured,
                live_calls=0,
                production=False,
            ),
        )
        print(json.dumps({"passed": passed, "revision": target.REVISION}), flush=True)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--calibrate", action="store_true")
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[2]
    if not args.child:
        command = [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "tools.verification.administration_freshness_pg",
            "--container",
            args.container,
            "--output",
            str(args.output),
            "--child",
        ]
        if args.calibrate:
            command.append("--calibrate")
        result = subprocess.run(
            command,
            cwd=backend,
            env=build_offline_child_environment(backend),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, backend)
    args.output.mkdir(exist_ok=False)
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        verify(resources, args.output, calibrate=args.calibrate)


if __name__ == "__main__":
    main()
