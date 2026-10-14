"""Isolated SC34 capture/migration with unchanged historical custody and ACLs."""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.automatic_research_catalog import (
    admit_automatic_research_catalog,
)
from game_market_intel.storage.postgresql.report_custody_catalog import (
    CONTRACT,
    REPORT_CUSTODY_SHA256,
    REVISION,
    admit_report_custody_catalog,
    report_custody_snapshot,
)
from game_market_intel.storage.postgresql.report_custody_upgrade import install
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_image_read_catalog import (
    snapshot as image_read_snapshot,
)
from game_market_intel.storage.postgresql.visual_catalog import visual_catalog_snapshot
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.research_trial_profiles import verify as verify_profiles


def verify(resources, output, *, capture=False):
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6ar0064")
        before = snapshot_data(admin)
        with admin.connect() as c:
            old_acl = c.execute(
                text(
                    "SELECT p.proname,p.proacl,p.proowner FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid=p.pronamespace "
                    "WHERE n.nspname='gmi' ORDER BY p.oid"
                )
            ).all()
            c.exec_driver_sql("GRANT SELECT ON gmi.daily_product_attempts TO PUBLIC")
            try:
                install(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Drifted predecessor accepted.")
            c.rollback()
            for enabled, active in ((True, 0), (False, 1)):
                c.execute(
                    text(
                        "UPDATE gmi.research_cost_control "
                        "SET enabled=:enabled,active_count=:active"
                    ),
                    dict(enabled=enabled, active=active),
                )
                try:
                    install(c)
                except DBAPIError as exc:
                    assert exc.orig.sqlstate == "P0001"
                else:
                    raise AssertionError("Open admission or active execution accepted.")
                c.rollback()
        with migration.connect() as c:
            tx = c.begin()
            install(c)
            tx.rollback()
            admit_automatic_research_catalog(c)
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            if capture:
                with c.begin():
                    install(c)
            else:
                pg._run_alembic(c, "upgrade", REVISION)
        after = snapshot_data(admin)
        assert before.keys() == after.keys()
        assert all(
            after[name] == rows
            for name, rows in before.items()
            if name != "alembic_version"
        )
        with admin.connect() as c:
            snapshot = report_custody_snapshot(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == CONTRACT
            acl = c.execute(
                text(
                    "SELECT p.proname,p.proacl,p.proowner FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid=p.pronamespace "
                    "WHERE n.nspname='gmi' ORDER BY p.oid"
                )
            ).all()
            assert acl[: len(old_acl)] == old_acl
            assert len(acl) == len(old_acl) + 1
            fingerprint = catalog_fingerprint(snapshot)
            result = dict(
                scope="capture only" if capture else "SC33-to-SC34 migration",
                fingerprint=fingerprint,
                visual_sha256=catalog_fingerprint(visual_catalog_snapshot(c)),
                image_read_sha256=catalog_fingerprint(image_read_snapshot(c)),
                counts={
                    k: len(v)
                    for k, v in snapshot["catalog"].items()
                    if isinstance(v, list)
                },
                relation_count=len(snapshot["relations"]),
                trigger_count=len(snapshot["triggers"]),
                rollback=True,
                historical_rows_unchanged=True,
                existing_acl_unchanged=True,
                added_internal_functions=1,
                policy_seeded=False,
                production_sql=0,
                live_calls=0,
            )
        output.mkdir(parents=True, exist_ok=True)
        (output / "report-custody-catalog.json").write_text(
            json.dumps(dict(result=result, snapshot=snapshot), indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(result), flush=True)
        if not capture:
            assert fingerprint == REPORT_CUSTODY_SHA256
            verify_profiles(resources, CONTRACT)
            for statement in (
                "GRANT SELECT ON gmi.saved_report_visual_admissions TO PUBLIC",
                "ALTER TABLE gmi.saved_report_visual_admissions "
                "DROP CONSTRAINT saved_visual_custody_version",
                "ALTER TABLE gmi.competition_collection_artifacts "
                "NO FORCE ROW LEVEL SECURITY",
                "ALTER TABLE gmi.daily_product_attempts "
                "DISABLE TRIGGER competition_product_budget_guard",
            ):
                with admin.connect() as c:
                    c.exec_driver_sql(statement)
                    try:
                        admit_report_custody_catalog(c)
                    except ValueError:
                        pass
                    else:
                        raise AssertionError("Successor drift accepted.")
                    c.rollback()
                    admit_report_custody_catalog(c)
            assert snapshot_data(admin) == after
    finally:
        migration.dispose()
