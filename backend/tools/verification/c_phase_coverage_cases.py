"""Native coverage parity, tamper rejection and bounded short-session fault."""

import json
from copy import deepcopy
from hashlib import sha256

from sqlalchemy import text

from game_market_intel.storage.postgresql.product_job_phase_coverage import COVERAGE
from tools.verification.c_phase_handoff_cases import ROW, denied

BOUND = text(
    "SELECT gmi.product_job_session_coverage_until(j,true) "
    "FROM gmi.product_jobs j WHERE request_id=:request"
)
AUTH = text(
    "SELECT gmi.product_job_authorization_state(j,true) "
    "FROM gmi.product_jobs j WHERE request_id=:request"
)


def initial(c, p, quote):
    before = c.scalar(ROW, p)
    start = c.scalar(text("SELECT clock_timestamp()"))
    until = c.scalar(BOUND, p)
    end = c.scalar(text("SELECT clock_timestamp()"))
    seconds = quote.phase_inventory.phases[0].seconds
    assert seconds <= (until - start).total_seconds()
    assert (until - end).total_seconds() <= seconds
    assert c.scalar(AUTH, p) == "authorized"
    direct = text(
        "SELECT gmi.product_job_session_coverage_until("
        "jsonb_populate_record(NULL::gmi.product_jobs,CAST(:job AS jsonb)),true)"
    )
    for field, value, message in (
        ("owner_user_id", "00000000-0000-0000-0000-000000000001", "binding differs"),
        ("version", "product-job-quote-v3", "binding differs"),
        ("execution_seconds", quote.execution_seconds - 1, "inventory differs"),
        ("phase_inventory", {}, "inventory differs"),
        ("policy_sha256", "0" * 64, "policy differs"),
    ):
        modified = quote.model_dump(mode="json")
        modified[field] = value
        raw = json.dumps(modified).encode("utf-8")
        row = before | dict(
            quote_content="\\x" + raw.hex(), quote_sha256=sha256(raw).hexdigest()
        )
        denied(c, direct, dict(job=json.dumps(row)), message)
    # The legacy branch retains its entire execution interval, not 630 seconds.
    raw_legacy = deepcopy(quote.model_dump(mode="json"))
    del raw_legacy["version"], raw_legacy["phase_inventory"]
    raw = json.dumps(raw_legacy).encode("utf-8")
    row = before | dict(
        quote_content="\\x" + raw.hex(), quote_sha256=sha256(raw).hexdigest()
    )
    start = c.scalar(text("SELECT clock_timestamp()"))
    until = c.scalar(direct, dict(job=json.dumps(row)))
    end = c.scalar(text("SELECT clock_timestamp()"))
    assert quote.execution_seconds <= (until - start).total_seconds()
    assert (until - end).total_seconds() <= quote.execution_seconds
    # Fault represents a required phase beyond the unchanged session's coverage.
    # No protected session row, credential or production duration is rewritten.
    with c.begin_nested() as point:
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        fault = COVERAGE.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
        old = (
            "RETURN stamp+make_interval(secs=>"
            "(inventory#>>'{phases,0,seconds}')::integer);"
        )
        assert fault.count(old) == 1
        fault = fault.replace(old, "RETURN stamp+interval '4 hours';", 1)
        c.execute(text(fault))
        assert c.scalar(AUTH, p) == "authentication"
        assert c.scalar(ROW, p) == before
        point.rollback()
    assert c.scalar(ROW, p) == before
    return "first-phase coverage, legacy total interval and tamper/refusal checks pass"
