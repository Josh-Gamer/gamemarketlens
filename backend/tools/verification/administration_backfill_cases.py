"""Native predecessor-history backfill, rollback and post-install continuity."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from pydantic import TypeAdapter
from sqlalchemy import text

from game_market_intel.administration_incidents import IncidentEvent
from game_market_intel.storage.postgresql import (
    administration_incident_backfill as history,
)
from game_market_intel.storage.postgresql import (
    administration_incident_upgrade as incidents,
)
from game_market_intel.storage.postgresql.administration_identity_upgrade import install
from game_market_intel.storage.postgresql.administration_incident_schema import TABLES
from game_market_intel.storage.postgresql.session_idle60_catalog import (
    admit_session_idle60_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.administration_incident_cases import isolate, rows, seed_product
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data


def seed(admin, owner):
    product, normal, research, translation, legacy = (uuid4() for _ in range(5))
    with admin.begin() as c:
        values = seed_product(c, owner, product)
        seed_product(c, owner, normal)
        now = datetime.now(UTC)
        state = json.loads(values["state"])
        state["closed_at"] = now.isoformat()
        for stage in state["stages"]:
            stage["state"] = "cancelled"
        c.execute(
            text(
                "INSERT INTO gmi.daily_product_events VALUES("
                ":owner,:product,2,'fence',CAST(:state AS jsonb),:stamp)"
            ),
            {**values, "state": json.dumps(state), "stamp": now},
        )
        for kind, operation, bound in (
            ("research", research, product),
            ("translation", translation, product),
            ("strategy", legacy, None),
        ):
            isolate(c, owner, kind, operation, bound)
        c.execute(
            text(
                "UPDATE gmi.model_risk_isolations SET resolved_at=:now "
                "WHERE operation_id=:op"
            ),
            dict(now=now, op=research),
        )
        c.execute(
            text(
                "INSERT INTO gmi.model_recovery_jobs(kind,operation_id,stage,"
                "owner_user_id,held_units,isolated_at,deadline,next_at) "
                "SELECT kind,operation_id,'extraction',owner_user_id,held_units,"
                "isolated_at,isolated_at+interval '24 hours',"
                "isolated_at+interval '60 seconds' "
                "FROM gmi.model_risk_isolations"
            ),
        )
        for finished in (True, False):
            c.execute(
                text(
                    "INSERT INTO gmi.model_recovery_checks VALUES("
                    ":lease,'research',:op,'extraction',:attempt,:start,:end,"
                    "CAST(:result AS jsonb),:finish)"
                ),
                dict(
                    lease=uuid4(),
                    op=research,
                    attempt=1 if finished else 2,
                    start=now - timedelta(seconds=3),
                    end=now + timedelta(seconds=30),
                    finish=now if finished else None,
                    result=json.dumps(
                        dict(
                            result="terminal_usage_missing",
                            observation={"private_marker": "PRIVATE"},
                        )
                    )
                    if finished
                    else None,
                ),
            )
        c.execute(
            text(
                "INSERT INTO gmi.model_cost_recoveries VALUES("
                "'research',:op,'extraction',:o,:hash,"
                '\'{"private_marker":"PRIVATE"}\',\'{"private_marker":"PRIVATE"}\','
                ":response,4,100,:stamp,:hash)"
            ),
            dict(
                op=research,
                o=owner,
                hash="c" * 64,
                response="resp_synthetic_" + uuid4().hex,
                stamp=now,
            ),
        )
    return product, normal, legacy, translation


def assert_no_temporary_authority(c):
    assert (
        c.scalar(
            text(
                "SELECT count(*) FROM pg_policy "
                "WHERE polname='administration_backfill_read'"
            )
        )
        == 0
    )
    assert (
        c.scalar(
            text(
                "SELECT has_function_privilege('gmi_schema_owner',:signature,'EXECUTE')"
            ),
            dict(signature="gmi." + history.APPEND),
        )
        is False
    )


def verify(resources, output):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r5si0056")
            admit_session_idle60_catalog(c)
        product, normal, legacy, translation = seed(admin, owners[0])
        before = snapshot_data(admin)
        # Real restricted migration principal; rollback includes all projections,
        # temporary policies/grants and trigger installation.
        with migration.connect() as c:
            tx = c.begin()
            install(c)
            incidents.install(c)
            assert_no_temporary_authority(c)
            tx.rollback()
            admit_session_idle60_catalog(c)
        assert snapshot_data(admin) == before
        started = datetime.now(UTC)
        with migration.begin() as c:
            install(c)
            incidents.install(c)
            assert_no_temporary_authority(c)
        after = snapshot_data(admin)
        assert {key: after[key] for key in before} == before
        items, events = rows(admin, TABLES[0]), rows(admin, TABLES[1])
        assert {i.subject_id for i in items} == {product, legacy}
        assert all(i.subject_id != normal for i in items)
        assert len(events) == 10
        assert sum(e.event == "verification_finished" for e in events) == 1
        assert sum(e.event == "execution_isolated" for e in events) == 3
        assert sum(e.event == "remote_status_known" for e in events) == 1
        snapshots = [e for e in events if e.event == "recovery_snapshot"]
        assert len(snapshots) == 3
        assert all(e.occurred_at >= started for e in snapshots)
        assert all(e.occurred_at < started for e in events if e not in snapshots)
        assert all("PRIVATE" not in json.dumps(e.facts) for e in events)
        parser = TypeAdapter(IncidentEvent)
        for event in events:
            parser.validate_json(
                json.dumps(
                    dict(
                        revision=event.revision,
                        event=event.event,
                        occurred_at=event.occurred_at.isoformat(),
                        recorded_at=event.recorded_at.isoformat(),
                        facts=event.facts,
                    )
                )
            )
        with migration.begin() as c:
            history.backfill(c)
            assert_no_temporary_authority(c)
        assert snapshot_data(admin) == after

        # Late known remote state is recorded once without creating a settlement.
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.model_risk_isolations "
                    "SET resolved_at=clock_timestamp() "
                    "WHERE operation_id=:op"
                ),
                dict(op=translation),
            )
            c.execute(
                text(
                    "UPDATE gmi.model_risk_isolations SET held_units=held_units "
                    "WHERE operation_id=:op"
                ),
                dict(op=translation),
            )
        final = rows(admin, TABLES[1])
        assert len(final) == len(events) + 1
        assert sum(e.event == "cost_settled" for e in final) == 1
        # Compare canonical whole-table snapshots rather than row-order assumptions.
        changed = snapshot_data(admin)
        for table in before:
            if table != "model_risk_isolations":
                assert changed[table] == before[table]
        with migration.begin() as c:
            history.backfill(c)
        assert snapshot_data(admin) == changed
        result = dict(
            historical_backfill_restricted_migration_and_rollback=True,
            historical_backfill_original_dates_and_explicit_snapshots=True,
            historical_backfill_private_fields_excluded=True,
            historical_backfill_unfinished_checks_excluded=True,
            historical_backfill_two_incidents_ten_events=True,
            historical_backfill_replay_no_write=True,
            historical_backfill_temporary_authority_removed=True,
            historical_backfill_late_remote_status_not_settlement=True,
            historical_backfill_sources_fees_and_ordinary_work_preserved=True,
            production_sql=0,
            live_provider_calls=0,
        )
        (output / "administration-backfill-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()
