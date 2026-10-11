"""Native priority/read-watermark proof with synthetic clocks and identities."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.administration_attention import (
    AttentionAcknowledgement,
    IncidentAttention,
)
from tools.verification import administration_identity_cases as identity
from tools.verification.administration_incident_cases import incident, seed_product
from tools.verification.native_identity_pg import snapshot_data

READ = text("SELECT gmi.read_administration_incident_attention(:owner,:incident)")
ACK = text(
    "SELECT gmi.acknowledge_administration_attention"
    "(:owner,:incident,:revision,:mask,:request)"
)
STATE = text("SELECT gmi.administration_attention_state(:incident,:now)")
MARKERS = {
    "administration_incident_reads",
    "administration_attention_reads",
    "administration_audit",
}


def read(engine, actor, item):
    value = identity.invoke(engine, actor, READ, dict(owner=actor.owner, incident=item))
    return IncidentAttention.model_validate_json(json.dumps(value))


def acknowledge(engine, actor, state, *, mask=None, commit=True):
    values = dict(
        owner=actor.owner,
        incident=state.incident_id,
        revision=state.revision,
        mask=state.attention_mask if mask is None else mask,
        request=uuid4(),
    )
    value = identity.invoke(engine, actor, ACK, values, commit=commit)
    receipt = AttentionAcknowledgement.model_validate_json(json.dumps(value))
    assert receipt.incident_id == state.incident_id
    return values, value


def seed(c, owner, stamp, *, product=None, kind="research"):
    product = product or uuid4()
    if not c.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM gmi.daily_product_attempts "
            "WHERE owner_user_id=:o AND attempt_id=:p)"
        ),
        dict(o=owner, p=product),
    ):
        seed_product(c, owner, product)
    operation = uuid4()
    c.execute(
        text(
            "INSERT INTO gmi.research_cost_owners(owner_user_id,limit_units,max_active)"
            " VALUES(:o,1000000,1) ON CONFLICT DO NOTHING"
        ),
        dict(o=owner),
    )
    c.execute(
        text(
            "INSERT INTO gmi.daily_product_operations"
            "(owner_user_id,attempt_id,kind,operation_id) VALUES(:o,:p,:k,:op)"
        ),
        dict(o=owner, p=product, k=kind, op=operation),
    )
    c.execute(
        text(
            "INSERT INTO gmi.model_risk_isolations(kind,operation_id,owner_user_id,"
            "stages,prior_state_sha256,held_units,isolated_at) "
            "VALUES(:k,:op,:o,:stages,:hash,100,:stamp)"
        ),
        dict(
            k=kind,
            op=operation,
            o=owner,
            hash="a" * 64,
            stamp=stamp,
            stages=["translation" if kind == "translation" else "extraction"],
        ),
    )
    return product


def verify(resources, elevated, ordinary):
    admin, runtime, *_ = resources
    engine = runtime.operator_engine
    actor, other = elevated
    stamp = datetime.now(UTC) - timedelta(minutes=5)
    with admin.begin() as c:
        product = seed(c, other.owner, stamp)
        seed(c, other.owner, stamp, product=product, kind="translation")
    item, revision = incident(admin, other.owner, "product", product)
    before = snapshot_data(admin)
    first = read(engine, actor, item)
    assert (first.revision, first.recent_incidents, first.attention_mask) == (2, 1, 0)
    assert first.cost_state == "records_missing" and first.unread
    assert snapshot_data(admin) == before
    values, receipt = acknowledge(engine, actor, first)
    marked = snapshot_data(admin)
    assert {k: v for k, v in marked.items() if k not in MARKERS} == {
        k: v for k, v in before.items() if k not in MARKERS
    }
    assert identity.invoke(engine, actor, ACK, values) == receipt
    assert not read(engine, actor, item).unread
    assert snapshot_data(admin) == marked
    with admin.begin() as c:
        seed(c, other.owner, stamp + timedelta(seconds=1))
        seed(c, other.owner, stamp + timedelta(seconds=2))
    burst = read(engine, actor, item)
    assert burst.revision == revision and burst.recent_incidents == 3
    assert burst.attention_mask == 2 and burst.unread
    # Acknowledging the new priority is independent of target execution locks,
    # including the incident NO KEY UPDATE lock taken by its source trigger.
    before = snapshot_data(admin)
    with admin.connect() as held, ThreadPoolExecutor(max_workers=1) as pool:
        tx = held.begin()
        for table in ("users", "model_risk_isolations", "administration_incidents"):
            column = "user_id" if table == "users" else "owner_user_id"
            held.execute(
                text(f"SELECT 1 FROM gmi.{table} WHERE {column}=:o FOR NO KEY UPDATE"),
                dict(o=other.owner),
            )
        future = pool.submit(acknowledge, engine, actor, burst)
        values, receipt = future.result(timeout=3)
        future = pool.submit(read, engine, actor, item)
        assert not future.result(timeout=3).unread
        tx.rollback()
    after = snapshot_data(admin)
    assert {k: v for k, v in after.items() if k not in MARKERS} == {
        k: v for k, v in before.items() if k not in MARKERS
    }
    # No hidden continuous reminders or timestamp rewrites on passive reads.
    for _ in range(2):
        assert not read(engine, actor, item).unread
    assert snapshot_data(admin) == after

    # The first occurrence, not the backfill insertion date, owns the clocks.
    with admin.connect() as c:
        for clock, mask, count in (
            (stamp + timedelta(hours=1), 2, 3),
            (stamp + timedelta(hours=1, microseconds=1), 0, 0),
            (stamp + timedelta(days=1, microseconds=-1), 0, 0),
            (stamp + timedelta(days=1), 1, 0),
        ):
            result = c.scalar(STATE, dict(incident=item, now=clock))
            assert (result["attention_mask"], result["recent_incidents"]) == (
                mask,
                count,
            )
        old = c.scalar(
            text(
                "SELECT incident_id FROM gmi.administration_incidents "
                "WHERE owner_user_id=:o AND scope='product'"
            ),
            dict(o=ordinary.owner),
        )
    persistent = read(engine, actor, old)
    assert persistent.cost_state == "pending_cost"
    assert persistent.attention_mask == 1 and persistent.recent_incidents == 0
    # History read does not implicitly mark a new priority as seen.
    acknowledge(engine, actor, persistent, mask=0)
    persistent = read(engine, actor, old)
    assert persistent.unread and persistent.acknowledged_revision == persistent.revision
    before = snapshot_data(admin)
    acknowledge(engine, actor, persistent, commit=False)
    assert snapshot_data(admin) == before
    acknowledge(engine, actor, persistent)
    assert not read(engine, actor, old).unread
    assert read(engine, other, old).unread  # A different administrator's own marker.

    before = snapshot_data(admin)
    for changes in (
        dict(owner=ordinary.owner),
        dict(incident=uuid4(), request=uuid4()),
        dict(revision=revision + 100, request=uuid4()),
        dict(mask=3, request=uuid4()),
        dict(mask=4, request=uuid4()),
        dict(mask=None, request=uuid4()),
        dict(mask=0),  # Same idempotency key, different request.
    ):
        proof = ordinary if "owner" in changes else actor
        identity.refused(engine, proof, ACK, {**values, **changes})
    identity.refused(engine, ordinary, READ, dict(owner=ordinary.owner, incident=item))
    identity.refused(engine, actor, READ, dict(owner=actor.owner, incident=uuid4()))
    assert snapshot_data(admin) == before
    return dict(
        attention_two_stages_merge_into_one_incident=True,
        attention_repeated_independent_requests_escalate=True,
        attention_day_hour_boundaries_use_source_time=True,
        attention_unread_is_separate_from_fee_and_account_recovery=True,
        attention_passive_read_and_deduplicated_acknowledgement=True,
        attention_acknowledgement_replay_rollback_and_actor_binding=True,
        attention_no_target_execution_lock_wait=True,
        attention_missing_ledger_not_zero_cost=True,
        attention_provider_calls=0,
    )
