"""Synthetic restoration CAS, immutable history, permissions and lock checks."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data

APPLY = text(
    "SELECT gmi.restore_disabled_ordinary_account"
    "(:request,:owner,:disablement,:updated,:issuer,:subject,:checked,:expires)"
)
DISABLE = text(
    "SELECT gmi.disable_account(:request,:owner,'disable_preserve_data',"
    "'author_verified_request',:starts,:ends)"
)


def invoke(operator, values, *, commit=True):
    with operator.connect() as c:
        tx = c.begin()
        c.execute(text("SET LOCAL lock_timeout='3s'"))
        c.execute(text("SET LOCAL statement_timeout='10s'"))
        result = c.scalar(APPLY, values)
        if commit:
            tx.commit()
        else:
            tx.rollback()
        return result


def refused(operator, values, *, code="P0001", prefix="Account restoration"):
    try:
        invoke(operator, values)
    except DBAPIError as error:
        assert error.orig.sqlstate == code, error.orig.sqlstate
        assert str(error.orig).startswith(prefix)
    else:
        raise AssertionError("Unsafe restoration was admitted.")


def prepare(resources, seed=951):
    admin, runtime, *_ = resources
    now = datetime.now(UTC) - timedelta(minutes=1)
    owner, identity = pg._seed_sign_in_identity(admin, seed=seed, now=now)
    from tools.verification.account_restoration_fixture import controls, session_for

    controls(resources)
    session, digest, issuer, subject = session_for(resources, owner, identity, seed)
    request = uuid4()
    with runtime.operator_engine.begin() as c:
        result = c.scalar(
            DISABLE,
            dict(
                request=request,
                owner=owner,
                starts=now,
                ends=now + timedelta(minutes=20),
            ),
        )
        assert result["outcome"] == "disabled" and result["revoked_count"] == 1
    with admin.connect() as c:
        updated = c.scalar(
            text("SELECT updated_at FROM gmi.users WHERE user_id=:o"), dict(o=owner)
        )
    checked = datetime.now(UTC)
    return dict(
        request=uuid4(),
        owner=owner,
        disablement=request,
        updated=updated,
        issuer=sha256(issuer.encode()).hexdigest(),
        subject=sha256(subject.encode()).hexdigest(),
        checked=checked,
        expires=checked + timedelta(minutes=5),
    ), (identity, session, digest)


def contention(resources, values):
    admin, runtime, *_ = resources
    entered, pid = Event(), []
    deadline_values = {**values, "expires": datetime.now(UTC) + timedelta(seconds=1)}

    def restore():
        with runtime.operator_engine.connect() as c:
            c.execute(text("SET LOCAL statement_timeout='10s'"))
            c.execute(text("SET LOCAL lock_timeout='3s'"))
            pid.append(c.scalar(text("SELECT pg_backend_pid()")))
            entered.set()
            try:
                c.scalar(APPLY, deadline_values)
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001"
                assert str(error.orig).startswith(
                    "Account restoration window expired after lock."
                )
                c.rollback()
                return "expired"
            raise AssertionError("Expired queued restoration was committed.")

    with ThreadPoolExecutor(max_workers=1) as pool, admin.connect() as held:
        tx = held.begin()
        held.execute(
            text("SELECT user_id FROM gmi.users WHERE user_id=:o FOR UPDATE"),
            dict(o=values["owner"]),
        )
        holder = held.scalar(text("SELECT pg_backend_pid()"))
        pending = pool.submit(restore)
        try:
            assert entered.wait(3)
            with admin.connect() as observer:
                end = monotonic() + 3
                while not observer.scalar(
                    text("SELECT :h=ANY(pg_blocking_pids(:w))"),
                    dict(h=holder, w=pid[0]),
                ):
                    assert monotonic() < end
                    sleep(0.01)
            assert not pending.done()
            sleep(
                max(0, (deadline_values["expires"] - datetime.now(UTC)).total_seconds())
                + 0.05
            )
        finally:
            tx.rollback()
        assert pending.result(timeout=10) == "expired"


def verify(resources, web, migration, receiver, checker, prepared):
    admin, runtime, _, _, _, _, _ = resources
    operator = runtime.operator_engine
    values, retained = prepared
    from tools.verification.account_restoration_boundaries import verify as boundaries
    from tools.verification.account_restoration_session_case import (
        verify as session_case,
    )

    values = session_case(resources, values, retained)
    boundary_count = 1 + boundaries(resources, values, retained)
    before = snapshot_data(admin)
    rejected = [
        {"request": None},
        {"owner": uuid4()},
        {"disablement": uuid4()},
        {"issuer": "0" * 64},
        {"subject": "0" * 64},
        {"subject": None},
        {"updated": values["updated"] - timedelta(seconds=1)},
        {"expires": values["checked"] - timedelta(seconds=1)},
        {"expires": values["checked"] + timedelta(minutes=31)},
        {"checked": values["checked"] + timedelta(minutes=1)},
        {"checked": values["checked"] - timedelta(minutes=11)},
    ]
    for change in rejected:
        refused(
            operator,
            {**values, **change},
            prefix="Account restoration"
            if "checked" not in change
            else "Close idle admission",
        )
    assert snapshot_data(admin) == before
    for engine in (
        web,
        migration,
        runtime.auth_engine,
        runtime.authenticated_engine,
        runtime.pre_auth_engine,
        receiver,
        checker,
    ):
        refused(engine, values, code="42501", prefix="permission denied")
    for command in (
        "SELECT * FROM gmi.account_restoration_operations",
        "DELETE FROM gmi.account_restoration_operations",
        "UPDATE gmi.users SET status='active'",
    ):
        with operator.connect() as c:
            try:
                c.execute(text(command))
            except DBAPIError as error:
                assert error.orig.sqlstate == "42501"
                c.rollback()
            else:
                raise AssertionError("Direct operator table access admitted.")
    assert snapshot_data(admin) == before
    receipt = invoke(operator, values, commit=False)
    assert receipt["new_login_required"] is True
    assert snapshot_data(admin) == before

    # Failure at audit insertion must undo the preceding users UPDATE.
    with admin.begin() as c:
        c.execute(
            text("""
