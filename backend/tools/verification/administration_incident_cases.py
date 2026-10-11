"""Synthetic native incident projection; never fee/provider recovery evidence."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import (
    DailyWindow,
    ProductAttempt,
    StageCharge,
)
from game_market_intel.storage.postgresql.administration_incident_schema import TABLES
from tools.verification import administration_identity_cases as identity

ACK = text(
    "SELECT gmi.acknowledge_administration_incident"
    "(:owner,:incident,:revision,:request)"
)


def rows(admin, table):
    with admin.connect() as c:
        return c.execute(text(f"SELECT * FROM gmi.{table}")).all()


def seed_product(c, owner, product):
    stamp = datetime.now(UTC)
    attempt = ProductAttempt(
        owner_user_id=owner,
        attempt_id=product,
        request_sha256="a" * 64,
        policy_version="synthetic-incident",
        kind="report",
        window=DailyWindow.containing(stamp),
        created_at=stamp,
        stages=tuple(
            StageCharge(stage=stage, state="planned", reserved_units=100)
            for stage in ("extraction", "synthesis")
        ),
    )
    values = dict(
        owner=owner,
        product=product,
        day=stamp.date(),
        state=attempt.model_dump_json(),
        stamp=stamp,
        usage=json.dumps(
            dict(owner_user_id=str(owner), window=dict(day=stamp.date().isoformat()))
        ),
    )
    c.execute(
        text(
            "INSERT INTO gmi.daily_product_days "
            "VALUES(:owner,:day,CAST(:usage AS jsonb)) "
            "ON CONFLICT DO NOTHING"
        ),
        values,
    )
    c.execute(
        text(
            "INSERT INTO gmi.daily_product_attempts VALUES("
            ":owner,:product,:day,1,CAST(:state AS jsonb),:stamp,:stamp)"
        ),
        values,
    )
    c.execute(
        text(
            "INSERT INTO gmi.daily_product_events VALUES("
            ":owner,:product,1,'reserve',CAST(:state AS jsonb),:stamp)"
        ),
        values,
    )
    return values


def isolate(c, owner, kind, operation, product=None):
    if product is not None:
        c.execute(
            text(
                "INSERT INTO gmi.daily_product_operations"
                "(owner_user_id,attempt_id,kind,operation_id) VALUES(:o,:p,:k,:op)"
            ),
            dict(o=owner, p=product, k=kind, op=operation),
        )
    c.execute(
        text(
            "INSERT INTO gmi.research_cost_owners(owner_user_id,limit_units,max_active)"
            " VALUES(:o,1000000,1) ON CONFLICT DO NOTHING"
        ),
        dict(o=owner),
    )
    c.execute(
        text(
            "INSERT INTO gmi.model_risk_isolations(kind,operation_id,owner_user_id,"
            "stages,prior_state_sha256,held_units,isolated_at)"
            " VALUES(:k,:op,:o,ARRAY['extraction'],:hash,100,"
            "clock_timestamp()-interval '2 days')"
        ),
        dict(k=kind, op=operation, o=owner, hash="b" * 64),
    )


def incident(admin, owner, scope, subject):
    with admin.connect() as c:
        return c.execute(
            text(
                "SELECT incident_id,revision FROM gmi.administration_incidents "
                "WHERE owner_user_id=:o AND scope=:s AND subject_id=:id"
            ),
            dict(o=owner, s=scope, id=subject),
        ).one()


def verify(resources, proofs, ordinary):
    admin, runtime, *_ = resources
    actor = proofs[0]
    product, operation, second_operation, legacy = (uuid4() for _ in range(4))
    with admin.begin() as c:
        values = seed_product(c, ordinary.owner, product)
        assert c.scalar(text("SELECT count(*) FROM gmi.administration_incidents")) == 0
        isolate(c, ordinary.owner, "research", operation, product)
        isolate(c, ordinary.owner, "translation", second_operation, product)
        isolate(c, ordinary.owner, "strategy", legacy)
    item, revision = incident(admin, ordinary.owner, "product", product)
    assert revision == 2 and len(rows(admin, TABLES[0])) == 2
    before_money = rows(admin, "research_cost_owners")
    params = dict(owner=actor.owner, incident=item, revision=revision, request=uuid4())
    # Ordinary owner cannot acknowledge even their own incident.
    identity.refused(
        runtime.operator_engine, ordinary, ACK, {**params, "owner": ordinary.owner}
    )
    first = identity.invoke(runtime.operator_engine, actor, ACK, params)
    assert first == dict(incident_id=str(item), acknowledged_revision=2)
    markers = rows(admin, TABLES[2])
    assert identity.invoke(runtime.operator_engine, actor, ACK, params) == first
    assert rows(admin, TABLES[2]) == markers
    identity.refused(runtime.operator_engine, actor, ACK, {**params, "revision": 1})
    identity.refused(
        runtime.operator_engine,
        actor,
        ACK,
        {**params, "revision": 999, "request": uuid4()},
    )
    identity.refused(
        runtime.operator_engine,
        actor,
        ACK,
        {**params, "incident": uuid4(), "request": uuid4()},
    )

    # Observe an old revision while an event append holds the incident row.
    # It must not wait on target-owner/global/incident execution locks.
    with ThreadPoolExecutor(max_workers=1) as pool, admin.connect() as c:
        tx = c.begin()
        c.execute(text("SELECT 1 FROM gmi.research_cost_control FOR UPDATE"))
        c.execute(
            text("SELECT user_id FROM gmi.users WHERE user_id=:o FOR UPDATE"),
            dict(o=ordinary.owner),
        )
        c.execute(
            text(
                "UPDATE gmi.model_risk_isolations SET resolved_at=clock_timestamp() "
                "WHERE kind='research' AND operation_id=:op"
            ),
            dict(op=operation),
        )
        c.execute(
            text(
                "UPDATE gmi.model_risk_isolations SET held_units=held_units "
                "WHERE kind='research' AND operation_id=:op"
            ),
            dict(op=operation),
        )
        # A second admin creates its first watermark (including FK checks).
        other = proofs[1]
        future = pool.submit(
            identity.invoke,
            runtime.operator_engine,
            other,
            ACK,
            dict(owner=other.owner, incident=item, revision=2, request=uuid4()),
        )
        assert future.result(timeout=3)["acknowledged_revision"] == 2
        tx.commit()
    assert incident(admin, ordinary.owner, "product", product)[1] == 3
    assert rows(admin, "research_cost_owners") == before_money
    events = rows(admin, TABLES[1])
    assert [r.event for r in events].count("remote_status_known") == 1
    assert not any(r.event == "cost_settled" for r in events)
    # Replay old acknowledgement must leave the new event unread.
    assert identity.invoke(runtime.operator_engine, actor, ACK, params) == first
    assert (
        next(
            r.revision for r in rows(admin, TABLES[2]) if r.actor_user_id == actor.owner
        )
        == 2
    )

    with admin.begin() as c:
        job = dict(o=ordinary.owner, op=operation)
        c.execute(
            text(
                "INSERT INTO gmi.model_recovery_jobs(kind,operation_id,stage,"
                "owner_user_id,held_units,isolated_at,deadline,next_at)"
                " SELECT 'research',:op,'extraction',:o,100,isolated_at,"
                "isolated_at+interval '24 hours',isolated_at+interval '60 seconds'"
                " FROM gmi.model_risk_isolations "
                "WHERE kind='research' AND operation_id=:op"
            ),
            job,
        )
        now = datetime.now(UTC)
        c.execute(
            text(
                "INSERT INTO gmi.model_recovery_checks VALUES("
                ":lease,'research',:op,'extraction',1,:start,:end,"
                "CAST(:result AS jsonb),:finish)"
            ),
            dict(
                lease=uuid4(),
                op=operation,
                start=now - timedelta(seconds=2),
                end=now + timedelta(seconds=30),
                finish=now,
                result=json.dumps(
                    dict(
                        result="terminal_usage_missing",
                        observation=dict(private_marker="DO_NOT_PROJECT"),
                        evidence=None,
                    )
                ),
            ),
        )
        c.execute(
            text(
                "UPDATE gmi.model_recovery_jobs SET state='provisioned',"
                "provisioned_at=clock_timestamp(),provisioned_units=held_units"
                " WHERE kind='research' AND operation_id=:op"
            ),
            job,
        )
        c.execute(
            text(
                "INSERT INTO gmi.model_cost_recoveries VALUES("
                "'research',:op,'extraction',:o,:hash,"
                '\'{"private_marker":"DO_NOT_PROJECT"}\','
                '\'{"private_marker":"DO_NOT_PROJECT"}\','
                ":response,4,100,clock_timestamp(),:hash)"
            ),
            {**job, "hash": "c" * 64, "response": "resp_synthetic_" + uuid4().hex},
        )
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
    events = rows(admin, TABLES[1])
    assert all("DO_NOT_PROJECT" not in json.dumps(r.facts) for r in events)
    assert any(
        r.event == "verification_finished"
        and r.facts["outcome"] == "terminal_usage_missing"
        for r in events
    )
    assert any(
        r.event == "recovery_provisioned" and r.facts["provisioned_units"] == 100
        for r in events
    )
    assert any(
        r.event == "cost_settled" and r.facts["actual_units"] == 4 for r in events
    )
    assert any(r.event == "product_updated" and r.facts["closed"] for r in events)
    assert len(rows(admin, TABLES[0])) == 2
    assert rows(admin, "research_cost_owners") == before_money
    current = incident(admin, ordinary.owner, "product", product)[1]
    assert current == 8

    # Rollback atomically removes both acknowledgement and its audit receipt.
    before = rows(admin, TABLES[2]), rows(admin, "administration_audit")
    identity.invoke(
        runtime.operator_engine,
        actor,
        ACK,
        {**params, "revision": current, "request": uuid4()},
        commit=False,
    )
    assert (rows(admin, TABLES[2]), rows(admin, "administration_audit")) == before
    denied = 0
    for command in (
        "SELECT * FROM gmi.administration_incident_events",
        "DELETE FROM gmi.administration_incident_reads",
        "SELECT gmi.append_administration_incident"
        "(NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL)",
        "SELECT gmi.project_operation_incident()",
    ):
        with runtime.operator_engine.connect() as c:
            try:
                c.execute(text(command)).all()
            except DBAPIError as error:
                assert error.orig.sqlstate == "42501"
                denied += 1
            else:
                raise AssertionError("Incident internal authority escaped.")
    return dict(
        incident_product_merge_and_legacy_preservation=True,
        incident_remote_state_is_not_fee_settlement=True,
        incident_recovery_timeline_minimal_fields=True,
        incident_acknowledgement_replay_and_rollback=True,
        incident_new_revision_stays_unread=True,
        incident_ack_independent_of_target_execution_locks=True,
        incident_internal_sql_denied=denied,
    )
