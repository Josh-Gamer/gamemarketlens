"""Isolated native-source migration and catalog verification on PostgreSQL 18.6."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from alembic import command
from game_market_intel.storage.postgresql.issuer_cutover import (
    PLAN_ATTRIBUTE,
    IssuerCutoverPlan,
    review_issuer_inventory,
)
from game_market_intel.storage.postgresql.native_identity_catalog import (
    native_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.visual_cache_schema import (
    upgrade_visual_cache_schema,
)
from game_market_intel.storage.postgresql.visual_schema import install_visual_schema
from tools.verification import postgresql_foundation as pg
from tools.verification.issuer_cutover_pg import NEW
from tools.verification.native_identity_http import verify as verify_http
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.password_revalidation_cases import CONFIG, ISSUER
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_profiles import verify as verify_profiles

BACKEND = Path(__file__).resolve().parents[2]


def snapshot_data(admin):
    """Preserve every row and field with one data round trip, not one per table."""
    with admin.connect() as c:
        tables = c.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname='gmi'")
        ).all()
        if not tables:
            return {}
        quote = c.dialect.identifier_preparer.quote
        statements = [
            f"SELECT :table_{index}, "
            "COALESCE(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)::text),'[]'::jsonb) "
            f"FROM gmi.{quote(table)} t"
            for index, table in enumerate(tables)
        ]
        parameters = {f"table_{index}": table for index, table in enumerate(tables)}
        return dict(c.execute(text(" UNION ALL ".join(statements)), parameters).all())


def verify(resources, output, *, catalog_only):
    admin, _, url, roles, _, _, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.begin() as c:
            install_visual_schema(c)
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r4tr0029")
        with migration.begin() as c:
            upgrade_visual_cache_schema(c)
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r4pa0030")
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.authentication_control_state "
                    "SET registration_enabled=false,version=2,changed_by=:o,"
                    "changed_at=clock_timestamp(),"
                    "change_reason='synthetic native source'"
                ),
                {"o": owners[0]},
            )
        for index, owner in enumerate(owners, 1):
            fixture = pg._report_fixture(
                owner, f"report-{index:012x}", pg._PUBLICATION_OPERATION
            )
            with Session(admin) as session, session.begin():
                pg._report_insert(session, fixture)
        with migration.connect() as c:
            inventory = review_issuer_inventory(c, ISSUER)
            c.rollback()
            config = pg._alembic_config(c)
            config.attributes[PLAN_ATTRIBUTE] = IssuerCutoverPlan(
                ISSUER,
                NEW,
                CONFIG.tenant,
                CONFIG.connection_id,
                ORIGIN,
                inventory,
                True,
            )
            command.upgrade(config, "r5ic0031")
        before = snapshot_data(admin)
        with migration.connect() as c:
            command.upgrade(pg._alembic_config(c), "r4ni0032")
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            snapshot = native_catalog_snapshot(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                "gml-security-v4-native"
            )
            assert c.scalar(
                text("SELECT version_num FROM public.gmi_alembic_version")
            ) == ("r4ni0032")
        output.mkdir(parents=True)
        (output / "catalog.json").write_text(
            json.dumps(snapshot, indent=2), encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "catalog_sha256": catalog_fingerprint(snapshot),
                    "migration": "r4ni0032",
                    "all_existing_rows_preserved": True,
                    "private_counts": {
                        key: len(value)
                        for key, value in snapshot["private"].items()
                        if isinstance(value, list)
                    },
                    "production_sql": 0,
                    "real_provider_calls": 0,
                    "real_model_calls": 0,
                }
            ),
            flush=True,
        )
        if not catalog_only:
            verify_profiles(resources, "gml-security-v4-native")
            asyncio.run(verify_http(resources))
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--catalog-only", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.verification.native_identity_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--catalog-only"] if args.catalog_only else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=180,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.output, catalog_only=args.catalog_only)


if __name__ == "__main__":
    main()
