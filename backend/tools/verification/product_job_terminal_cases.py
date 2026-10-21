"""Rollback-only typed journal fixtures exercise the real terminal trigger.

This is storage/atomicity evidence, not paid execution or canonical saved-result
validation. Existing stage/fee verifiers still own those independent guarantees.
"""

import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import (
    DailyUsage,
    ProductAttempt,
    VerifiedProductResult,
)
from tools.verification.product_job_execution_cases import CANCEL, LEASE
from tools.verification.product_job_schema_cases import rejected

READ = "SELECT gmi.read_product_job(:owner,:request)"
JOURNAL = (
    "SELECT state FROM gmi.daily_product_attempts "
    "WHERE owner_user_id=:owner AND attempt_id=:request"
)
WRITE = (
    "UPDATE gmi.daily_product_attempts SET state=CAST(:value AS jsonb),"
    "revision=revision+1,updated_at=clock_timestamp() "
    "WHERE owner_user_id=:owner AND attempt_id=:request RETURNING revision"
)


def usage_for(session, args, value):
    attempts = [
        ProductAttempt.model_validate_json(json.dumps(raw))
        for raw in session.scalars(
            text(
                "SELECT state FROM gmi.daily_product_attempts "
                "WHERE owner_user_id=:owner AND day=:day"
            ),
            args | dict(day=value.window.day),
        )
    ]
    return DailyUsage.from_attempts(
        value.owner_user_id,
        value.window,
        [value if a.attempt_id == value.attempt_id else a for a in attempts],
    )


def write_fixture(session, args, value):
    # Mimic the existing atomic repository write ordering; typed fixtures are
    # explicit, and this does not bypass catalog admission for a runtime adapter.
    expected = usage_for(session, args, value)
    with session.begin_nested():
        session.execute(
            text(
                "UPDATE gmi.daily_product_days SET usage=CAST(:usage AS jsonb) "
                "WHERE owner_user_id=:owner AND day=:day"
            ),
            args | dict(day=value.window.day, usage=expected.model_dump_json()),
        )
        revision = session.scalar(
            text(WRITE), args | dict(value=value.model_dump_json())
        )
        session.execute(
            text(
                "INSERT INTO gmi.daily_product_events("
                "owner_user_id,attempt_id,revision,action,state,occurred_at) "
                "VALUES(:owner,:request,:revision,:action,CAST(:value AS jsonb),"
                "clock_timestamp())"
            ),
            args
            | dict(
                revision=revision,
                action="complete" if value.result else "fence",
                value=value.model_dump_json(),
            ),
        )
    return expected


def verify_empty(connection, session, args, attempt):
    initial = session.scalar(text(READ), args)
    now = session.scalar(text("SELECT clock_timestamp()"))
    closed = attempt.fail_after_fencing(now)
    malformed = json.loads(attempt.model_dump_json()) | dict(closed_at=now.isoformat())
    rejected(session, WRITE, args | dict(value=json.dumps(malformed)), "P0001")
    for cancel in (False, True):
        point = session.begin_nested()
        if cancel:
            assert session.scalar(text(CANCEL), args)["state"] == "recovering"
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        usage = write_fixture(session, args, closed)
        connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        result = session.scalar(text(READ), args)
        assert result["state"] == ("cancelled" if cancel else "failed")
        assert result["report_id"] is None and result["closed_at"] is not None
        assert usage.paid_attempts == usage.successful_reports == usage.held_units == 0
        assert usage.reserved_attempts == usage.reserved_reports == 0
        point.rollback()
        connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        assert session.scalar(text(READ), args) == initial
    return [
        "unfinished stages cannot be labelled a closed journal",
        "no-result failure/cancellation close without paid attempts or success",
    ]


