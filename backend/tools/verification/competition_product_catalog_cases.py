"""Offline SC32 installation, rollback and exact restricted-catalog checks."""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.competition_catalog import (
    admit_competition_catalog,
)
from game_market_intel.storage.postgresql.competition_product_catalog import (
    COMPETITION_PRODUCT_SHA256,
    admit_competition_product_catalog,
    competition_product_snapshot,
)
from game_market_intel.storage.postgresql.competition_product_upgrade import (
    CONTRACT,
    install,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.research_trial_profiles import verify as verify_profiles


def verify(resources, output, *, capture):
    admin, _, url, roles, *_ = resources
    before = snapshot_data(admin)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.connect() as c:
            admit_competition_catalog(c)
            c.exec_driver_sql(
                "GRANT SELECT ON gmi.competition_collection_control TO PUBLIC"
            )
            try:
                install(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Drifted SC31 accepted.")
            c.rollback()
            for enabled, active in ((True, 0), (False, 1)):
                c.execute(
                    text(
                        "INSERT INTO gmi.research_cost_control"
                        "(singleton,policy,enabled,limit_units,"
                        "max_active,active_count) "
                        "VALUES(1,'{}',:enabled,1000000,2,:active)"
                    ),
                    dict(enabled=enabled, active=active),
                )
                try:
                    install(c)
                except DBAPIError as exc:
                    assert exc.orig.sqlstate == "P0001"
                else:
                    raise AssertionError("Open admission or active work accepted.")
                c.rollback()
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            tx = c.begin()
            install(c)
            tx.rollback()
            admit_competition_catalog(c)
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM pg_proc p JOIN pg_namespace n "
                        "ON n.oid=p.pronamespace WHERE n.nspname='gmi' "
                        "AND p.proname='daily_product_deadline'"
                    )
                )
                == 0
            )
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            if capture:
                with c.begin():
                    install(c)
            else:
                pg._run_alembic(c, "upgrade", "r6bp0063")
        after = snapshot_data(admin)
        assert {k: v for k, v in after.items() if k != "alembic_version"} == {
            k: v for k, v in before.items() if k != "alembic_version"
        }
        with admin.connect() as c:
            snapshot = competition_product_snapshot(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == CONTRACT
        fingerprint = catalog_fingerprint(snapshot)
        if not capture:
            assert fingerprint == COMPETITION_PRODUCT_SHA256
            verify_profiles(resources, CONTRACT)
            for statement in (
                "GRANT EXECUTE ON FUNCTION "
                "gmi.read_competition_product_authority(uuid) TO PUBLIC",
                "GRANT EXECUTE ON FUNCTION "
                "gmi.daily_product_deadline(jsonb) TO gmi_authenticated_runtime",
                "ALTER TABLE gmi.daily_product_attempts "
                "DISABLE TRIGGER competition_product_budget_guard",
            ):
                with admin.connect() as c:
                    c.exec_driver_sql(statement)
                    try:
                        admit_competition_product_catalog(c)
                    except ValueError:
                        pass
                    else:
                        raise AssertionError(
                            "SC32 permission or trigger drift accepted."
                        )
                    c.rollback()
                    admit_competition_product_catalog(c)
            assert snapshot_data(admin) == after
        result = dict(
            scope="preparation only" if capture else "actual SC31-to-SC32 migration",
            fingerprint=fingerprint,
            counts={
                k: len(v) for k, v in snapshot["catalog"].items() if isinstance(v, list)
            },
            relation_count=len(snapshot["relations"]),
            trigger_count=len(snapshot["triggers"]),
            rollback=True,
            predecessor_drift_and_open_admission_refused=True,
            restricted_principals_and_drift_refusal=not capture,
            business_data_unchanged=True,
            candidate_plans_configured=False,
            production_sql=0,
            live_calls=0,
        )
        (output / "competition-product-catalog.json").write_text(
            json.dumps(dict(result=result, snapshot=snapshot), indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()
