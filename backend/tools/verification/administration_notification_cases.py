"""Native notification concurrency, replay and separation with synthetic records."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from time import monotonic
from uuid import uuid4

from pydantic import TypeAdapter
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.administration_incidents import IncidentEvent
from game_market_intel.administration_notification_views import (
    NotificationObservation,
    NotificationPage,
)
from game_market_intel.administration_notifications import NotificationBatchStatus
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from tools.verification import administration_identity_cases as identity
from tools.verification.administration_attention_cases import seed
from tools.verification.administration_incident_cases import incident
from tools.verification.native_identity_pg import snapshot_data

PAGE = "SELECT gmi.read_administration_notifications(:owner,NULL,NULL)"
STATE = "SELECT gmi.read_administration_notification_state(:owner,:incident)"
PREPARE = (
    "SELECT gmi.prepare_administration_notification_batch"
    "(:owner,:request,:scope,CAST(:items AS jsonb))"
)
APPLY = "SELECT gmi.apply_administration_notification_batch(:owner,:snapshot,:request)"
READ = "SELECT gmi.read_administration_notification_batch(:owner,:snapshot)"
SUMMARY = "SELECT gmi.read_administration_notification_summary(:owner)"
CHANGES = {
    "administration_incident_reads",
    "administration_attention_reads",
    "administration_audit",
    "administration_notification_batches",
}


def call(engine, proof, query, values=None, *, commit=True):
    with authorization_scope(proof), Session(engine) as session:
        session.execute(text("SET LOCAL lock_timeout='3s'"))
        session.execute(text("SET LOCAL statement_timeout='5s'"))
        bind_transaction_authorization(session, proof.owner)
        value = session.scalar(text(query), dict(owner=proof.owner, **(values or {})))
        if commit:
            session.commit()
        return value


def state(engine, proof, item):
    raw = call(engine, proof, STATE, dict(incident=item))
    return NotificationObservation.model_validate_json(json.dumps(raw)).state


def page(engine, proof):
    return NotificationPage.model_validate_json(json.dumps(call(engine, proof, PAGE)))


def prepare(engine, proof, items=None, *, request=None):
    values = dict(
        request=request or uuid4(),
        scope="all" if items is None else "page",
        items=json.dumps(
            []
            if items is None
            else [
                item.model_dump(
                    mode="json",
                    include={
                        "incident_id",
                        "revision",
                        "notification_revision",
                        "notification_kind",
                        "attention_mask",
                    },
                )
                for item in items
            ]
        ),
    )
    value = call(engine, proof, PREPARE, values)
    return values, NotificationBatchStatus.model_validate_json(json.dumps(value))


def apply(engine, proof, snapshot, *, request=None, commit=True):
    values = dict(snapshot=snapshot.snapshot_id, request=request or uuid4())
    value = call(engine, proof, APPLY, values, commit=commit)
    return values, NotificationBatchStatus.model_validate_json(json.dumps(value))


def read_batch(engine, proof, snapshot):
    value = call(engine, proof, READ, dict(snapshot=snapshot.snapshot_id))
    return NotificationBatchStatus.model_validate_json(json.dumps(value))


def refused(engine, proof, query, values, code="P0001"):
    try:
        call(engine, proof, query, values)
    except DBAPIError as error:
        assert error.orig.sqlstate == code
    else:
        raise AssertionError("Unsafe notification operation succeeded.")


def unchanged_business(before, after):
    assert {k: v for k, v in after.items() if k not in CHANGES} == {
        k: v for k, v in before.items() if k not in CHANGES
    }


def append(c, owner, product, event, facts, *, occurred=None):
    stamp = occurred or datetime.now(UTC)
    detail = dict(facts)
    if event.startswith("recovery_"):
        status = detail.pop("state", event.removeprefix("recovery_"))
        detail.update(
            state=status,
            attempts=1,
            held_units=100,
            next_at=stamp,
            deadline=stamp + timedelta(hours=24),
            provisioned_units=100 if status == "provisioned" else 0,
            settled_at=stamp if status == "settled" else None,
        )
    elif event == "verification_finished":
        detail.update(attempt=1, issued_at=stamp)
    elif event == "cost_settled":
        detail.update(actual_units=20, released_units=80)
    elif event == "remote_status_known":
        detail.pop("stage")
        detail.update(
            held_at_isolation=100, isolated_at=stamp, remote_status_known_at=stamp
        )
    # Valid synthetic journal transitions leave the independent ledger unchanged.
    validated = TypeAdapter(IncidentEvent).validate_json(
        json.dumps(
            dict(
                revision=1,
                occurred_at=stamp,
                recorded_at=stamp,
                event=event,
                facts=detail,
            ),
            default=str,
        )
    )
    return c.scalar(
        text(
            "SELECT gmi.append_administration_incident(:o,'product',:p,'recovery',"
            ":key,:event,:stamp,CAST(:facts AS jsonb))"
        ),
        dict(
            o=owner,
            p=product,
            key=str(uuid4()),
            event=event,
            stamp=stamp,
            facts=json.dumps(validated.facts.model_dump(mode="json")),
        ),
    )


def verify(resources, elevated, ordinary):
    admin, runtime, *_ = resources
    engine = runtime.operator_engine
    actor, other = elevated
    with admin.begin() as c:
        product = seed(c, ordinary.owner, datetime.now(UTC) - timedelta(minutes=2))
    item, _ = incident(admin, ordinary.owner, "product", product)
    first = state(engine, actor, item)
    assert first.notification_kind == "fault" and first.unread
    assert first.work_state == "review" and first.attention_mask == 0
    with admin.connect() as c:
        operation = c.scalar(
            text(
                "SELECT operation_id FROM gmi.daily_product_operations "
                "WHERE attempt_id=:p"
            ),
            dict(p=product),
        )
    facts = dict(
        operation_kind="research", operation_id=str(operation), stage="extraction"
    )
    # An old, actually observed page is valid after harmless journal progress.
    with admin.begin() as c:
        append(c, ordinary.owner, product, "recovery_waiting", facts)
    params, captured = prepare(engine, actor, [first])
    before = snapshot_data(admin)
    values, receipt = apply(engine, actor, captured.snapshot)
    assert receipt.state == "applied" and receipt.receipt.acknowledged_count == 1
    current = state(engine, actor, item)
    assert current.revision > first.revision and not current.unread
    assert current.work_state == "review"  # Read does not mean settled/resolved.
    unchanged_business(before, snapshot_data(admin))
    frozen = snapshot_data(admin)
    assert read_batch(engine, actor, captured.snapshot).receipt == receipt.receipt
    assert (
        apply(engine, actor, captured.snapshot, request=values["request"])[1].receipt
        == receipt.receipt
    )
    replay = NotificationBatchStatus.model_validate_json(
        json.dumps(call(engine, actor, PREPARE, params))
    )
    assert replay.snapshot == captured.snapshot
    assert snapshot_data(admin) == frozen
    assert state(engine, other, item).unread
    refused(engine, other, READ, dict(snapshot=captured.snapshot.snapshot_id))
    refused(engine, ordinary, PAGE, {}, "42501")

    # The same stage's repeated settled representations do not relight it.
    with admin.begin() as c:
        append(c, ordinary.owner, product, "cost_settled", facts)
    settled = state(engine, actor, item)
    assert settled.unread and settled.notification_kind == "outcome"
    _, captured = prepare(engine, actor, [settled])
    apply(engine, actor, captured.snapshot)
    with admin.begin() as c:
        append(c, ordinary.owner, product, "recovery_settled", facts)
        append(
            c,
            ordinary.owner,
            product,
            "recovery_snapshot",
            dict(**facts, state="settled"),
        )
        append(c, ordinary.owner, product, "recovery_leased", facts)
        append(
            c,
            ordinary.owner,
            product,
            "verification_finished",
            dict(**facts, outcome="pending"),
        )
    assert not state(engine, actor, item).unread
    with admin.begin() as c:
        append(
            c,
            ordinary.owner,
            product,
            "verification_finished",
            dict(**facts, outcome="binding_mismatch"),
        )
    risk = state(engine, actor, item)
    assert risk.unread and risk.notification_kind == "risk"

    # Full-scope capture includes older unread incidents beyond the newest page.
    with admin.begin() as c:
        for _ in range(11):
            seed(c, ordinary.owner, datetime.now(UTC) - timedelta(minutes=1))
    viewed = page(engine, actor)
    assert len(viewed.page.items) == 10 and viewed.page.next_cursor is not None
    assert item not in [row.incident_id for row in viewed.page.items]
    _, all_capture = prepare(engine, actor)
    assert all_capture.snapshot.item_count == 12
    # New incident, meaningful new version and process-only version after capture.
    with admin.begin() as c:
        extra_product = seed(c, ordinary.owner, datetime.now(UTC))
        append(c, ordinary.owner, product, "remote_status_known", facts)
    extra, _ = incident(admin, ordinary.owner, "product", extra_product)
    before = snapshot_data(admin)
    # Rollback of the whole batch leaves no marker, receipt or audit.
    apply(engine, actor, all_capture.snapshot, commit=False)
    assert snapshot_data(admin) == before
    values, applied = apply(engine, actor, all_capture.snapshot)
    assert applied.receipt.acknowledged_count == 12
    assert state(engine, actor, item).unread
    assert state(engine, actor, extra).unread
    unchanged_business(before, snapshot_data(admin))
    assert page(engine, actor).summary.has_unread
    assert call(engine, actor, SUMMARY)["has_unread"]
    before = snapshot_data(admin)
    for changes in (
        dict(request=uuid4()),
        dict(snapshot=uuid4()),
    ):
        refused(engine, actor, APPLY, {**values, **changes})
    refused(engine, actor, PREPARE, {**params, "items": "[]"})
    assert snapshot_data(admin) == before

    # Real simultaneous source transaction: acknowledgement does not wait on
    # target-account, fee/control or source-incident NO KEY UPDATE locks.
    _, pending = prepare(engine, actor)
    with admin.connect() as held, ThreadPoolExecutor(max_workers=1) as pool:
        tx = held.begin()
        held.execute(text("SELECT 1 FROM gmi.research_cost_control FOR UPDATE"))
        held.execute(
            text("SELECT 1 FROM gmi.users WHERE user_id=:o FOR UPDATE"),
            dict(o=ordinary.owner),
        )
        append(
            held,
            ordinary.owner,
            product,
            "recovery_provisioned",
            {**facts, "stage": "synthesis"},
        )
        future = pool.submit(apply, engine, actor, pending.snapshot)
        _, result = future.result(timeout=5)
        assert result.state == "applied"
        assert not state(engine, actor, item).unread
        tx.commit()
    assert state(engine, actor, item).unread

    # A priority that appears after observation remains unread, even without
    # another event version on the observed incident.
    with admin.begin() as c:
        quiet_product = seed(c, other.owner, datetime.now(UTC))
    quiet, _ = incident(admin, other.owner, "product", quiet_product)
    observed = state(engine, actor, quiet)
    assert observed.attention_mask == 0
    _, pending = prepare(engine, actor, [observed])
    with admin.begin() as c:
        seed(c, other.owner, datetime.now(UTC))
        seed(c, other.owner, datetime.now(UTC))
    apply(engine, actor, pending.snapshot)
    escalation = state(engine, actor, quiet)
    assert escalation.revision == observed.revision
    assert escalation.attention_mask == 2 and escalation.unread

    # Expiry is a decision boundary for uncommitted batches, not their receipts.
    with admin.connect() as c:
        future = c.scalar(
            text("SELECT gmi.administration_notification_batch_status(:o,:s,1,:now)"),
            dict(
                o=actor.owner,
                s=pending.snapshot.snapshot_id,
                now=pending.snapshot.expires_at + timedelta(days=1),
            ),
        )
    future_status = NotificationBatchStatus.model_validate_json(json.dumps(future))
    assert future_status.state == "applied"
    _, expired = prepare(engine, actor)
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.administration_notification_batches "
                "SET observed_at=observed_at-interval '6 minutes',"
                "expires_at=expires_at-interval '6 minutes' WHERE snapshot_id=:s"
            ),
            dict(s=expired.snapshot.snapshot_id),
        )
    assert read_batch(engine, actor, expired.snapshot).state == "expired"
    before = snapshot_data(admin)
    refused(
        engine,
        actor,
        APPLY,
        dict(snapshot=expired.snapshot.snapshot_id, request=uuid4()),
    )
    assert snapshot_data(admin) == before

    # Explicit failure in the second marker table rolls back the first table
    # and request audit. This synthetic constraint is removed by transaction rollback.
    _, pending = prepare(engine, actor)
    before = snapshot_data(admin)
    with admin.connect() as c:
        tx = c.begin()
        c.execute(
            text(
                "ALTER TABLE gmi.administration_attention_reads ADD CONSTRAINT "
                "synthetic_notification_failure CHECK(seen_mask<>2) NOT VALID"
            )
        )
        try:
            apply(c, actor, pending.snapshot)
        except DBAPIError as error:
            assert error.orig.sqlstate == "23514"
        else:
            raise AssertionError("Injected batch failure was not observed.")
        finally:
            tx.rollback()
    assert snapshot_data(admin) == before
    assert read_batch(engine, actor, pending.snapshot).state == "ready"
    apply(engine, actor, pending.snapshot)
    assert not page(engine, actor).summary.has_unread
    assert not call(engine, actor, SUMMARY)["has_unread"]

    # Exact current session and grant remain necessary for reads and mutations.
    query = text(READ)
    identity.changed_state_refuses(
        admin,
        actor,
        query,
        dict(owner=actor.owner, snapshot=pending.snapshot.snapshot_id),
        [
            (
                "revoked",
                "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp(),"
                "revocation_reason='logout' WHERE session_id=:s",
                dict(s=actor.session),
            ),
            (
                "new grant",
                "UPDATE gmi.administration_grants SET revision=revision+1 "
                "WHERE user_id=:o",
                dict(o=actor.owner),
            ),
        ],
    )
    started = monotonic()
    final = page(engine, actor)
    elapsed = monotonic() - started
    assert not final.summary.has_unread
    return dict(
        notification_process_updates_stay_in_timeline=True,
        notification_semantic_settlement_deduplicated=True,
        notification_new_fault_risk_outcome_preserved=True,
        notification_batch_frozen_page_and_whole_scope=True,
        notification_concurrent_event_and_escalation_preserved=True,
        notification_actor_session_grant_isolated=True,
        notification_atomic_failure_and_rollback=True,
        notification_replay_and_lost_response_receipt=True,
        notification_expiry_preserves_committed_receipt=True,
        notification_target_locks_do_not_block_reads=True,
        notification_read_does_not_change_business=True,
        notification_list_summary_same_snapshot=True,
        notification_page_read_seconds=round(elapsed, 6),
        notification_live_provider_calls=0,
    )