def verify(connection, session, args, bound):
    initial = session.scalar(text(READ), args)
    rejected(session, "SELECT gmi.product_job_terminal_projection()", {}, "42501")
    now = session.scalar(text("SELECT clock_timestamp()"))
    partial = bound.fail_after_fencing(now)
    unknown = bound.dispatch("strategic_synthesis", now).fail_after_fencing(now)
    complete = bound
    for charge in bound.stages[2:]:
        complete = complete.dispatch(charge.stage, now).settle(charge.stage, 0, now)
    complete = complete.complete(
        VerifiedProductResult(
            owner_user_id=bound.owner_user_id,
            attempt_id=bound.attempt_id,
            report_id=bound.original.report_id,
            content_sha256=bound.original.content_sha256,
            verified_at=now,
        ),
        now,
    )
    connection.exec_driver_sql("RESET ROLE")
    fault = connection.begin_nested()
    connection.exec_driver_sql(
        "ALTER TABLE gmi.product_job_events ADD CONSTRAINT synthetic_terminal_fault "
        "CHECK(action<>'partial')"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
    prior_usage = session.scalar(
        text(
            "SELECT usage FROM gmi.daily_product_days "
            "WHERE owner_user_id=:owner AND day=:day"
        ),
        args | dict(day=bound.window.day),
    )
    try:
        write_fixture(session, args, partial)
    except DBAPIError as error:
        assert error.orig.sqlstate == "23514"
    else:
        raise AssertionError("Injected terminal event failure did not abort closure.")
    assert session.scalar(text(READ), args) == initial
    assert session.scalar(text(JOURNAL), args) == json.loads(bound.model_dump_json())
    assert (
        session.scalar(
            text(
                "SELECT usage FROM gmi.daily_product_days "
                "WHERE owner_user_id=:owner AND day=:day"
            ),
            args | dict(day=bound.window.day),
        )
        == prior_usage
    )
    fault.rollback()
    connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")

    # A claimed result with altered owner/bytes cannot turn partial work into success.
    bad = json.loads(complete.model_dump_json())
    for field, replacement in (
        ("owner_user_id", str(uuid4())),
        ("content_sha256", "f" * 64),
    ):
        changed = bad | dict(result=bad["result"] | {field: replacement})
        rejected(session, WRITE, args | dict(value=json.dumps(changed)), "P0001")

    for value, expected_state, cancel in (
        (partial, "partial", False),
        (unknown, "partial", False),
        (partial, "partial", True),
        (complete, "completed", False),
    ):
        point = session.begin_nested()
        if cancel:
            assert session.scalar(text(CANCEL), args)["state"] == "recovering"
            rejected(
                session, WRITE, args | dict(value=value.model_dump_json()), "P0001"
            )
            # Only the existing no-login recovery owner can close a fenced job.
            connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        expected = write_fixture(session, args, value)
        connection.exec_driver_sql("RESET ROLE")
        job = (
            session.execute(
                text(
                    "SELECT * FROM gmi.product_jobs "
                    "WHERE owner_user_id=:owner AND request_id=:request"
                ),
                args,
            )
            .mappings()
            .one()
        )
        assert job["state"] == expected_state and job["closed_at"] is not None
        assert job["report_id"] == bound.original.report_id
        assert job["worker_id"] is None and job["lease_expires_at"] is None
        assert job["fence"] == args["fence"] + 1
        assert not job["reservation_pending"]
        assert all(
            job[k] is None
            for k in ("command_content", "quote_content", "credential_digest")
        )
        actual_usage = session.scalar(
            text(
                "SELECT usage FROM gmi.daily_product_days "
                "WHERE owner_user_id=:owner AND day=:day"
            ),
            args | dict(day=value.window.day),
        )
        assert actual_usage == json.loads(expected.model_dump_json())
        assert expected.paid_attempts == 1
        assert expected.successful_reports == (expected_state == "completed")
        assert expected.reserved_reports == expected.reserved_attempts == 0
        if value is unknown:
            assert expected.held_units == value.stages[2].reserved_units > 0
            assert (
                session.scalar(text(JOURNAL), args)["stages"][2]["state"] == "uncertain"
            )
        event_count = session.scalar(
            text(
                "SELECT count(*) FROM gmi.product_job_events WHERE request_id=:request"
            ),
            args,
        )
        connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        rejected(session, WRITE, args | dict(value=value.model_dump_json()), "P0001")
        rejected(
            session,
            "SELECT gmi.checkpoint_product_job(:owner,:request,'publication',:report)",
            args,
            "P0001",
        )
        connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        # Same closed journal or later independently reconciled fees do not append
        # a second terminal event or change partial into completed.
        late = (
            value.reconcile("strategic_synthesis", 1, now)
            if value is unknown
            else value
        )
        write_fixture(session, args, late)
        assert (
            session.scalar(
                text(
                    "SELECT count(*) FROM gmi.product_job_events "
                    "WHERE request_id=:request"
                ),
                args,
            )
            == event_count
        )
        assert (
            session.scalar(
                text("SELECT state FROM gmi.product_jobs WHERE request_id=:request"),
                args,
            )
            == expected_state
        )
        point.rollback()
        connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        session.execute(
            text(LEASE), dict(worker=str(args["worker"]), fence=str(args["fence"]))
        )
        assert session.scalar(text(READ), args) == initial
    return [
        "terminal projection is private and atomic with journal/usage/event writes",
        "terminal projection rejects a mismatched saved-success receipt",
        "saved partial result is retained and never counted as complete success",
        "cancelled worker cannot close its journal; trusted closure retains the result",
        "complete typed fixture closes one task and purges execution-only input",
        "unknown risk survives closure; late settlement cannot promote success",
    ]
