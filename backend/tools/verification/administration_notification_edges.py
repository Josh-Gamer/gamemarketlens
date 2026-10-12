"""Additional native notification boundaries; synthetic data and explicit bounds."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from time import monotonic
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.administration_incidents import ProductFacts
from game_market_intel.storage.postgresql.administration_notification_catalog import (
    admit_notification_catalog,
)
from game_market_intel.storage.postgresql.administration_principal import RUNTIME
from tools.verification import administration_attention_cases as old
from tools.verification import administration_notification_cases as cases
from tools.verification.administration_incident_cases import incident
from tools.verification.native_identity_pg import snapshot_data


def historical_before(resources, actor):
    admin, runtime, *_ = resources
    with admin.begin() as c:
        product = old.seed(c, actor.owner, datetime.now(UTC) - timedelta(days=2))
    item, _ = incident(admin, actor.owner, "product", product)
    observed = old.read(runtime.operator_engine, actor, item)
    assert observed.attention_mask == 1
    old.acknowledge(runtime.operator_engine, actor, observed)
    return item


def historical_after(resources, actor, item):
    admin, runtime, *_ = resources
    observed = cases.state(runtime.operator_engine, actor, item)
    assert not observed.unread and observed.work_state == "review"
    assert observed.notification_kind == "fault"
    with admin.connect() as c:
        count = c.scalar(
            text(
                "SELECT count(*) FROM gmi.administration_notifications "
                "WHERE incident_id=:i"
            ),
            dict(i=item),
        )
        assert count == 1


def verify(resources, elevated, ordinary):
    admin, runtime, *_ = resources
    engine = runtime.operator_engine
    actor, other = elevated
    with admin.connect() as c:
        admit_notification_catalog(c)

    # Two overlapping batches in opposite submitted order must use one lock
    # order. The later source transaction remains independent of either batch.
    with admin.begin() as c:
        products = [old.seed(c, ordinary.owner, datetime.now(UTC)) for _ in range(2)]
    items = [
        cases.state(engine, actor, incident(admin, ordinary.owner, "product", p)[0])
        for p in products
    ]
    _, first = cases.prepare(engine, actor, items)
    _, second = cases.prepare(engine, actor, list(reversed(items)))
    before = snapshot_data(admin)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(cases.apply, engine, actor, captured.snapshot)
            for captured in (first, second)
        ]
        assert all(f.result(timeout=5)[1].state == "applied" for f in futures)
    cases.unchanged_business(before, snapshot_data(admin))
    assert all(not cases.state(engine, actor, i.incident_id).unread for i in items)
    _, pending = cases.prepare(engine, actor)
    request = uuid4()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(cases.apply, engine, actor, pending.snapshot, request=request)
            for _ in range(2)
        ]
        receipts = [f.result(timeout=5)[1].receipt for f in futures]
    assert receipts[0] == receipts[1]

    # Actual dedicated capability execution, not operator-only coverage.
    with admin.connect() as c:
        tx = c.begin()
        c.execute(text(f"SET LOCAL ROLE {RUNTIME}"))
        observed = cases.page(c, actor)
        assert observed.summary.observed_at == observed.page.observed_at
        _, captured = cases.prepare(c, actor)
        cases.apply(c, actor, captured.snapshot)
        cases.refused(c, ordinary, cases.SUMMARY, {}, "42501")
        tx.rollback()
    with admin.connect() as c:
        permissions = (
            c.execute(
                text(
                    "SELECT has_table_privilege(:r,'gmi.'||t,"
                    "'SELECT,INSERT,UPDATE,DELETE') "
                    "FROM unnest(ARRAY['administration_notifications',"
                    "'administration_notification_batches']) t"
                ),
                dict(r=RUNTIME),
            )
            .scalars()
            .all()
        )
        assert permissions == [False, False]
        for signature in (
            "gmi.administration_notification_cues(text,jsonb)",
            "gmi.project_administration_notification()",
            "gmi.administration_notification_states(uuid,uuid[],timestamptz)",
            "gmi.administration_notification_batch_status(uuid,uuid,integer,timestamptz)",
        ):
            allowed = c.scalar(
                text("SELECT has_function_privilege(:r,:s,'EXECUTE')"),
                dict(r=RUNTIME, s=signature),
            )
            assert allowed is False

    # A bounded boundary simulation, not an observed production distribution.
    # Keep all 5001 temporary subjects inside a rolled-back transaction.
    facts = ProductFacts(
        product_kind="report",
        action="expire",
        closed=True,
        complete_saved=False,
        original_saved=False,
        held_units=0,
        actual_units=0,
        unknown_stages=0,
        dispatched_stages=0,
    )
    before = snapshot_data(admin)
    with admin.connect() as c:
        tx = c.begin()
        c.execute(text("SET LOCAL statement_timeout='10s'"))
        c.execute(
            text(
                "SELECT gmi.append_administration_incident(:o,'product',"
                "gen_random_uuid(),'product','notification-bound-'||n,"
                "'product_stopped',clock_timestamp(),CAST(:f AS jsonb)) "
                "FROM generate_series(1,5000) n"
            ),
            dict(o=actor.owner, f=facts.model_dump_json()),
        )
        # Existing incidents were acknowledged for this actor above.
        started = monotonic()
        _, maximum = cases.prepare(c, actor)
        captured_seconds = monotonic() - started
        assert maximum.snapshot.item_count == 5000
        cases.apply(c, actor, maximum.snapshot)
        c.execute(
            text(
                "SELECT gmi.append_administration_incident(:o,'product',"
                "gen_random_uuid(),'product','notification-bound-5001',"
                "'product_stopped',clock_timestamp(),CAST(:f AS jsonb))"
            ),
            dict(o=actor.owner, f=facts.model_dump_json()),
        )
        # The second administrator has never read any of these subjects.
        before_count = c.scalar(
            text("SELECT count(*) FROM gmi.administration_notification_batches")
        )
        cases.refused(
            c,
            other,
            cases.PREPARE,
            dict(request=uuid4(), scope="all", items=json.dumps([])),
        )
        # An error inside a Session bound to this outer transaction rolls it
        # back, removing the complete synthetic fixture and both audit kinds.
        tx.rollback()
    assert snapshot_data(admin) == before
    assert before_count is not None
    return dict(
        notification_historical_read_and_work_state_preserved=True,
        notification_overlapping_batches_no_deadlock=True,
        notification_simultaneous_identical_apply_one_receipt=True,
        notification_dedicated_capability_and_internal_acl=True,
        notification_all_5000_atomic_and_overflow_refused=True,
        notification_boundary_capture_seconds=round(captured_seconds, 6),
        notification_boundary_is_simulated_not_render=True,
    )
