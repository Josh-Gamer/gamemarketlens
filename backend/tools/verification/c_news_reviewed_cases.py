"""Reviewed C publication, exact saved read, rollback and resumed strategy."""

import json
from copy import deepcopy
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_events import (
    NewsEventCandidate,
    NewsEventQuote,
    build_event_input,
)
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDecision,
    NewsEventDraft,
    NewsEventReview,
    NewsRoleReceipt,
    event_review_input,
)
from game_market_intel.research_reports.saved_news import (
    NewsJournalSeal,
    NewsModelCompletion,
    ReviewedSavedNews,
    SavedNewsOutcome,
)
from game_market_intel.research_reports.strategy_contract import Wording, fingerprint
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot
from tools.verification.c_news_absence_cases import COUNT, SAVED, verify_pause
from tools.verification.c_phase_handoff_cases import ACCOUNTING, READ, ROW, denied
from tools.verification.product_job_execution_cases import LEASE

CALL = text("SELECT gmi.publish_reviewed_news(:owner,:run,:revision,:payload)")
RESUMABLE = text(
    "SELECT gmi.product_job_resumable(j) FROM gmi.product_jobs j "
    "WHERE owner_user_id=:owner AND request_id=:request"
)


def artifact_for(captured, *, incomplete=False):
    # Synthetic already-completed output; no provider or extra dispatch.
    wording = Wording(en="Bounded review.", zh_cn="有界审查。", zh_tw="有界審查。")
    records = captured.records
    event = NewsEventCandidate(
        event_id="synthetic-event",
        subject_id=records[0].request.subject_id,
        title=wording,
        summary=wording,
        state="undetermined",
        quotes=(
            NewsEventQuote(
                record_sha256=records[0].sha256, text=records[0].item.excerpt[:1200]
            ),
        ),
        occurred=None,
        planned=None,
        updated=None,
        relation="none",
        related_event_id=None,
    )
    draft = NewsEventDraft(events=(event,), limitations=wording)
    review = NewsEventReview(
        decisions=(
            NewsEventDecision(
                event_id=event.event_id,
                status="reject" if incomplete else "limited",
                reason=EventWording.model_validate(wording),
                checked_record_sha256=(records[0].sha256,),
            ),
        ),
        checked_record_sha256=tuple(row.sha256 for row in records),
        coverage="incomplete" if incomplete else "complete_for_retained_input",
        omitted_record_sha256=(records[0].sha256,) if incomplete else (),
        limitations=wording,
    )
    common = dict(
        owner_user_id=str(captured.binding.owner_user_id),
        product_request_id=str(captured.binding.attempt_id),
        synthetic=captured.binding.cost.synthetic,
    )
    now = captured.closed_at
    inputs = (
        build_event_input(records, **common, now=now),
        event_review_input(records, draft, **common, now=now),
    )
    roles = tuple(
        NewsRoleReceipt(
            role=role,
            input_sha256=fingerprint(supplied),
            output_sha256=fingerprint(output.model_dump(mode="json")),
            evidence_ids=tuple(row.evidence_id for row in records),
        )
        for role, supplied, output in zip(
            ("events_researcher", "evidence_reviewer"),
            inputs,
            (draft, review),
            strict=True,
        )
    )
    return NewsEventArtifact(
        **common,
        analysis_id="news-" + captured.binding.operation_id.hex,
        generated_at=now,
        records=records,
        draft=draft,
        review=review,
        roles=roles,
    )


