"""Native notice isolation, pagination, read-marker idempotency and no fee writes."""

import json
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.allowance_notifications import AllowanceNoticePage
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.storage.postgresql.allowance_notifications import (
    AllowanceNoticeAccessDenied,
    PostgresqlAllowanceNotifications,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.owned_allowance_cases import bound

READ = text("SELECT gmi.read_owned_allowance_notices(:owner,:stamp,:notice)")
ACK = text("SELECT gmi.acknowledge_owned_allowance_notice(:owner,:notice)")


def denied(engine, proof, query, values):
    try:
        with bound(engine, proof) as session:
            session.scalar(query, values)
    except DBAPIError as error:
        assert error.orig.sqlstate in ("42501", "P0001"), error.orig.sqlstate
        return
    raise AssertionError("Invalid owner-notice access was accepted.")


def page(session, owner, cursor=None):
    raw = session.scalar(
        READ,
        dict(
            owner=owner,
            stamp=cursor.created_at if cursor else None,
            notice=cursor.notification_id if cursor else None,
        ),
    )
    return AllowanceNoticePage.model_validate_json(json.dumps(raw))


def pagination(admin, proof, receipt):
    baseline = snapshot_data(admin)
    with admin.connect() as c:
        tx = c.begin()
        # Synthetic historical changes are expired; only their notices are read.
        # This does not apply allowances or invent settled charges.
        day = receipt.day - timedelta(days=1)
        stamp = receipt.expires_at - timedelta(days=2) + timedelta(hours=1)
        for _ in range(60):
            key = uuid4()
            data = receipt.model_dump(mode="json")
            data.update(
                request_id=str(key),
                day=day.isoformat(),
                expires_at=(receipt.expires_at - timedelta(days=1)).isoformat(),
            )
            c.execute(
                text(
                    "INSERT INTO gmi.administration_allowance_changes"
                    "(request_id,actor_user_id,owner_user_id,"
                    "request,receipt,occurred_at) "
                    "VALUES(:key,:owner,:owner,'{}',CAST(:receipt AS jsonb),:stamp)"
                ),
                dict(key=key, owner=proof.owner, receipt=json.dumps(data), stamp=stamp),
            )
            c.execute(
                text(
                    "INSERT INTO gmi.administration_allowance_notifications"
                    "(notification_id,owner_user_id,created_at) "
                    "VALUES(:key,:owner,:stamp)"
                ),
                dict(key=key, owner=proof.owner, stamp=stamp),
            )
        c.execute(text("SET LOCAL ROLE gmi_authenticated_runtime"))
        with bound(c, proof) as session:
            first = page(session, proof.owner)
            assert len(first.items) == 50 and first.next_cursor is not None
            second = page(session, proof.owner, first.next_cursor)
            assert len(second.items) == 11 and second.next_cursor is None
            ids = [item.notification_id for item in (*first.items, *second.items)]
            assert len(set(ids)) == 61
            assert first.unread_count == second.unread_count == 60
            assert all(item.expires_at <= second.observed_at for item in second.items)
            # Reading across the day boundary never renews expired allowances.
        if tx.is_active:
            tx.rollback()
    assert snapshot_data(admin) == baseline


def verify(resources, proof, other, receipt):
    admin, runtime, _, _, receiver, checker, _ = resources
    store = PostgresqlAllowanceNotifications(runtime.factories.authenticated)
    initial = snapshot_data(admin)
    with authorization_scope(proof):
        first = store.read()
        assert len(first.items) == 1 and first.unread_count == 1
        item = first.items[0]
        assert item.notification_id == receipt.request_id
        assert (
            item.proposed == receipt.proposed and item.expires_at == receipt.expires_at
        )
        assert set(type(item).model_fields).isdisjoint(
            {"actor_user_id", "owner_user_id", "request", "receipt", "private_body"}
        )
        assert store.read().items == first.items
    assert snapshot_data(admin) == initial
    rejections = 0
    values = dict(owner=proof.owner, notice=receipt.request_id)
    for engine in (
        runtime.operator_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
        receiver,
        checker,
    ):
        denied(engine, proof, READ, dict(owner=proof.owner, stamp=None, notice=None))
        denied(engine, proof, ACK, values)
        rejections += 2
    denied(
        runtime.authenticated_engine,
        proof,
        READ,
        dict(owner=other.owner, stamp=None, notice=None),
    )
    with authorization_scope(other):
        assert store.read().items == ()
        try:
            store.acknowledge(receipt.request_id)
        except AllowanceNoticeAccessDenied:
            rejections += 2
        else:
            raise AssertionError("A foreign notice was acknowledged.")
    for params in (
        dict(owner=proof.owner, stamp=item.created_at, notice=None),
        dict(owner=proof.owner, stamp=None, notice=receipt.request_id),
    ):
        denied(runtime.authenticated_engine, proof, READ, params)
        rejections += 1
    operations = (
        (READ, dict(owner=proof.owner, stamp=None, notice=None)),
        (ACK, values),
    )
    for query, params in operations:
        try:
            with runtime.authenticated_engine.connect() as c:
                c.scalar(query, params)
        except DBAPIError as error:
            assert error.orig.sqlstate == "42501"
            rejections += 1
        else:
            raise AssertionError("Unbound session obtained notices.")
    # Revoked sessions refuse both read and acknowledgement, even for own notices.
    for query, params in operations:
        with admin.connect() as c:
            tx = c.begin()
            c.execute(
                text(
                    "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp(),"
                    "revocation_reason='logout' WHERE session_id=:session"
                ),
                dict(session=proof.session),
            )
            c.execute(text("SET LOCAL ROLE gmi_authenticated_runtime"))
            denied(c, proof, query, params)
            if tx.is_active:
                tx.rollback()
        rejections += 1
    with authorization_scope(proof):
        marked = store.acknowledge(receipt.request_id)
        assert store.acknowledge(receipt.request_id) == marked
        current = store.read()
        assert current.unread_count == 0
        assert current.items[0].acknowledged_at == marked.acknowledged_at
        assert current.items[0].proposed == item.proposed
    final = snapshot_data(admin)
    omitted = {"administration_allowance_notifications"}
    assert {k: v for k, v in final.items() if k not in omitted} == {
        k: v for k, v in initial.items() if k not in omitted
    }
    pagination(admin, proof, receipt)
    return dict(
        owner_notice_permission_denials=rejections,
        owner_notice_repeat_read_no_write=True,
        owner_notice_acknowledgement_idempotent=True,
        owner_notice_acknowledgement_not_fee_or_allowance_recovery=True,
        owner_notice_exact_cursor_no_gaps_or_duplicates=True,
        owner_notice_expired_history_not_renewed=True,
    )
