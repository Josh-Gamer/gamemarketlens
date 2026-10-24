"""Native C fee admission through a ready ticket; synthetic providers only."""

import json
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text

from tools.verification.c_phase_handoff_cases import ACCOUNTING, denied
from tools.verification.product_job_execution_cases import LEASE

RESERVE = text("SELECT gmi.reserve_news_models(:owner,:operation,:binding)")
CLOSE = text("SELECT gmi.close_undispatched_news_models(:owner,:operation,:digest)")
ROW = text(
    "SELECT binding_sha256,extraction_reserved,synthesis_reserved,"
    "extraction_state,synthesis_state,closed,slot_released,deadline_at "
    "FROM gmi.news_model_operations WHERE operation_id=:operation"
)
COST = text(
    "SELECT spent_units,held_units,active_count FROM gmi.research_cost_owners "
    "WHERE owner_user_id=:owner"
)
TICKET = text(
    "SELECT state,deadline FROM gmi.model_queue "
    "WHERE kind='news' AND operation_id=:operation"
)


def encode(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()


def verify(c, p, prepared):
    stamp = c.scalar(text("SELECT clock_timestamp()"))
    binding = prepared.model_binding(p["operation"], now=stamp)
    value = binding.model_dump(mode="json")
    args = p | dict(binding=encode(value), digest=binding.sha256)
    before = c.execute(ACCOUNTING, p).one()
    owner = c.execute(COST, p).one()
    ready = c.execute(TICKET, p).one()
    assert ready[0] == "ready" and c.execute(ROW, p).first() is None
    for field in (
        "request_sha256",
        "execution_sha256",
        "records_sha256",
        "research_prompt_sha256",
        "review_prompt_sha256",
    ):
        denied(
            c,
            RESERVE,
            args | dict(binding=encode(value | {field: "0" * 64})),
            "differs from saved authority",
        )
    for altered in (
        value | dict(owner_user_id=str(uuid4())),
        value | dict(operation_id=str(uuid4())),
        value | dict(extra="not-authorized"),
        value | dict(cost=value["cost"] | dict(extraction_output=1)),
        value
        | dict(deadline_at=(binding.deadline_at - timedelta(seconds=1)).isoformat()),
    ):
        denied(
            c,
            RESERVE,
            args | dict(binding=encode(altered)),
            "differs from saved authority",
        )
    for started in (
        prepared.journal.updated_at - timedelta(seconds=1),
        stamp + timedelta(days=1),
    ):
        denied(
            c,
            RESERVE,
            args | dict(binding=encode(value | dict(created_at=started.isoformat()))),
            "binding clock",
        )
    denied(c, RESERVE, args | dict(owner=uuid4()), "reservation unavailable")
    with c.begin_nested() as stale:
        c.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(p["fence"])))
        denied(c, RESERVE, args, "execution lease")
        stale.rollback()
    with c.begin_nested() as revoked:
        c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
        denied(c, RESERVE, args, "policy unavailable")
        revoked.rollback()
    with c.begin_nested() as missing:
        c.exec_driver_sql("RESET ROLE")
        c.execute(
            text(
                "DELETE FROM gmi.model_queue "
                "WHERE kind='news' AND operation_id=:operation"
            ),
            p,
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        denied(c, RESERVE, args, "queue permit unavailable")
        missing.rollback()
    # Amount and unresolved-risk controls apply even after a queue ticket is ready.
    for table in ("research_cost_control", "research_cost_owners"):
        with c.begin_nested() as low:
            c.exec_driver_sql("RESET ROLE")
            clause = (
                "singleton=1" if table.endswith("control") else "owner_user_id=:owner"
            )
            c.execute(
                text(
                    f"UPDATE gmi.{table} SET limit_units=spent_units+held_units+1 "
                    f"WHERE {clause}"
                ),
                p,
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            denied(c, RESERVE, args, "fee budget unavailable")
            low.rollback()
    for mutation in (
        "UPDATE gmi.model_risk_control SET max_held_units=1",
        "INSERT INTO gmi.model_risk_isolations(kind,operation_id,owner_user_id,"
        "stages,prior_state_sha256,held_units) VALUES('research',gen_random_uuid(),"
        ":owner,ARRAY['extraction'],repeat('0',64),1)",
    ):
        with c.begin_nested() as risk:
            c.exec_driver_sql("RESET ROLE")
            c.execute(text(mutation), p)
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            denied(c, RESERVE, args, "risk admission unavailable")
            risk.rollback()
    assert c.execute(ROW, p).first() is None
    assert c.execute(TICKET, p).one() == ready
    assert c.execute(COST, p).one() == owner
    assert c.execute(ACCOUNTING, p).one() == before

    with c.begin_nested() as success:
        assert c.scalar(RESERVE, args) == binding.sha256
        held = c.execute(ROW, p).one()
        total = binding.reservation_usd_nano
        assert held[:3] == (
            binding.sha256,
            binding.cost.reserve("extraction"),
            binding.cost.reserve("synthesis"),
        )
        assert held[3:7] == ("reserved", "reserved", False, False)
        assert held[7] == binding.deadline_at
        assert c.execute(TICKET, p).one() == (
            "running",
            binding.deadline_at + timedelta(seconds=30),
        )
        assert c.execute(COST, p).one() == (owner[0], owner[1] + total, owner[2] + 1)
        current = c.execute(ACCOUNTING, p).one()
        # Same product attempt, success count and daily reservation.
        assert current[:2] == before[:2]
        assert current[2] == [before[2][0], before[2][1] + total, before[2][2] + 1]
        denied(c, RESERVE, args, "fee controls unavailable")
        denied(c, CLOSE, args | dict(digest="0" * 64), "closure binding unavailable")
        denied(c, CLOSE, args | dict(owner=uuid4()), "closure unavailable")
        from tools.verification.c_news_cost_recovery_cases import verify as recover

        recovery_checks = recover(c, args, before, owner)
        from tools.verification.c_news_model_lifecycle_cases import verify as lifecycle

        recovery_checks.extend(lifecycle(c, args, prepared))
        from tools.verification.c_news_cost_uow_cases import verify as verify_uow

        recovery_checks.extend(verify_uow(c, args))
        # Revocation/stale execution stops new work, but unused fees can close.
        with c.begin_nested() as revoked:
            c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
            c.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(p["fence"])))
            assert c.scalar(CLOSE, args) is True
            assert c.execute(COST, p).one() == owner
            assert c.execute(ACCOUNTING, p).one() == before
            revoked.rollback()
        assert c.scalar(CLOSE, args) is True
        assert c.scalar(CLOSE, args) is False
        closed = c.execute(ROW, p).one()
        assert closed[3:7] == ("released", "released", True, True)
        assert c.execute(TICKET, p).one()[0] == "finished"
        assert c.execute(COST, p).one() == owner
        assert c.execute(ACCOUNTING, p).one() == before
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.model_executions "
                    "WHERE operation_id=:operation"
                ),
                p,
            )
            == 0
        )
        success.rollback()
    assert c.execute(ROW, p).first() is None
    assert c.execute(TICKET, p).one() == ready
    assert c.execute(ACCOUNTING, p).one() == before
    return recovery_checks + [
        "C fees recapture saved evidence, plan, prompts and product identity",
        "C fees reject stale authority, missing permit, amount and unknown risk",
        "C reserve is unique; fixed model clock and daily counts preserved",
        "C closure is idempotent; revocation prevents new work",
    ]