def verify(c, p, captured):
    before = c.execute(ACCOUNTING, p).one()
    prior_job = c.scalar(ROW, p)
    journal = c.scalar(
        text(
            "SELECT gmi.read_news_collection(n.owner_user_id,n.report_id,n.run_id) "
            "FROM gmi.news_collection_runs n JOIN gmi.news_model_operations m "
            "USING(owner_user_id,run_id) WHERE m.operation_id=:operation"
        ),
        p,
    )
    run = NewsCollectionRun.model_validate_json(json.dumps(journal))
    artifact = artifact_for(captured)
    completed = captured.complete(artifact)
    saved = SavedNewsOutcome(
        owner_user_id=p["owner"],
        attempt_id=p["request"],
        request_sha256=run.request_sha256,
        original=run.binding.original,
        binding=run.binding,
        collection=run.collection_receipts,
        completed_at=completed.completed_at,
        outcome=ReviewedSavedNews(model=captured.binding, artifact=artifact),
    )
    args = p | dict(
        run=run.run_id,
        report=run.report_id,
        revision=run.revision,
        payload=saved.to_bytes(),
    )
    original = bytes(
        c.scalar(
            text(
                "SELECT content FROM gmi.automatic_report_artifacts "
                "WHERE owner_user_id=:owner AND report_id=:report "
                "AND artifact_kind='json'"
            ),
            args,
        )
    )
    denied(c, CALL, args | dict(owner=uuid4()), "publication unavailable")
    denied(c, CALL, args | dict(revision=run.revision - 1), "revision unavailable")
    for key in ("records", "owner_user_id", "analysis_id", "roles"):
        raw = saved.model_dump(mode="json")
        raw["outcome"]["artifact"][key] = (
            [] if key in ("records", "roles") else str(uuid4())
        )
        denied(c, CALL, args | dict(payload=json.dumps(raw).encode()), "artifact")
    raw = saved.model_dump(mode="json")
    raw["request_sha256"] = "0" * 64
    denied(c, CALL, args | dict(payload=json.dumps(raw).encode()), "envelope")
    with c.begin_nested() as stale:
        c.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(p["fence"])))
        denied(c, CALL, args, "execution lease")
        stale.rollback()
    with c.begin_nested() as revoked:
        c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
        denied(c, CALL, args, "policy unavailable")
        revoked.rollback()
    with c.begin_nested() as late:
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql(
            "ALTER TABLE gmi.product_job_events ADD CONSTRAINT "
            "test_reviewed_news_event CHECK(reason<>'progress') NOT VALID"
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        with c.begin_nested() as refused:
            try:
                c.execute(CALL, args)
            except DBAPIError as error:
                assert error.orig.sqlstate == "23514"
                assert error.orig.diag.constraint_name == "test_reviewed_news_event"
            else:
                raise AssertionError("Expected final event failure.")
            refused.rollback()
        assert c.execute(ACCOUNTING, p).one() == before
        assert c.scalar(ROW, p) == prior_job
        assert c.scalar(COUNT, args) == 0
        late.rollback()
    resume_checks = verify_pause(c, p, args, before, prior_job, publish=CALL)
    with c.begin_nested() as incomplete:
        partial_artifact = artifact_for(captured, incomplete=True)
        partial = SavedNewsOutcome.model_validate(
            saved.model_dump()
            | dict(
                outcome=ReviewedSavedNews(
                    model=captured.binding, artifact=partial_artifact
                )
            )
        )
        c.scalar(CALL, args | dict(payload=partial.to_bytes()))
        assert c.execute(ACCOUNTING, p).one() == before
        assert not captured.attempt.successful_report
        incomplete.rollback()
    publication = c.scalar(CALL, args)
    checkpoint_bytes = bytes(c.scalar(READ, p))
    checkpoint = ProductJobCheckpoint.model_validate_json(checkpoint_bytes)
    assert checkpoint.completed[-1].phase == "news"
    assert checkpoint.completed[-1].reference.kind == "news"
    assert checkpoint.completed[-1].reference.content_sha256 == saved.sha256
    assert checkpoint.current is not None and checkpoint.current.phase == "strategy"
    assert c.execute(ACCOUNTING, p).one() == before
    assert c.scalar(RESUMABLE, p) is True
    assert c.scalar(CALL, args) == publication
    assert (
        ProductJobCheckpoint.model_validate_json(json.dumps(publication["checkpoint"]))
        == checkpoint
    )
    assert bytes(c.scalar(READ, p)) == checkpoint_bytes
    assert c.scalar(COUNT, args) == 1
    denied(c, CALL, args | dict(payload=saved.to_bytes() + b" "), "replay differs")
    denied(c, SAVED, args | dict(owner=uuid4()), "read unavailable")
    payload, seal_value, completion_value = c.execute(SAVED, args).one()
    completion = NewsModelCompletion.model_validate_json(json.dumps(completion_value))
    seal = NewsJournalSeal.model_validate_json(json.dumps(seal_value))
    assert seal_value == publication["seal"]
    assert completion == completed and bytes(payload) == saved.to_bytes()
    snapshot = StoredNewsSnapshot.capture(
        bytes(payload),
        owner=p["owner"],
        report_id=run.report_id,
        context=saved.context,
        seal=seal,
        attempt=captured.attempt,
        model_completion=completion,
    )
    assert snapshot.validate(original, now=completed.completed_at) == saved
    invalid = deepcopy(completion_value)
    invalid["spent_usd_nano"][0] += 1
    with c.begin_nested() as corrupt:
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql(
            "GRANT UPDATE ON gmi.saved_news_outcomes TO gmi_auth_function_owner"
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        changed = c.execute(
            text(
                "UPDATE gmi.saved_news_outcomes "
                "SET model_completion=CAST(:value AS jsonb) "
                "WHERE owner_user_id=:owner AND run_id=:run"
            ),
            args | dict(value=json.dumps(invalid)),
        )
        assert changed.rowcount == 1
        denied(
            c,
            text(
                "SELECT gmi.validate_product_job_checkpoint("
                "j,j.execution_checkpoint_content) FROM gmi.product_jobs j "
                "WHERE owner_user_id=:owner AND request_id=:request"
            ),
            p,
            "sealed completion",
        )
        denied(c, SAVED, args, "Saved news outcome unavailable")
        corrupt.rollback()
    with c.begin_nested() as stopped:
        c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
        assert bytes(c.execute(SAVED, args).one()[0]) == saved.to_bytes()
        assert c.scalar(RESUMABLE, p) is False
        stopped.rollback()
    assert c.execute(ACCOUNTING, p).one() == before
    return [
        "reviewed C atomically saves exact artifact/completion and advances strategy",
        "reviewed C rejects forged input, stale lease, policy and revision",
        "reviewed C final event rollback preserves original, accounting and task",
        "reviewed C reauthentication resumes sealed history without redispatch",
        "incomplete C review is saved without complete-success or fee changes",
        "reviewed C exact replay, owner read and sealed completion integrity pass",
    ] + resume_checks
