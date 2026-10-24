"""Native saved-input -> shared queue -> C reservation/dispatch composition."""

from contextlib import contextmanager

from sqlalchemy import event, text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.news_model_admission import NewsModelAdmission
from tools.verification.c_news_cost_uow_cases import application, fail_after
from tools.verification.c_news_cost_uow_cases import verify as verify_dispatch
from tools.verification.c_news_model_cost_cases import COST, ROW, TICKET, encode
from tools.verification.c_news_model_queue_cases import LINKS
from tools.verification.c_phase_handoff_cases import ACCOUNTING


@contextmanager
def lose_reservation_ack(c):
    reserved, lost = [], []

    def wrote(_connection, _cursor, statement, _parameters, _context, _many):
        if "SELECT gmi.reserve_news_models" in statement:
            reserved.append(True)

    def committed(session):
        if reserved and not session.in_nested_transaction():
            lost.append(True)
            raise RuntimeError("Injected lost C reservation acknowledgement")

    event.listen(c, "after_cursor_execute", wrote)
    event.listen(Session, "after_commit", committed)
    try:
        yield lost
    finally:
        event.remove(c, "after_cursor_execute", wrote)
        event.remove(Session, "after_commit", committed)


def no_wait(_seconds):
    raise AssertionError("Synthetic fixture unexpectedly waited for model capacity")


def verify(c, p, prepared):
    accounting = c.execute(ACCOUNTING, p).one()
    cost = c.execute(COST, p).one()
    assert c.scalar(LINKS, p) == 0
    results = []
    for fault in ("post_write", "lost_ack", "none"):
        with c.begin_nested() as point:
            with application(c, p) as (factory, _proof):
                queue = PostgresqlModelQueue(factory, wait=no_wait)
                admission = NewsModelAdmission(
                    factory,
                    queue,
                    clock=lambda: c.scalar(text("SELECT clock_timestamp()")),
                )
                if fault == "post_write":
                    with fail_after(c, "SELECT gmi.reserve_news_models") as reached:
                        try:
                            admission.reserve(prepared)
                        except ResearchCostUnavailable:
                            assert reached == [True]
                        else:
                            raise AssertionError(
                                "Failed reservation returned a capability"
                            )
                    assert c.scalar(LINKS, p) == 1
                    operation = c.scalar(
                        text(
                            "SELECT operation_id FROM gmi.daily_product_operations "
                            "WHERE owner_user_id=:owner AND attempt_id=:request "
                            "AND kind='news'"
                        ),
                        p,
                    )
                    args = p | dict(operation=operation)
                    assert c.execute(ROW, args).first() is None
                    assert c.execute(TICKET, args).one()[0] == "cancelled"
                    assert c.execute(COST, p).one() == cost
                    assert c.execute(ACCOUNTING, p).one() == accounting
                elif fault == "lost_ack":
                    with lose_reservation_ack(c) as lost:
                        try:
                            admission.reserve(prepared)
                        except ResearchCostUncertain:
                            assert lost == [True]
                        else:
                            raise AssertionError("Unknown commit returned a capability")
                    operation = c.scalar(
                        text(
                            "SELECT operation_id FROM gmi.daily_product_operations "
                            "WHERE owner_user_id=:owner AND attempt_id=:request "
                            "AND kind='news'"
                        ),
                        p,
                    )
                    args = p | dict(operation=operation)
                    saved = c.execute(ROW, args).one()
                    assert saved[3:7] == ("reserved", "reserved", False, False)
                    assert c.execute(TICKET, args).one()[0] == "running"
                    assert c.execute(COST, p).one() == (
                        cost[0],
                        cost[1] + saved[1] + saved[2],
                        cost[2] + 1,
                    )
                    # Original link and fee survive an acknowledgement loss,
                    # but no execution/attempt/success is fabricated.
                    assert c.execute(ACCOUNTING, p).one()[:2] == accounting[:2]
                    assert (
                        c.scalar(
                            text(
                                "SELECT count(*) FROM gmi.model_executions "
                                "WHERE kind='news' AND operation_id=:operation"
                            ),
                            args,
                        )
                        == 0
                    )
                else:
                    reservation = admission.reserve(prepared)
                    binding = reservation.binding
                    args = p | dict(
                        operation=binding.operation_id,
                        binding=encode(binding.model_dump(mode="json")),
                        digest=binding.sha256,
                    )
                    assert reservation.records == prepared.records
                    assert reservation.operation.product == binding.context
                    assert c.execute(ROW, args).one()[:3] == (
                        binding.sha256,
                        binding.cost.reserve("extraction"),
                        binding.cost.reserve("synthesis"),
                    )
                    assert c.execute(TICKET, args).one()[0] == "running"
                    assert c.execute(ACCOUNTING, p).one()[:2] == accounting[:2]
                    assert c.execute(COST, p).one() == (
                        cost[0],
                        cost[1] + binding.reservation_usd_nano,
                        cost[2] + 1,
                    )
                    results.extend(verify_dispatch(c, args))
                    reservation.admission.close(reservation.operation)
                    assert c.execute(COST, p).one() == cost
                    assert c.execute(ACCOUNTING, p).one() == accounting
                    assert c.execute(TICKET, args).one()[0] == "finished"
            point.rollback()
        assert c.scalar(LINKS, p) == 0
        assert c.execute(ACCOUNTING, p).one() == accounting
        assert c.execute(COST, p).one() == cost
    return results + [
        "C application binds original request before shared queue and fee reserve",
        "C post-reserve write failure rolls back fees and cancels only ready ticket",
        "C lost reserve acknowledgement retains fees/queue and grants no call",
        "C reserved application result composes with two-stage UoW dispatch",
    ]
