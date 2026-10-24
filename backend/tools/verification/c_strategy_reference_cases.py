"""Native saved strategy proof; no dispatch or persisted phase transition."""

import json
from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from tools.verification.c_news_model_cost_cases import COST
from tools.verification.c_phase_handoff_cases import ACCOUNTING, ROW

REFERENCE = text(
    "SELECT gmi.product_job_strategy_reference("
    "jsonb_populate_record(NULL::gmi.product_jobs,"
    "to_jsonb(j)||CAST(:patch AS jsonb)),:at) "
    "FROM gmi.product_jobs j WHERE j.owner_user_id=:owner AND j.request_id=:request"
)
VALIDATE = text(
    "SELECT gmi.validate_product_job_checkpoint(j,:content) "
    "FROM gmi.product_jobs j WHERE j.owner_user_id=:owner AND j.request_id=:request"
)


def denied(c, statement, values, message):
    try:
        with c.begin_nested():
            c.execute(statement, values)
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001" and message in str(error.orig)
    else:
        raise AssertionError("Invalid saved strategy proof was accepted")


def verify(c, p, run_id, *, partial):
    before = c.execute(ACCOUNTING, p).one()
    costs = c.execute(COST, p).one()
    job = c.scalar(ROW, p)
    events = text(
        "SELECT count(*) FROM gmi.product_job_events WHERE request_id=:request"
    )
    count = c.scalar(events, p)
    stored = c.execute(
        text(
            "SELECT a.sha256,s.created_at,s.updated_at FROM gmi.strategy_artifacts a "
            "JOIN gmi.strategy_attempts s USING(owner_user_id,run_id) "
            "WHERE a.owner_user_id=:owner AND a.run_id=:run"
        ),
        p | dict(run=run_id),
    ).one()
    stamp = c.scalar(text("SELECT clock_timestamp()"))
    args = p | dict(patch="{}", at=stamp)
    reference = c.scalar(REFERENCE, args)
    assert reference == dict(
        kind="strategy",
        report_id=job["report_id"],
        content_sha256=stored[0],
        operation_id=str(run_id),
    )
    # This is historical custody, not a fresh session/lease/dispatch grant.
    historical = c.scalar(
        REFERENCE,
        args
        | dict(
            patch=json.dumps(
                dict(
                    session_deadline="2000-01-01T00:00:00+00:00",
                    lease_expires_at="2000-01-01T00:00:00+00:00",
                )
            )
        ),
    )
    assert historical == reference
    refused = 0
    for patch, message in (
        (dict(owner_user_id=str(uuid4())), "product binding unavailable"),
        (dict(request_id=str(uuid4())), "product binding unavailable"),
        (dict(kind="translation"), "product binding unavailable"),
        (dict(report_id="report-ffffffffffff"), "saved completion"),
        (dict(request_sha256="f" * 64), "saved completion"),
        (dict(execution_started_at=None), "product binding unavailable"),
    ):
        denied(c, REFERENCE, args | dict(patch=json.dumps(patch)), message)
        refused += 1
    denied(
        c,
        REFERENCE,
        args | dict(at=stored[1] - timedelta(microseconds=1)),
        "saved completion",
    )
    refused += 1
    raw = bytes(
        c.scalar(text("SELECT gmi.read_product_job_checkpoint(:owner,:request)"), p)
    )
    checkpoint = json.loads(raw)
    assert checkpoint["current"]["phase"] == "strategy"
    completed = checkpoint["current"] | dict(
        completed_at=stamp.isoformat(), reference=reference
    )
    candidate = checkpoint | dict(
        completed=[*checkpoint["completed"], completed], current=None
    )
    # Only validate prospective bytes here; the future handoff writer must
    # separately prove current ownership and session coverage atomically.
    typed = ProductJobCheckpoint.model_validate_json(json.dumps(candidate))
    assert typed.completed[-1].reference.operation_id == run_id
    assert c.scalar(VALIDATE, p | dict(content=typed.model_dump_json().encode())) == (
        typed.model_dump(mode="json")
    )
    for field, value in (
        ("content_sha256", "f" * 64),
        ("operation_id", str(uuid4())),
        ("operation_id", None),
    ):
        altered = deepcopy(candidate)
        altered["completed"][-1]["reference"][field] = value
        denied(
            c,
            VALIDATE,
            p | dict(content=json.dumps(altered).encode()),
            "strategy reference differs",
        )
        refused += 1
    # A saved partial artifact obtains the same custody proof; this function
    # cannot create a success receipt, release fees or alter the fixed clocks.
    attempt = ProductAttempt.model_validate_json(json.dumps(before[0]))
    assert attempt.result is None and not attempt.successful_report
    assert c.scalar(ROW, p) == job
    assert c.scalar(events, p) == count
    assert c.execute(ACCOUNTING, p).one() == before
    assert c.execute(COST, p).one() == costs
    return (
        f"native saved strategy proof partial={partial}: exact original/C bytes, "
        f"two settled fees, {refused} refusals, historical read, no state mutation"
    )
