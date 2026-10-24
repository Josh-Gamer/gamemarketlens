"""Stored-plan clock parity and deterministic boundary injection in isolated SQL."""

import json

from sqlalchemy import text

from game_market_intel.storage.postgresql import news_model_records, news_plan_time
from tools.verification.c_phase_handoff_cases import denied

DEADLINE = text("SELECT gmi.news_plan_deadline(CAST(:plan AS jsonb))")


def verify_absence_clock(c, command, args, stamp):
    """Inject only the plan cutoff; publication must reject equality, atomically."""
    with c.begin_nested() as fault:
        c.execute(
            text("SELECT set_config('gmi.test_news_deadline',:cutoff,true)"),
            dict(cutoff=stamp.isoformat()),
        )
        old = "    RETURN deadline;"
        assert news_plan_time.DEADLINE.count(old) == 1
        definition = news_plan_time.DEADLINE.replace(
            old,
            "    RETURN current_setting('gmi.test_news_deadline')::timestamptz;",
            1,
        )
        c.exec_driver_sql("RESET ROLE")
        c.execute(
            text(
                definition.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            )
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        denied(c, command, args, "completion clock differs")
        fault.rollback()


def verify(c, p, prepared, expected):
    plan = prepared.journal.binding.plan
    assert plan is not None
    stored = plan.model_dump(mode="json")
    assert "deadline_at" not in stored
    args = dict(plan=json.dumps(stored))
    # Preserve the precise original defect: absent computed property yields NULL,
    # not false or a valid deadline. It must never be treated as a passed bound.
    assert (
        c.scalar(
            text(
                "SELECT (CAST(:plan AS jsonb)->>'deadline_at')::timestamptz"
                "<clock_timestamp()+interval '630 seconds'"
            ),
            args,
        )
        is None
    )
    assert c.scalar(DEADLINE, args) == plan.deadline_at
    for key in ("created_at", "product_deadline_at", "sources"):
        missing = dict(stored)
        del missing[key]
        denied(c, DEADLINE, dict(plan=json.dumps(missing)), "clock fields")
    for field, value, reason in (
        ("deadline_at", plan.deadline_at.isoformat(), "clock fields"),
        ("sources", [], "clock bounds"),
        ("created_at", "infinity", "clock bounds"),
        ("product_deadline_at", plan.created_at.isoformat(), "parent clock"),
    ):
        denied(c, DEADLINE, dict(plan=json.dumps(stored | {field: value})), reason)
    # Exercise the actual input guard with only its observation clock advanced.
    # Not natural expiry: no lease, provider, fee or shared timeout is altered.
    for excess in (False, True):
        with c.begin_nested() as fault:
            old = "    stamp:=clock_timestamp();"
            clock = (
                "    stamp:=gmi.news_plan_deadline(journal.binding->'plan')"
                "-make_interval(secs=>p_seconds)"
                + ("+interval '1 microsecond'" if excess else "")
                + ";"
            )
            assert news_model_records.REQUIRE.count(old) == 1
            definition = news_model_records.REQUIRE.replace(old, clock, 1)
            # Fault creation belongs to the isolated fixture administrator.
            # The actual guard invocation below retains the restricted owner.
            c.exec_driver_sql("RESET ROLE")
            c.execute(
                text(
                    definition.replace(
                        "CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1
                    )
                )
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            for seconds in (300, 630):
                params = p | dict(seconds=seconds)
                command = text(
                    "SELECT gmi.require_news_model_input(:owner,:request,:seconds)"
                )
                if excess:
                    denied(c, command, params, "remaining time unavailable")
                else:
                    assert bytes(c.scalar(command, params)) == expected
            fault.rollback()
    return [
        "stored C JSON omits computed deadline; prior NULL comparison reproduced",
        "C server deadline equals typed plan; missing/forged/invalid clock rejects",
        "C input guard permits exact remaining time; one microsecond short rejects",
    ]
