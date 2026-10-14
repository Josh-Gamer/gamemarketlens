"""Isolated SC33 install, drift refusal, rollback and principal admission."""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.automatic_research_catalog import (
    AUTOMATIC_RESEARCH_SHA256,
    CONTRACT,
    admit_automatic_research_catalog,
    automatic_research_snapshot,
)
from game_market_intel.storage.postgresql.automatic_research_upgrade import install
from game_market_intel.storage.postgresql.competition_product_catalog import (
    admit_competition_product_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.research_trial_profiles import verify as verify_profiles


def verify(resources, output, *, capture=False):
    admin, _, url, roles, *_ = resources
    before = snapshot_data(admin)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.connect() as c:
            c.exec_driver_sql("GRANT SELECT ON gmi.daily_product_attempts TO PUBLIC")
            try:
                install(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Drifted SC32 accepted.")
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
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            tx = c.begin()
            install(c)
            tx.rollback()
            admit_competition_product_catalog(c)
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            if capture:
                with c.begin():
                    install(c)
            else:
                pg._run_alembic(c, "upgrade", "r6ar0064")
        after = snapshot_data(admin)
        assert all(
            after[name] == rows
            for name, rows in before.items()
            if name != "alembic_version"
        )
        assert all(not after[name] for name in after.keys() - before.keys())
        with admin.connect() as c:
            snapshot = automatic_research_snapshot(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == CONTRACT
        fingerprint = catalog_fingerprint(snapshot)
        result = dict(
            scope="preparation only" if capture else "SC32-to-SC33 migration",
            fingerprint=fingerprint,
            counts={
                k: len(v) for k, v in snapshot["catalog"].items() if isinstance(v, list)
            },
            relation_count=len(snapshot["relations"]),
            trigger_count=len(snapshot["triggers"]),
            rollback=True,
            business_data_unchanged=True,
            policy_seeded=False,
            production_sql=0,
            live_calls=0,
        )
        output.mkdir(parents=True, exist_ok=True)
        (output / "automatic-research-catalog.json").write_text(
            json.dumps(dict(result=result, snapshot=snapshot), indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(result), flush=True)
        if not capture:
            assert fingerprint == AUTOMATIC_RESEARCH_SHA256
            verify_profiles(resources, CONTRACT)
            for statement in (
                "GRANT SELECT ON gmi.automatic_research_plans TO PUBLIC",
                "GRANT EXECUTE ON FUNCTION gmi.automatic_product_original"
                "(uuid,uuid,text,text) TO gmi_authenticated_runtime",
                "ALTER TABLE gmi.daily_product_attempts "
                "DISABLE TRIGGER competition_product_budget_guard",
                "ALTER TABLE gmi.automatic_research_plans "
                "DISABLE TRIGGER automatic_research_parent_guard",
                "ALTER TABLE gmi.uniform_research_policies NO FORCE ROW LEVEL SECURITY",
            ):
                with admin.connect() as c:
                    c.exec_driver_sql(statement)
                    try:
                        admit_automatic_research_catalog(c)
                    except ValueError:
                        pass
                    else:
                        raise AssertionError("SC33 catalog drift accepted.")
                    c.rollback()
                    admit_automatic_research_catalog(c)
            assert snapshot_data(admin) == after
    finally:
        migration.dispose()
