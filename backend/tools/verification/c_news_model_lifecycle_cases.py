"""Native C fee/receipt lifecycle, with explicit typed daily-claim fixtures.

No provider transport, runtime adapter or complete C result is claimed here.
"""

import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    ProductExecutionBinding,
)
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.storage.postgresql.news_cost_execution import (
    PostgresqlNewsModelCostRepository,
)
from tools.verification.c_news_cost_recovery_cases import EXPIRE, REAP, RECOVERED
from tools.verification.c_news_model_cost_cases import COST, ROW, TICKET, encode
from tools.verification.c_news_model_queue_cases import BIND
from tools.verification.c_phase_handoff_cases import ACCOUNTING, denied
from tools.verification.product_job_execution_cases import LEASE
from tools.verification.product_job_terminal_cases import write_fixture

COMMAND = text(
    "SELECT gmi.news_model_cost_command("
    ":owner,:operation,:digest,:action,:stage,:amount)"
)
RECORD = text(
    "SELECT gmi.record_model_execution(:owner,'news',:operation,:stage,"
    "CAST(:model AS jsonb),CAST(:observation AS jsonb))"
)
COMPLETE = text(
    "SELECT gmi.record_bound_daily_product(:owner,:request,:hash,'news',"
    ":operation,:stage,CAST(:model AS jsonb),:amount)"
)
RELEASE = text("SELECT gmi.release_model_execution(:owner,'news',:operation)")
INPUT = text("SELECT gmi.read_running_news_model_input(:owner,:request)")


def arguments(p, stage):
    request = ModelRequestBinding(
        operation_id=p["operation"],
        stage=stage,
        model="synthetic-model",
        request_sha256=("a" if stage == "extraction" else "b") * 64,
    )
    return p | dict(
        stage=stage,
        action="dispatch",
        amount=None,
        model=request.model_dump_json(),
        observation=None,
    )


def claim(c, p):
    # Explicit fixture only. The later runtime admission must commit this claim
    # with fee dispatch and registration before giving transport permission.
    before = c.execute(ACCOUNTING, p).one()[0]
    attempt = ProductAttempt.model_validate_json(json.dumps(before))
    binding = ModelRequestBinding.model_validate_json(p["model"])
    claimed = attempt.claim_bound(
        ProductExecutionBinding(kind="news", request=binding),
        c.scalar(text("SELECT clock_timestamp()")),
    )
    write_fixture(c, p, claimed)
    return claimed


def observe(c, p):
    value = dict(
        binding=json.loads(p["model"]),
        response_id="resp_synthetic_" + uuid4().hex,
        status="completed",
        response_sha256="c" * 64,
    )
    assert c.scalar(RECORD, p | dict(observation=json.dumps(value))) is True


