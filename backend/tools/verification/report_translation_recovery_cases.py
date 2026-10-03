"""Recovery closes only reviewed known stages; no automatic unknown refund."""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

RECOVER = text("SELECT gmi.recover_report_translation(:a,:p,:t)")


def recover(engine, receipt):
    with engine.begin() as connection:
        return connection.scalar(
            RECOVER,
            dict(
                a=receipt.attempt_id,
                p=receipt.progress,
                t=receipt.updated_at,
            ),
        )


def reject_recovery(engine, receipt, state="P0001"):
    try:
        recover(engine, receipt)
    except DBAPIError as error:
        assert error.orig.sqlstate == state, type(error.orig).__name__
    else:
        raise AssertionError("An unreviewed translation recovery was admitted.")


def verify_recovery(resources, binding, prior, command, rejected, counters, configure):
    admin, runtime, _, _, receiver, checker, _ = resources
    before = counters()
    owner_sql = text(
        "SELECT spent_units,held_units,active_count "
        "FROM gmi.research_cost_owners WHERE owner_user_id=:owner"
    )
    others_sql = text(
        "SELECT owner_user_id,spent_units,held_units,active_count "
        "FROM gmi.research_cost_owners WHERE owner_user_id<>:owner "
        "ORDER BY owner_user_id"
    )
    with admin.connect() as connection:
        owner_before = connection.execute(
            owner_sql, {"owner": binding.owner_user_id}
        ).one()
        others_before = connection.execute(
            others_sql, {"owner": binding.owner_user_id}
        ).all()
    attempt = uuid4()
    reserved = command(binding, attempt, "reserve", prior=prior.attempt_id)
    held = counters()
    reject_recovery(runtime.operator_engine, reserved)  # Admission must be closed.
    assert counters() == held
    configure(False)
    for engine in (runtime.authenticated_engine, receiver, checker):
        reject_recovery(engine, reserved, "42501")
    stale = reserved.model_copy(
        update={"updated_at": reserved.updated_at - timedelta(microseconds=1)}
    )
    reject_recovery(runtime.operator_engine, stale)
    assert counters() == held
    audit = recover(runtime.operator_engine, reserved)
    assert audit["prior_progress"] == "reserved"
    assert audit["prior_settled_usd_nano"] is None
    assert audit["prior_reserved_units"] == held[1] - before[1]
    assert counters() == before
    assert recover(runtime.operator_engine, reserved) == audit
    assert counters() == before
    configure(True)
    rejected(binding, attempt, "dispatch")
    rejected(binding, attempt, "complete", payload=b"{}")
    known = command(binding, attempt, "fail")
    assert known.progress == "failed_before_dispatch" and known.allows_explicit_retry

    # An already-issued permit is not equivalent to an unsent request.
    next_id = uuid4()
    reserved_again = command(binding, next_id, "reserve", prior=known.attempt_id)
    dispatched = command(binding, next_id, "dispatch")
    dispatch_held = counters()
    configure(False)
    reject_recovery(runtime.operator_engine, reserved_again)
    reject_recovery(runtime.operator_engine, dispatched)
    assert counters() == dispatch_held
    # Verified usage may settle after the switch closes; unknown usage may not.
    settled = command(binding, next_id, "settle", amount=13)
    settled_counts = counters()
    assert settled_counts == (before[0] + 13, before[1], before[2] + 1)
    settled_audit = recover(runtime.operator_engine, settled)
    assert settled_audit["prior_progress"] == "settled"
    assert settled_audit["prior_settled_usd_nano"] == 13
    assert counters() == (before[0] + 13, before[1], before[2])
    assert recover(runtime.operator_engine, settled) == settled_audit
    assert counters() == (before[0] + 13, before[1], before[2])
    configure(True)
    rejected(binding, next_id, "complete", payload=b"{}")
    rejected(binding, next_id, "dispatch")
    rejected(binding, next_id, "settle", amount=13)
    known = command(binding, next_id, "fail")
    assert known.progress == "failed_after_settlement"
    assert known.settled_usd_nano == 13 and known.allows_explicit_retry
    rejected(binding, uuid4(), "reserve")  # No implicit retry after recovery.

    # Recovery receipts are append-only even for the privileged function owner.
    for engine in (runtime.operator_engine, runtime.authenticated_engine):
        for sql in (
            "DELETE FROM gmi.report_translation_recoveries",
            "UPDATE gmi.report_translation_recoveries SET prior_progress='reserved'",
        ):
            with engine.begin() as connection:
                try:
                    connection.execute(text(sql))
                except DBAPIError as error:
                    assert error.orig.sqlstate == "42501"
                    connection.rollback()
                else:
                    raise AssertionError("A recovery receipt could be rewritten.")
    with admin.connect() as connection:
        assert connection.scalar(
            text(
                "SELECT NOT has_table_privilege('gmi_auth_function_owner',"
                "'gmi.report_translation_recoveries','UPDATE,DELETE,TRUNCATE')"
            )
        )
        assert (
            connection.scalar(
                text("SELECT count(*) FROM gmi.report_translation_recoveries")
            )
            == 2
        )
        row = connection.execute(owner_sql, {"owner": binding.owner_user_id}).one()
        assert tuple(row) == (owner_before[0] + 13, owner_before[1], owner_before[2])
        assert (
            connection.execute(others_sql, {"owner": binding.owner_user_id}).all()
            == others_before
        )
    print(
        "Translation recovery PG: restricted operator, exact review, admission "
        "closure, late-worker fence, one release, retained billed usage, "
        "immutable audit and explicit-only retry PASS",
        flush=True,
    )
    return known
