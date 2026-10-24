"""Native application publication and ambiguous-commit recovery; synthetic only."""

import asyncio
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import event, text
from sqlalchemy.orm import Session

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.saved_news import SavedNewsOutcome
from game_market_intel.services.news_publication import DurableNewsPublication
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from tools.verification.c_news_absence_cases import COUNT
from tools.verification.c_news_cost_uow_cases import application, fail_after
from tools.verification.c_news_reviewed_cases import artifact_for
from tools.verification.c_phase_handoff_cases import ACCOUNTING, READ, ROW


@contextmanager
def lose_ack(c, marker):
    wrote, lost = [], []

    def writing(_c, _cursor, statement, _params, _context, _many):
        if marker in statement:
            wrote.append(True)

    def committed(session):
        if wrote and not session.in_nested_transaction():
            lost.append(True)
            raise RuntimeError("Injected publication commit acknowledgement loss")

    event.listen(c, "after_cursor_execute", writing)
    event.listen(Session, "after_commit", committed)
    try:
        yield lost
    finally:
        event.remove(c, "after_cursor_execute", writing)
        event.remove(Session, "after_commit", committed)


@contextmanager
def pause_next_phase(c, enabled):
    if enabled:
        from game_market_intel.storage.postgresql.product_job_news_handoff import (
            HANDOFF,
        )

        original = HANDOFF.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
        marker = "    paused:=session_until IS NULL"
        assert original.count(marker) == 1
        modified = original.replace(
            marker,
            "    session_until:=least(session_until,stamp+interval '1 second');\n"
            + marker,
            1,
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        c.execute(text(modified))
    yield


def verify(c, p, before, journal, *, reviewed):
    context = ProductExecutionContext(p["owner"], p["request"], journal.request_sha256)
    args = p | dict(run=journal.run_id)
    prior = c.execute(ACCOUNTING, p).one()
    job = c.scalar(ROW, p)
    assert c.scalar(COUNT, args) == 0
    prior_checkpoint = ProductJobCheckpoint.model_validate_json(
        bytes(c.scalar(READ, p))
    )
    quote = ProductJobQuote.model_validate_json(
        bytes(
            c.scalar(
                text(
                    "SELECT quote_content FROM gmi.product_jobs "
                    "WHERE owner_user_id=:owner AND request_id=:request"
                ),
                p,
            )
        )
    )
    marker = (
        "SELECT gmi.publish_reviewed_news"
        if reviewed
        else "SELECT gmi.publish_news_absence"
    )
    cases = (
        ("post_write", "lost_ack", "normal", "incomplete", "pause", "pause_lost_ack")
        if reviewed
        else ("post_write", "lost_ack", "normal", "pause", "pause_lost_ack")
    )
    for case in cases:
        paused = case.startswith("pause")
        with c.begin_nested() as scenario, pause_next_phase(c, paused):
            with application(c, p) as (factory, _proof):
                with factory(p["owner"]) as uow:
                    completion = uow.news_outcomes.capture(
                        journal, reviewed=reviewed
                    ).completion
                artifact = (
                    artifact_for(completion, incomplete=case == "incomplete")
                    if completion is not None
                    else None
                )
                service = DurableNewsPublication(
                    factory, InlineResearchReportExecutor(), context, check=lambda: None
                )

                def publish():
                    return asyncio.run(
                        service.publish(
                            before,
                            journal,
                            artifact,
                            quote=quote,
                            checkpoint=prior_checkpoint,
                        )
                    )

                if case == "post_write":
                    with fail_after(c, marker) as reached:
                        try:
                            publish()
                        except Exception:
                            assert reached == [True] and not service._uncertain
                        else:
                            raise AssertionError("Post-write failure returned a result")
                    assert c.scalar(COUNT, args) == 0
                    assert c.execute(ACCOUNTING, p).one() == prior
                    assert c.scalar(ROW, p) == job
                else:
                    if case in {"lost_ack", "pause_lost_ack"}:
                        with lose_ack(c, marker) as lost:
                            try:
                                publish()
                            except ResearchCostUncertain:
                                assert lost == [True] and service._uncertain
                            else:
                                raise AssertionError("Lost commit returned success")
                        try:
                            publish()
                        except ResearchCostUncertain:
                            pass
                        else:
                            raise AssertionError("Unknown commit was replayed")
                    else:
                        published = publish()
                        try:
                            publish()
                        except ResearchCostUnavailable:
                            pass
                        else:
                            raise AssertionError("Old publication object was reused")
                    with factory(p["owner"]) as uow:
                        saved = uow.news_outcomes.read(
                            context, journal.report_id, journal.run_id
                        )
                    value = saved.validate(
                        before.original_bytes,
                        now=c.scalar(text("SELECT clock_timestamp()")),
                    )
                    assert isinstance(value, SavedNewsOutcome)
                    if case not in {"lost_ack", "pause_lost_ack"}:
                        assert saved == published.snapshot
                        assert published.progress.execution == before.execution
                        assert published.progress.attempt == saved.attempt
                        assert published.progress.awaiting_authentication == paused
                        assert published.progress.released_worker == (
                            (UUID(job["worker_id"]), job["fence"]) if paused else None
                        )
                    assert c.scalar(COUNT, args) == 1
                    assert value.outcome.kind == (
                        "reviewed" if reviewed else "no_evidence"
                    )
                    assert saved.attempt.original == before.attempt.original
                    assert not saved.attempt.successful_report
                    after = c.execute(ACCOUNTING, p).one()
                    assert after[2] == prior[2]  # No new global fees or model permit.
                    assert after[1]["paid_attempts"] == prior[1]["paid_attempts"]
                    assert (
                        after[1]["successful_reports"] == prior[1]["successful_reports"]
                    )
                    # Independent verifier read does not reuse the fenced worker API.
                    current_job = c.scalar(ROW, p)
                    checkpoint = ProductJobCheckpoint.model_validate_json(
                        bytes.fromhex(current_job["execution_checkpoint_content"][2:])
                    )
                    if paused:
                        assert checkpoint.current is None
                        assert current_job["state"] == "awaiting_auth"
                        assert current_job["worker_id"] is None
                        assert current_job["fence"] == job["fence"] + 1
                        from tools.verification.c_phase_handoff_cases import denied

                        denied(c, READ, p, "checkpoint worker differs")
                    else:
                        assert checkpoint.current.phase == "strategy"
                        assert (
                            ProductJobCheckpoint.model_validate_json(
                                bytes(c.scalar(READ, p))
                            )
                            == checkpoint
                        )
                    if case not in {"lost_ack", "pause_lost_ack"}:
                        assert published.progress.checkpoint == checkpoint
                    assert checkpoint.completed[-1].phase == "news"
                    assert (
                        checkpoint.completed[-1].reference.content_sha256
                        == value.sha256
                    )
                    assert c.scalar(ROW, p)["phase"] == job["phase"]
                    if reviewed:
                        assert after == prior
                        assert value.outcome.artifact == artifact
                    else:
                        released = sum(
                            s.reserved_units for s in before.attempt.stages[2:4]
                        )
                        assert (
                            after[1]["held_units"] == prior[1]["held_units"] - released
                        )
            scenario.rollback()
        assert c.scalar(COUNT, args) == 0
        assert c.execute(ACCOUNTING, p).one() == prior
        assert c.scalar(ROW, p) == job
    label = "reviewed" if reviewed else "absence"
    return [
        f"C {label} application publication rolls back a post-write fault",
        f"C {label} lost commit is readable and cannot redispatch or repay",
        f"C {label} real UoW read matches original, next phase and unchanged counts",
        f"C {label} acknowledged pause returns exact history and released worker/fence",
        f"C {label} lost pause acknowledgement keeps custody without a success receipt",
    ]
