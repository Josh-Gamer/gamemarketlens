"""Synthetic allowance CAS, atomicity and cross-administrator lock scenarios."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.administration_allowance import AllowanceChange, AllowanceValues
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.public_product_configuration import PUBLIC_DAILY_LIMITS
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.administration import PostgresqlAdministration
from game_market_intel.storage.postgresql.administration_allowance_schema import TABLES
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from tools.verification import administration_identity_cases as identity
from tools.verification import allowance_notification_cases as notices
from tools.verification import owned_allowance_cases as owned
from tools.verification.native_identity_pg import snapshot_data

READ = text("SELECT gmi.read_administration_allowance(:owner,:target,:request)")
APPLY = text(
    "SELECT gmi.change_administration_allowance"
    "(:owner,:request,:target,:snapshot,CAST(:values AS jsonb),:reason)"
)
VALUES = AllowanceValues(
    successful_reports=6, paid_attempts=9, risk_units=11_000_000_000
)


def parameters(proof, state):
    return dict(
        owner=proof.owner,
        request=uuid4(),
        target=state.target_user_id,
        snapshot=state.snapshot_sha256,
        values=VALUES.model_dump_json(),
        reason="approved_supplement",
    )


def change_for(state, request):
    return AllowanceChange(
        request_id=request,
        target_user_id=state.target_user_id,
        day=state.day,
        policy_version=state.policy.version,
        expected_revision=state.revision,
        expected_usage=state.usage,
        values=VALUES,
        reason="approved_supplement",
    )


def counts(admin):
    with admin.connect() as c:
        return tuple(
            c.scalar(text(f"SELECT count(*) FROM gmi.{name}")) for name in TABLES
        )


def policy_read_only(admin):
    with admin.connect() as c:
        tx = c.begin()
        c.execute(text("SET LOCAL ROLE gmi_operator_function_owner"))
        assert (
            c.scalar(text("SELECT singleton FROM gmi.daily_product_control FOR SHARE"))
            == 1
        )
        try:
            c.execute(text("UPDATE gmi.daily_product_control SET singleton=1"))
        except DBAPIError as error:
            assert error.orig.sqlstate == "42501"
        else:
            raise AssertionError("Lock permission must not permit a policy write.")
        finally:
            tx.rollback()


def opposing_owners(resources, proofs):
    admin, runtime, *_ = resources
    first, second = proofs
    entered, worker_pid = Event(), []

    def read_inverse():
        with runtime.operator_engine.begin() as c:
            c.execute(text("SET LOCAL lock_timeout='8s'"))
            c.execute(text("SET LOCAL statement_timeout='10s'"))
            worker_pid.append(c.scalar(text("SELECT pg_backend_pid()")))
            entered.set()
            return identity.invoke(
                c,
                second,
                READ,
                dict(owner=second.owner, target=first.owner, request=uuid4()),
            )

    with ThreadPoolExecutor(max_workers=1) as pool:
        with authorization_scope(first), Session(runtime.operator_engine) as held:
            bind_transaction_authorization(held, first.owner)
            held.scalar(
                READ, dict(owner=first.owner, target=second.owner, request=uuid4())
            )
            holder = held.scalar(text("SELECT pg_backend_pid()"))
            pending = pool.submit(read_inverse)
            assert entered.wait(3)
            with admin.connect() as observer:
                until = monotonic() + 3
                while not observer.scalar(
                    text("SELECT :holder=ANY(pg_blocking_pids(:worker))"),
                    dict(holder=holder, worker=worker_pid[0]),
                ):
                    assert monotonic() < until, (
                        "Expected sorted owner wait not observed."
                    )
                    sleep(0.01)
            assert not pending.done()
            held.commit()
        assert pending.result(timeout=10)["target_user_id"] == str(first.owner)


def verify(resources, proofs, ordinary, *, final_catalog=False):
    admin, runtime, _, _, _, _, owners = resources
    proof, other = proofs
    store = PostgresqlAdministration(runtime.factories.operator)
    target = owners[2]
    policy_read_only(admin)
    with admin.connect() as c:
        assert (
            c.scalar(text("SELECT active_version FROM gmi.daily_product_control"))
            is None
        )
    with authorization_scope(proof):
        try:
            store.read_allowance(target, uuid4())
        except PersistenceConflictError:
            pass
        else:
            raise AssertionError(
                "Inactive policy must not create a personal allowance."
            )
    assert counts(admin) == (0, 0, 0)
    # Explicit synthetic activation for component testing, never production.
    with runtime.operator_engine.begin() as c:
        c.scalar(
            text(
                "SELECT gmi.configure_daily_product_policy"
                "(:request,NULL,CAST(:limits AS jsonb),'initial')"
            ),
            dict(request=uuid4(), limits=PUBLIC_DAILY_LIMITS.model_dump_json()),
        )
    with authorization_scope(proof):
        initial = store.read_allowance(target, uuid4())
    usage = initial.usage.model_copy(
        update=dict(
            successful_reports=2,
            reserved_reports=1,
            paid_attempts=4,
            reserved_attempts=1,
            spent_units=300_000_000,
            held_units=1_000_000_000,
        )
    )
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.daily_product_days(owner_user_id,day,usage) "
                "VALUES(:owner,:day,CAST(:usage AS jsonb)) "
                "ON CONFLICT(owner_user_id,day) DO UPDATE SET usage=EXCLUDED.usage"
            ),
            dict(owner=target, day=usage.window.day, usage=usage.model_dump_json()),
        )
    with authorization_scope(proof):
        state = store.read_allowance(target, uuid4())
    assert state.usage == usage and state.revision == 0 and not state.exempt
    values = parameters(proof, state)
    baseline = snapshot_data(admin)
    receipt = identity.invoke(
        runtime.operator_engine, proof, APPLY, values, commit=False
    )
    assert receipt["remaining"]["risk_units"] == 9_700_000_000
    assert counts(admin) == (0, 0, 0)
    assert snapshot_data(admin) == baseline
    for replacement in (
        {"snapshot": "0" * 64},
        {"request": None},
        {"reason": "free text"},
        {"values": "null"},
        {"values": "{}"},
        {"values": json.dumps({**VALUES.model_dump(), "risk_units": True})},
        {"values": json.dumps({**VALUES.model_dump(), "paid_attempts": 4})},
        {"values": json.dumps({**VALUES.model_dump(), "successful_reports": 2})},
        {"values": json.dumps({**VALUES.model_dump(), "risk_units": 1_299_999_999})},
        {
            "values": json.dumps(
                {**VALUES.model_dump(), "risk_units": 9_000_000_000_000_001}
            )
        },
        {"values": state.current.model_dump_json()},
    ):
        identity.refused(
            runtime.operator_engine, proof, APPLY, {**values, **replacement}
        )
    identity.refused(
        runtime.operator_engine,
        ordinary,
        READ,
        dict(owner=ordinary.owner, target=target, request=uuid4()),
    )
    identity.changed_state_refuses(
        admin,
        proof,
        APPLY,
        values,
        [
            (
                "usage changed",
                "UPDATE gmi.daily_product_days SET usage=jsonb_set("
                "usage,'{held_units}',to_jsonb(1000000001::bigint)) "
                "WHERE owner_user_id=:o",
                dict(o=target),
            ),
            (
                "policy inactive",
                "UPDATE gmi.daily_product_control SET active_version=NULL",
                {},
            ),
            (
                "stale password assurance",
                "UPDATE gmi.administration_assurances "
                "SET authenticated_at=clock_timestamp()-interval '5 minutes' "
                "WHERE session_id=:s",
                dict(s=proof.session),
            ),
            (
                "missing capability",
                "UPDATE gmi.administration_grants "
                "SET capabilities=ARRAY['observe'] WHERE user_id=:o",
                dict(o=proof.owner),
            ),
            (
                "exempt target",
                "INSERT INTO gmi.designated_test_accounts "
                "(slot,owner_user_id,external_identity_id,issuer,subject,enabled) "
                "SELECT 8,user_id,external_identity_id,issuer,subject,true "
                "FROM gmi.external_identities WHERE user_id=:o",
                dict(o=target),
            ),
        ],
    )
    # Fail after allowance + receipt writes: the notification failure rolls all
    # three back, rather than leaving an unnotified quota change.
    with admin.connect() as c:
        tx = c.begin()
        c.execute(
            text(
                "CREATE FUNCTION pg_temp.reject_allowance_notice() RETURNS trigger "
                "LANGUAGE plpgsql AS $$ BEGIN "
                "RAISE EXCEPTION 'synthetic notice failure'; END $$"
            )
        )
        c.execute(
            text(
                "CREATE TRIGGER reject_allowance_notice BEFORE INSERT ON "
                "gmi.administration_allowance_notifications FOR EACH ROW "
                "EXECUTE FUNCTION pg_temp.reject_allowance_notice()"
            )
        )
        c.execute(text("SET LOCAL ROLE gmi_operator_runtime"))
        identity.refused(c, proof, APPLY, values)
        tx.rollback()
    assert counts(admin) == (0, 0, 0)
    assert snapshot_data(admin) == baseline
    change = change_for(state, values["request"])
    expected = state.preview(change)
    with authorization_scope(proof):
        assert store.change_allowance(change, state) == expected
        assert store.change_allowance(change, state) == expected
        refreshed = store.read_allowance(target, uuid4())
    assert counts(admin) == (1, 1, 1)
    assert refreshed.revision == 1 and refreshed.current == VALUES
    assert refreshed.usage == state.usage
    identity.refused(
        runtime.operator_engine, proof, APPLY, {**values, "request": uuid4()}
    )
    identity.refused(
        runtime.operator_engine, other, APPLY, {**values, "owner": other.owner}
    )
    identity.refused(
        runtime.operator_engine, proof, APPLY, {**values, "reason": "service_incident"}
    )
    final = snapshot_data(admin)
    excluded = {*TABLES, "administration_audit"}
    assert {k: v for k, v in final.items() if k not in excluded} == {
        k: v for k, v in baseline.items() if k not in excluded
    }
    assert len(final["administration_allowance_notifications"]) == 1
    opposing_owners(resources, proofs)
    owned_checks = owned.verify(
        resources, ordinary, refreshed, final_catalog=final_catalog
    )
    notice_checks = notices.verify(resources, ordinary, proofs[0], expected)
    return dict(
        **owned_checks,
        **notice_checks,
        allowance_inactive_policy_not_activated=True,
        allowance_snapshot_cas_and_commitment_floor=True,
        allowance_sensitive_password_without_mfa=True,
        allowance_audit_notice_atomic_failure=True,
        allowance_idempotent_actor_bound_receipt=True,
        allowance_usage_fees_sessions_reports_unchanged=True,
        allowance_opposing_owner_locks_observed=True,
    )
