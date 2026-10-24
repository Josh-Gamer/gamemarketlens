"""Independent completion recapture after real C application settlement."""

import json
from copy import deepcopy
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.research_reports.news_completion_input import NewsCompletionInput
from tools.verification.c_phase_handoff_cases import denied
from tools.verification.product_job_execution_cases import LEASE

CALL = text("SELECT gmi.capture_news_model_completion(:owner,:request)")
PROGRESS = text(
    "SELECT gmi.require_completed_news_progress(:owner,:request,CAST(:state AS jsonb))"
)


def verify(c, p):
    from tools.verification.c_news_cost_uow_cases import snapshot

    before = snapshot(c, p)
    raw = c.scalar(CALL, p)
    captured = NewsCompletionInput.model_validate_json(json.dumps(raw))
    assert captured.attempt.model_dump(mode="json") == before[0][0]
    assert tuple(row.status for row in captured.observations) == (
        "completed",
        "completed",
    )
    assert captured.spent_usd_nano == (1, 2)
    assert captured.records and not captured.attempt.successful_report
    assert captured.attempt.result is None and captured.attempt.closed_at is None
    assert snapshot(c, p) == before
    # Neither SQL nor typed read substitutes current totals for exact stage usage.
    for key, value in (
        ("actual_units", 0),
        ("actual_units", None),
        ("cost_policy", None),
    ):
        state = deepcopy(raw["attempt"])
        state["stages"][2][key] = value
        denied(c, PROGRESS, p | dict(state=json.dumps(state)), "stored evidence")
    denied(c, CALL, p | dict(owner=uuid4()), "unavailable")
    with c.begin_nested() as stale:
        c.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(p["fence"])))
        denied(c, CALL, p, "execution lease")
        stale.rollback()
    with c.begin_nested() as revoked:
        c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
        denied(c, CALL, p, "policy unavailable")
        revoked.rollback()
    for status in ("incomplete", "failed", "cancelled"):
        with c.begin_nested() as terminal:
            c.execute(
                text(
                    "UPDATE gmi.model_executions SET remote_status=:status,"
                    "observation=jsonb_set(observation,'{status}',"
                    "to_jsonb(CAST(:status AS text))) WHERE kind='news' "
                    "AND operation_id=:operation AND stage='synthesis'"
                ),
                p | dict(status=status),
            )
            denied(c, CALL, p, "stored evidence")
            terminal.rollback()
    with c.begin_nested() as missing:
        c.execute(
            text(
                "UPDATE gmi.model_executions SET observation=NULL,response_id=NULL,"
                "remote_status='unknown' WHERE kind='news' "
                "AND operation_id=:operation AND stage='synthesis'"
            ),
            p,
        )
        denied(c, CALL, p, "stored evidence")
        missing.rollback()
    assert snapshot(c, p) == before
    recaptured = NewsCompletionInput.model_validate_json(json.dumps(c.scalar(CALL, p)))
    assert recaptured.model_dump(exclude={"captured_at"}) == captured.model_dump(
        exclude={"captured_at"}
    )
    assert recaptured.captured_at >= captured.captured_at
    assert snapshot(c, p) == before
    from tools.verification.c_news_reviewed_cases import verify as publication

    with c.begin_nested() as published:
        publication_checks = publication(c, p, recaptured)
        published.rollback()
    assert snapshot(c, p) == before
    return publication_checks + [
        "C completed-model recapture checks observations, custody and exact fees",
        "C paid incomplete/failed/cancelled/missing responses cannot complete",
        "C completion rejects stale worker, policy and fee changes without writes",
    ]