def verify(c, p, prepared):
    initial = c.execute(ACCOUNTING, p).one()
    owner = c.execute(COST, p).one()
    row = c.execute(ROW, p).one()
    ticket = c.execute(TICKET, p).one()
    expected = encode([r.model_dump(mode="json") for r in prepared.records])
    # Actual repository SQL with isolated savepoint ownership. Daily claim is
    # still the explicit typed fixture: whole runtime composition is not claimed.
    with Session(bind=c, join_transaction_mode="create_savepoint") as session:
        repository = PostgresqlNewsModelCostRepository(
            session, p["owner"], lambda: None
        )
        frozen = NewsModelBinding.model_validate_json(p["binding"])
        for index, stage in enumerate(("extraction", "synthesis"), 1):
            repository.require_binding(frozen)
            args = arguments(p, stage)
            repository.command(frozen, "dispatch", stage)
            assert c.scalar(RECORD, args) is True
            claim(c, args)
            c.scalar(COMPLETE, args)
            observe(c, args)
            repository.command(frozen, "settle", stage, index)
            repository.command(frozen, "settle", stage, index)
            c.scalar(COMPLETE, args | dict(model=None, amount=index))
        repository.require_binding(frozen)
        repository.command(frozen, "close")
        repository.command(frozen, "close")
        assert c.execute(COST, p).one() == (
            owner[0] + 3,
            owner[1] - row[1] - row[2],
            owner[2] - 1,
        )
        session.rollback()
    assert c.execute(ROW, p).one() == row
    assert c.execute(ACCOUNTING, p).one() == initial
    first = arguments(p, "extraction")
    second = arguments(p, "synthesis")
    close = p | dict(action="close", stage=None, amount=None)
    assert bytes(c.scalar(INPUT, p)) == expected
    denied(c, COMMAND, first | dict(digest="0" * 64), "binding differs")
    denied(c, COMMAND, first | dict(owner=uuid4()), "command unavailable")
    denied(c, COMMAND, first | dict(amount=0), "command unavailable")
    denied(c, COMMAND, second, "dispatch sequence unavailable")
    with c.begin_nested() as stale:
        c.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(p["fence"])))
        denied(c, COMMAND, first, "execution lease")
        stale.rollback()
    with c.begin_nested() as disabled:
        c.exec_driver_sql("RESET ROLE")
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        denied(c, COMMAND, first, "current admission unavailable")
        disabled.rollback()
    with c.begin_nested() as missing:
        c.exec_driver_sql("RESET ROLE")
        c.execute(
            text("DELETE FROM gmi.news_collection_projections WHERE run_id=:run"),
            dict(run=prepared.journal.run_id),
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        denied(c, COMMAND, first, "projection inventory differs")
        missing.rollback()
    with c.begin_nested() as expired:
        c.exec_driver_sql("RESET ROLE")
        c.execute(
            text(
                "UPDATE gmi.news_model_operations SET "
                "created_at=statement_timestamp()-interval '271 seconds',"
                "deadline_at=statement_timestamp()-interval '1 second' "
                "WHERE operation_id=:operation"
            ),
            p,
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        denied(c, COMMAND, first, "continuation binding unavailable")
        expired.rollback()
    assert c.execute(ROW, p).one() == row
    assert c.execute(COST, p).one() == owner

    from tools.verification.c_news_model_recovery_cases import verify as recover

    recovery_checks = []
    with c.begin_nested() as unknown:
        assert c.scalar(COMMAND, first) is True
        denied(
            c,
            RECORD,
            first | dict(model=first["model"].replace("a" * 64, "bad")),
            "request binding unavailable",
        )
        assert c.scalar(RECORD, first) is True
        claim(c, first)
        denied(c, COMMAND, first, "dispatch sequence unavailable")
        denied(
            c,
            COMMAND,
            first | dict(action="settle", amount=0),
            "settlement evidence unavailable",
        )
        # Missing observation is not proof of no invocation or zero usage.
        assert c.scalar(COMMAND, close) is True
        assert c.scalar(COMMAND, close) is False
        assert c.execute(ROW, p).one()[3:7] == ("dispatched", "released", True, False)
        assert c.execute(COST, p).one() == (owner[0], owner[1] - row[2], owner[2])
        with c.begin_nested() as risk_disabled:
            c.exec_driver_sql("RESET ROLE")
            c.execute(text("UPDATE gmi.model_risk_control SET enabled=false"))
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            assert c.scalar(RELEASE, p) is False
            assert c.execute(COST, p).one()[2] == owner[2]
            risk_disabled.rollback()
        denied(c, COMMAND, first, "fees are closed")
        with c.begin_nested() as isolated:
            assert c.scalar(RELEASE, p) is True
            assert c.scalar(RELEASE, p) is False
            assert c.execute(COST, p).one() == (
                owner[0],
                owner[1] - row[2],
                owner[2] - 1,
            )
            assert (
                c.scalar(
                    text(
                        "SELECT held_units FROM gmi.model_risk_isolations "
                        "WHERE kind='news' AND operation_id=:operation"
                    ),
                    p,
                )
                == row[1]
            )
            recovery_checks.extend(recover(c, first))
            isolated.rollback()
        with c.begin_nested() as terminal:
            observe(c, first)
            assert c.scalar(RELEASE, p) is True
            assert c.scalar(RELEASE, p) is False
            assert c.execute(TICKET, p).one()[0] == "finished"
            assert c.execute(COST, p).one() == (
                owner[0],
                owner[1] - row[2],
                owner[2] - 1,
            )
            assert c.execute(ROW, p).one()[3:7] == (
                "dispatched",
                "released",
                True,
                True,
            )
            terminal.rollback()
        c.exec_driver_sql("RESET ROLE")
        c.execute(EXPIRE, p)
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert c.scalar(REAP) >= 1
        assert c.execute(RECOVERED, p).one() == (0, row[1])
        assert c.execute(COST, p).one() == (owner[0], owner[1] - row[2], owner[2] - 1)
        assert (
            c.scalar(
                text(
                    "SELECT held_units FROM gmi.model_risk_isolations "
                    "WHERE kind='news' AND operation_id=:operation "
                    "AND resolved_at IS NULL"
                ),
                p,
            )
            == row[1]
        )
        assert (
            c.scalar(text("SELECT gmi.model_risk_availability(:owner,0)"), p)
            == "owner_risk_cooldown"
        )
        assert c.scalar(REAP) == 0
        assert c.execute(ACCOUNTING, p).one()[1] == initial[1]
        unknown.rollback()

    with c.begin_nested() as settled:
        for index, args in enumerate((first, second), start=1):
            assert c.scalar(BIND, args | dict(bind=False)) is True
            assert c.scalar(COMMAND, args) is True
            assert c.scalar(RECORD, args) is True
            claim(c, args)
            if index == 2:
                with c.begin_nested() as review_unknown:
                    assert c.scalar(COMMAND, close) is True
                    assert c.scalar(RELEASE, p) is True
                    isolated_amount = c.scalar(
                        text(
                            "SELECT held_units FROM gmi.model_risk_isolations "
                            "WHERE kind='news' AND operation_id=:operation"
                        ),
                        p,
                    )
                    assert isolated_amount == row[2]
                    assert c.execute(COST, p).one() == (
                        owner[0] + 1,
                        owner[1] - row[1],
                        owner[2] - 1,
                    )
                    recovery_checks.extend(recover(c, second))
                    review_unknown.rollback()
            result = c.scalar(COMPLETE, args)
            assert result["result"] is None
            observe(c, args)
            denied(
                c,
                COMMAND,
                args | dict(action="settle", amount=10**15),
                "settlement evidence unavailable",
            )
            before_fee = c.execute(COST, p).one()
            with c.begin_nested() as broken:
                c.exec_driver_sql("RESET ROLE")
                c.execute(
                    text(
                        "UPDATE gmi.research_cost_owners SET held_units=0 "
                        "WHERE owner_user_id=:owner"
                    ),
                    p,
                )
                c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                denied(
                    c,
                    COMMAND,
                    args | dict(action="settle", amount=index),
                    "owner settlement unavailable",
                )
                assert c.execute(ROW, p).one()[3 + index - 1] == "dispatched"
                broken.rollback()
            assert c.execute(COST, p).one() == before_fee
            with c.begin_nested() as revoked:
                c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
                assert (
                    c.scalar(COMMAND, args | dict(action="settle", amount=index))
                    is True
                )
                revoked.rollback()
            assert c.scalar(COMMAND, args | dict(action="settle", amount=index)) is True
            assert (
                c.scalar(COMMAND, args | dict(action="settle", amount=index)) is False
            )
            denied(
                c,
                COMMAND,
                args | dict(action="settle", amount=index + 1),
                "settlement changed",
            )
            completed = c.scalar(COMPLETE, args | dict(model=None, amount=index))
            assert completed["result"] is None
            assert bytes(c.scalar(INPUT, p)) == expected
        assert c.execute(ROW, p).one()[3:7] == ("settled", "settled", False, False)
        assert c.scalar(COMMAND, close) is True
        assert c.scalar(COMMAND, close) is False
        assert c.execute(COST, p).one() == (
            owner[0] + 3,
            owner[1] - row[1] - row[2],
            owner[2] - 1,
        )
        assert c.execute(TICKET, p).one()[0] == "finished"
        after = c.execute(ACCOUNTING, p).one()
        assert after[1]["paid_attempts"] == initial[1]["paid_attempts"]
        assert after[1]["successful_reports"] == initial[1]["successful_reports"] == 0
        assert after[1]["spent_units"] == initial[1]["spent_units"] + 3
        assert after[1]["held_units"] == initial[1]["held_units"] - row[1] - row[2]
        assert after[0]["result"] is None and after[0]["closed_at"] is None
        settled.rollback()
    assert c.execute(ROW, p).one() == row
    assert c.execute(TICKET, p).one() == ticket
    assert c.execute(COST, p).one() == owner
    assert c.execute(ACCOUNTING, p).one() == initial
    return recovery_checks + [
        "C repository reads exact binding and executes both fees without raw rows",
        "C dispatch preserves saved custody/fixed cutoff and rejects stale authority",
        "C native fees/daily settlement preserve one attempt and no success",
        "C known settlement is idempotent; late counter fault rolls back atomically",
        "C unknown close keeps money; release needs terminal proof or risk isolation",
        "C unknown expiry isolates risk; terminal release never invents actual usage",
    ]
