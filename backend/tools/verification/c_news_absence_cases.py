"""Offline SQL absence publication, rollback and exact independent saved read."""

import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.news_collection_completion import (
    verify_news_absence,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.saved_news import (
    AbsentSavedNews,
    NewsJournalSeal,
    SavedNewsOutcome,
)
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot
from tools.verification.c_phase_handoff_cases import ACCOUNTING, READ, ROW, denied
from tools.verification.product_job_execution_cases import LEASE

CALL = text("SELECT gmi.publish_news_absence(:owner,:run,:revision,:payload)")
SAVED = text("SELECT * FROM gmi.read_saved_news_outcome(:owner,:report,:run)")
COUNT = text("SELECT count(*) FROM gmi.saved_news_outcomes WHERE run_id=:run")


def verify(c, p, captured, binding, journal):
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    before = c.execute(ACCOUNTING, p).one()
    prior_job = c.scalar(ROW, p)
    attempt = ProductAttempt.model_validate_json(json.dumps(before[0]))
    run = NewsCollectionRun.model_validate_json(json.dumps(journal))
    stamp = c.scalar(text("SELECT clock_timestamp()"))
    proof = verify_news_absence(
        captured.execution,
        binding.plan,
        attempt,
        run.collection_receipts,
        now=stamp,
    )
    saved = SavedNewsOutcome(
        owner_user_id=p["owner"],
        attempt_id=p["request"],
        request_sha256=run.request_sha256,
        original=binding.original,
        binding=binding,
        collection=run.collection_receipts,
        completed_at=stamp,
        outcome=AbsentSavedNews(proof=proof),
    )
    args = p | dict(
        run=run.run_id,
        report=run.report_id,
        revision=run.revision,
        payload=saved.to_bytes(),
    )
    denied(c, CALL, args | dict(owner=uuid4()), "publication unavailable")
    denied(c, CALL, args | dict(revision=run.revision - 1), "custody unavailable")
    invalid = saved.model_dump(mode="json")
    invalid["outcome"]["proof"]["collection_sha256"] = "0" * 64
    denied(
        c,
        CALL,
        args | dict(payload=json.dumps(invalid).encode()),
        "stored proof",
    )
    from tools.verification.c_news_time_cases import verify_absence_clock

    verify_absence_clock(c, CALL, args, stamp)
    assert c.execute(ACCOUNTING, p).one() == before
    assert c.scalar(ROW, p) == prior_job
    assert c.scalar(COUNT, args) == 0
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
            "test_news_handoff_failure CHECK(reason<>'progress') NOT VALID"
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        with c.begin_nested() as refused:
            try:
                c.execute(CALL, args)
            except DBAPIError as error:
                assert error.orig.sqlstate == "23514"
                assert error.orig.diag.constraint_name == "test_news_handoff_failure"
            else:
                raise AssertionError("Expected final phase event failure.")
            refused.rollback()
        assert c.execute(ACCOUNTING, p).one() == before
        assert c.scalar(ROW, p) == prior_job
        assert c.scalar(COUNT, args) == 0
        late.rollback()
    resume_checks = verify_pause(c, p, args, before, prior_job)
    from tools.verification.c_news_publication_uow_cases import verify as publish_uow

    application_checks = publish_uow(c, p, captured, run, reviewed=False)
    publication = c.scalar(CALL, args)
    raw_seal = publication["seal"]
    seal = NewsJournalSeal.model_validate_json(json.dumps(raw_seal))
    after = c.execute(ACCOUNTING, p).one()
    expected = attempt.accept_news_absence(proof)
    assert ProductAttempt.model_validate_json(json.dumps(after[0])) == expected
    released = sum(s.reserved_units for s in attempt.stages[2:4])
    assert after[1] == before[1] | dict(held_units=before[1]["held_units"] - released)
    assert after[2] == before[2]
    assert expected.original == attempt.original
    assert expected.successful_report is attempt.successful_report is False
    checkpoint_bytes = bytes(c.scalar(READ, p))
    checkpoint = ProductJobCheckpoint.model_validate_json(checkpoint_bytes)
    assert checkpoint.completed[-1].phase == "news"
    assert checkpoint.current is not None and checkpoint.current.phase == "strategy"
    assert checkpoint.completed[-1].reference.content_sha256 == saved.sha256
    assert c.scalar(CALL, args) == publication
    assert (
        ProductJobCheckpoint.model_validate_json(json.dumps(publication["checkpoint"]))
        == checkpoint
    )
    assert bytes(c.scalar(READ, p)) == checkpoint_bytes
    assert c.execute(ACCOUNTING, p).one() == after
    assert c.scalar(COUNT, args) == 1
    with c.begin_nested() as subsequent_journal:
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        assert (
            c.execute(
                text(
                    "UPDATE gmi.daily_product_attempts SET revision=revision+1,"
                    "updated_at=clock_timestamp() WHERE owner_user_id=:owner "
                    "AND attempt_id=:request"
                ),
                p,
            ).rowcount
            == 1
        )
        subsequent_journal.rollback()
    assert (
        c.scalar(
            text(
                "SELECT gmi.require_product_job_model_phase(:owner,:request,'strategy')"
            ),
            p,
        )
        is True
    )
    assert (
        c.scalar(
            text(
                "SELECT gmi.product_job_resumable(j) FROM gmi.product_jobs j "
                "WHERE owner_user_id=:owner AND request_id=:request"
            ),
            p,
        )
        is True
    )
    denied(c, CALL, args | dict(payload=saved.to_bytes() + b" "), "replay differs")
    denied(c, SAVED, args | dict(owner=uuid4()), "read unavailable")
    payload, read_seal, model_completion = c.execute(SAVED, args).one()
    assert bytes(payload) == saved.to_bytes() and read_seal == raw_seal
    assert model_completion is None
    snapshot = StoredNewsSnapshot.capture(
        bytes(payload),
        owner=p["owner"],
        report_id=run.report_id,
        context=saved.context,
        seal=seal,
        attempt=expected,
        model_completion=None,
    )
    assert snapshot.validate(captured.original_bytes, now=stamp) == saved
    with c.begin_nested() as stopped:
        c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
        assert bytes(c.execute(SAVED, args).one()[0]) == saved.to_bytes()
        assert (
            c.scalar(
                text(
                    "SELECT gmi.product_job_resumable(j) FROM gmi.product_jobs j "
                    "WHERE owner_user_id=:owner AND request_id=:request"
                ),
                p,
            )
            is False
        )
        stopped.rollback()
    return (
        [
            "known empty C seals typed outcome and advances strategy atomically",
            "unused C holds released; root, counts and global fees unchanged",
            "foreign/stale/revoked authority and forged proof rejected",
            "C absence rejects the exact plan cutoff without saving or releasing fees",
            "final event failure rolls back artifact, fees, attempt and checkpoint",
            "exact replay, independent typed saved read and stopped-policy read pass",
            "sealed C absence remains resumable with untouched strategy tail",
        ]
        + application_checks
        + resume_checks
    )


def verify_pause(c, p, args, accounting, prior_job, *, publish=CALL):
    from uuid import UUID

    from game_market_intel.storage.postgresql.product_job_news_handoff import HANDOFF

    original = HANDOFF.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
    old = "    paused:=session_until IS NULL"
    assert original.count(old) == 1
    modified = original.replace(
        old,
        "    session_until:=least(session_until,stamp+interval '1 second');\n" + old,
        1,
    )
    with c.begin_nested() as paused_scope:
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        c.execute(text(modified))
        publication = c.scalar(publish, args)
        seal = publication["seal"]
        paused = c.scalar(ROW, p)
        c.execute(text(LEASE), dict(worker="", fence=""))
        checkpoint = ProductJobCheckpoint.model_validate_json(bytes(c.scalar(READ, p)))
        assert paused["state"] == "awaiting_auth" and paused["worker_id"] is None
        assert paused["fence"] == prior_job["fence"] + 1
        assert checkpoint.current is None and checkpoint.completed[-1].phase == "news"
        assert (
            ProductJobCheckpoint.model_validate_json(
                json.dumps(publication["checkpoint"])
            )
            == checkpoint
        )
        after = c.execute(ACCOUNTING, p).one()
        assert (
            c.scalar(text("SELECT gmi.reauthorize_product_job(:owner,:request)"), p)[
                "state"
            ]
            == "recovering"
        )
        claimed = c.scalar(
            text("SELECT gmi.claim_product_job(:worker)"), dict(worker=uuid4())
        )
        current = p | dict(worker=UUID(claimed["worker_id"]), fence=claimed["fence"])
        c.execute(
            text(LEASE),
            dict(worker=str(current["worker"]), fence=str(current["fence"])),
        )
        resume = text("SELECT gmi.resume_product_job(:owner,:request,:worker,:fence)")
        denied(c, resume, p, "checkpoint is unavailable")
        assert c.scalar(resume, current)["started"] is True
        from tools.verification.c_worker_resume_cases import (
            verify as application_resume,
        )

        resume_check = application_resume(c, claimed)
        restored = ProductJobCheckpoint.model_validate_json(bytes(c.scalar(READ, p)))
        assert restored.completed == checkpoint.completed
        assert restored.current.phase == "strategy"
        assert restored.execution_deadline == checkpoint.execution_deadline
        assert c.execute(ACCOUNTING, p).one() == after
        assert c.execute(SAVED, args).one()[1] == seal
        paused_scope.rollback()
    assert c.execute(ACCOUNTING, p).one() == accounting
    assert c.scalar(ROW, p) == prior_job
    return [checkpoint.completed[-1].reference.kind + ": " + resume_check]
