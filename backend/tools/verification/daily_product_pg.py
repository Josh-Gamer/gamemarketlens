"""Restricted SC21 migration and daily-product transaction acceptance.

Only fresh labelled synthetic PostgreSQL 18.6 clusters are used. Catalog capture
is an explicit preparation mode, never a runtime fallback or product acceptance.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.daily_product_catalog import (
    TABLES,
    daily_product_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_recovery_pg import verify as bootstrap
from tools.verification.daily_product_cases import verify as cases
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.report_translation_cases import prepare

BACKEND = Path(__file__).resolve().parents[2]


def install(connection):
    pg._run_alembic(connection, "upgrade", "r1dp0052")


def verify(
    resources,
    output,
    *,
    catalog_only=False,
    settlement_first=False,
    operations_only=False,
):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, _, _, owners = resources
    # The session fixture uses the independently bound synthetic identities.
    # Bootstrap retains r6 subjects; bind only these three fresh local fixtures
    # before the real password guard and sign-in gateway validate their sessions.
    with admin.begin() as c:
        for index, owner in enumerate(owners):
            c.execute(
                text("UPDATE gmi.external_identities SET subject=:s WHERE user_id=:o"),
                {"s": "auth0|independent-" + str(931 + index), "o": owner},
            )
    proofs, originals = prepare(resources)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        before = snapshot_data(admin)
        with migration.connect() as c:
            transaction = c.begin()
            install(c)
            transaction.rollback()
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            assert (
                c.scalar(
                    text(
                        "SELECT to_regprocedure("
                        "'gmi.daily_product_attempt_immutable()')"
                    )
                )
                is None
            )
        with migration.connect() as c:
            install(c)
        after = snapshot_data(admin)
        assert {
            key: value for key, value in after.items() if key not in TABLES
        } == before
        assert after["daily_product_control"] == [
            {"singleton": 1, "active_version": None}
        ]
        assert all(
            not after[name] for name in TABLES if name != "daily_product_control"
        )
        with admin.connect() as c:
            catalog = daily_product_snapshot(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                "gml-security-v21-daily-product"
            )
            assert c.scalar(
                text("SELECT version_num FROM public.gmi_alembic_version")
            ) == ("r1dp0052")
        (output / "daily-catalog.json").write_text(
            json.dumps(catalog, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "migration_rollback": True,
                    "catalog_sha256": catalog_fingerprint(catalog),
                    "existing_data_preserved": True,
                    "public_parameters_activated": False,
                    "production_sql": 0,
                    "live_calls": 0,
                }
            ),
            flush=True,
        )
        if catalog_only:
            return proofs, originals
        if not catalog_only:
            from tools.verification.research_trial_profiles import verify as profiles

            profiles(resources, "gml-security-v21-daily-product")
            cases(resources, proofs, output)
            from tools.verification.daily_product_binding_cases import (
                verify as binding_cases,
            )

            binding_cases(resources, proofs, output)
            from tools.verification.daily_product_operation_cases import (
                verify as operation_cases,
            )

            operation_cases(resources, proofs, output)
            from tools.verification.daily_product_lock_cases import verify as lock_cases

            lock_cases(resources, proofs, output)
            from tools.verification.daily_product_auth_lock_cases import (
                verify as auth_lock_cases,
            )

            auth_lock_cases(resources, proofs, output)
            if operations_only:
                return
            from tools.verification.daily_product_abandonment_cases import (
                verify as abandonment_cases,
            )

            current_proofs, retained, plan, prior_strategy = abandonment_cases(
                resources, proofs, originals, output
            )
            from tools.verification.daily_product_expiry_cases import (
                verify as expiry_cases,
            )

            closed_cases = expiry_cases(resources, current_proofs, output)
            from tools.verification.daily_product_late_cases import verify as late_cases

            late_cases(resources, closed_cases, output)
            from tools.verification.daily_product_late_children import (
                verify as late_children,
            )

            late_children(
                resources,
                current_proofs,
                retained,
                plan,
                prior_strategy,
                originals,
                output,
                settlement_first=settlement_first,
            )
            if settlement_first:
                from tools.verification.daily_product_close_cases import verify_research

                verify_research(resources, current_proofs, output)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--catalog-only", action="store_true")
    modes.add_argument("--operations-only", action="store_true")
    modes.add_argument("--settlement-first", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.daily_product_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--catalog-only"] if args.catalog_only else []),
                *(["--operations-only"] if args.operations_only else []),
                *(["--settlement-first"] if args.settlement_first else []),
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
        verify(
            resources,
            args.output,
            catalog_only=args.catalog_only,
            operations_only=args.operations_only,
            settlement_first=args.settlement_first,
        )


if __name__ == "__main__":
    main()