CREATE FUNCTION gmi.zz_restoration_fault() RETURNS trigger LANGUAGE plpgsql
AS $fault$ BEGIN RAISE EXCEPTION 'Synthetic audit write failure'; END $fault$;
CREATE TRIGGER zz_restoration_fault BEFORE INSERT ON gmi.account_restoration_operations
FOR EACH ROW EXECUTE FUNCTION gmi.zz_restoration_fault();
""")
        )
    refused(operator, values, prefix="Synthetic audit write failure")
    assert snapshot_data(admin) == before
    with admin.begin() as c:
        c.execute(
            text(
                "DROP TRIGGER zz_restoration_fault "
                "ON gmi.account_restoration_operations"
            )
        )
        c.execute(text("DROP FUNCTION gmi.zz_restoration_fault()"))
    contention(resources, values)
    assert snapshot_data(admin) == before

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: invoke(operator, values), range(2)))
    assert results[0] == results[1] and results[0]["outcome"] == "restored"
    after = snapshot_data(admin)
    assert {
        k: v
        for k, v in after.items()
        if k not in {"users", "account_restoration_operations"}
    } == {
        k: v
        for k, v in before.items()
        if k not in {"users", "account_restoration_operations"}
    }
    original_users = {r["user_id"]: r for r in before["users"]}
    changed = [r for r in after["users"] if r != original_users[r["user_id"]]]
    assert len(changed) == 1 and changed[0]["status"] == "active"
    assert len(after["account_restoration_operations"]) == 1
    assert (
        len(
            [
                r
                for r in after["application_sessions"]
                if r["session_id"] == str(retained[1]) and r["revoked_at"]
            ]
        )
        == 1
    )
    refused(
        operator,
        {**values, "subject": "1" * 64},
        prefix="Account restoration request conflict.",
    )
    refused(
        operator,
        {**values, "request": uuid4()},
        prefix="Account restoration state changed.",
    )
    assert snapshot_data(admin) == after
    now = datetime.now(UTC)
    with operator.begin() as c:
        again = c.scalar(
            DISABLE,
            dict(
                request=uuid4(),
                owner=values["owner"],
                starts=now,
                ends=now + timedelta(minutes=1),
            ),
        )
        assert again["outcome"] == "disabled"
    redisabled = snapshot_data(admin)
    assert invoke(operator, values) == results[0]
    assert snapshot_data(admin) == redisabled
    return dict(
        restored_once=True,
        concurrent_replay_once=True,
        rollback_exact=True,
        audit_failure_rolls_back_user=True,
        identity_and_window_refusals=len(rejected),
        denied_principals=7,
        direct_table_access_denied=True,
        separate_entitlement_and_security_refusals=boundary_count,
        old_sessions_and_all_other_data_preserved=True,
        expiry_after_observed_owner_lock_refused=True,
        replay_cannot_undo_disablement=True,
        production_sql=0,
        real_provider_calls=0,
        real_model_calls=0,
    )
