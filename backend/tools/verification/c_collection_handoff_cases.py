"""Publish C source custody and hand it to news in a rollback-only database."""

import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.collection_receipt import COLLECTION_TERMINAL
from game_market_intel.research_reports.competition_bindings import collection_payload
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.storage.postgresql.automatic_candidates import append_candidates
from game_market_intel.storage.postgresql.product_job_collection_handoff import HANDOFF
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from tools.verification.c_collection_source_cases import settle
from tools.verification.c_phase_handoff_cases import ACCOUNTING, READ, ROW, denied
from tools.verification.history_transport_cases import verify as verify_history
from tools.verification.product_job_execution_cases import LEASE
from tools.verification.strategy_fixtures import request_for

CALL = text("SELECT gmi.handoff_product_job_collection(:owner,:request)")
INPUT = text("SELECT gmi.read_automatic_news_input(:owner,:request,:execution)")
EVENTS = text("SELECT count(*) FROM gmi.product_job_events WHERE request_id=:request")


def verify(c, p, execution, target, receipt, raw, checkpoint, renewal):
    before = c.scalar(ROW, p)
    accounting = c.execute(ACCOUNTING, p).one()
    denied(c, CALL, p, "custody unavailable")
    assert c.scalar(ROW, p) == before
    # Publish through existing runtime interfaces; no source transport or forged
    # collected row. Missing auxiliary evidence still retains the valid root.
    c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
    with Session(bind=c, join_transaction_mode="create_savepoint") as session:
        repo = PostgresqlStrategyRepository(session, p["owner"], lambda: None)
        profile = receipt.plan.profiles[0].igdb_id
        released = settle(
            session,
            p,
            receipt,
            f"igdb-{profile}-token",
            provider="igdb",
            step=f"competition-igdb-{profile}",
            status=503,
        )
        for row in released.collection_receipts:
            if row.call.stage != "history" and row.state == "reserved":
                released = repo.collection_command(
                    receipt.report_id,
                    receipt.run_id,
                    "source_release",
                    call=row.call,
                    binding=receipt.binding_sha256,
                    plan=receipt.plan,
                )
        now = session.scalar(text("SELECT clock_timestamp()"))
        phase = append_candidates(session, execution, target, released, None, now=now)
        if receipt.plan.histories:
            verify_history(session, p, phase.receipt)
        settled = repo.collection_command(
            receipt.report_id,
            receipt.run_id,
            "release_unused",
            binding=phase.receipt.binding_sha256,
            plan=phase.receipt.plan,
        )
        now = session.scalar(text("SELECT clock_timestamp()"))
        base = build_bundle(
            request_for((raw,), now),
            {receipt.report_id: raw},
            receipt.plan.model_plan.source_grants,
            now=now,
        )
        bundle = CompetitionBundle(
            schema_version="strategy_evidence_v3",
            base=base,
            collected_at=now,
            discovery=None,
            decisions=(),
            profiles=(),
            histories=(),
            news_identities=(),
            collection_limitations=("Synthetic auxiliary acquisition unavailable.",),
        )
        payload = collection_payload(
            bundle,
            settled,
            expected_base=base,
            originals={receipt.report_id: raw},
            now=now,
        )
        saved = repo.publish_collection(settled, payload)
        assert saved.state == "collected" and saved.bundle_sha256 == bundle.sha256
        assert all(
            row.state in COLLECTION_TERMINAL for row in saved.collection_receipts
        )
        failed = saved.collection_receipts[0]
        assert failed.state == "settled" and failed.observation.status_code == 503
        assert repo.read_collection_bytes(receipt.report_id, receipt.run_id) == payload
        assert repo.publish_collection(settled, payload) == saved
        session.commit()
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    if receipt.plan.histories:
        events = c.execute(
            text(
                "SELECT action,collection_receipts "
                "FROM gmi.competition_collection_events "
                "WHERE run_id=:run AND action IN ('source_timeout','source_failure')"
            ),
            dict(run=receipt.run_id),
        ).all()
        assert len(events) == 1 and events[0][0] == "source_timeout"
        history = events[0][1][-1]
        assert history["state"] == "transport_timeout"
        assert history["observation"] is None and history["spent_usd_nano"] == 0
        recovered = c.scalar(
            text(
                "SELECT gmi.product_job_collection_checkpoint(j) "
                "FROM gmi.product_jobs j "
                "WHERE request_id=:request"
            ),
            p,
        )
        assert recovered == receipt.run_id
    document = c.scalar(INPUT, p | dict(execution=execution.sha256))
    captured = AutomaticNewsInput.capture(document)
    bound = captured.prepare(
        ProductExecutionContext(
            execution.owner_user_id, execution.attempt_id, execution.request_sha256
        ),
        execution.policy,
        now=c.scalar(text("SELECT clock_timestamp()")),
    )
    assert captured.bundle == bundle and bound.execution_sha256 == execution.sha256
    assert c.scalar(ROW, p) == before
    assert c.execute(ACCOUNTING, p).one() == accounting
    event_count = c.scalar(EVENTS, p)
    original = HANDOFF.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
    for anchor, replacement, message in (
        (
            "    RETURN content;",
            "    RAISE EXCEPTION 'Injected collection handoff failure';\n"
            "    RETURN content;",
            "Injected collection handoff failure",
        ),
        (
            "    stamp:=clock_timestamp();",
            "    stamp:=(value#>>'{current,deadline_at}')::timestamptz;",
            "phase deadline elapsed",
        ),
    ):
        assert original.count(anchor) == 1
        with c.begin_nested() as point:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            c.execute(text(original.replace(anchor, replacement, 1)))
            denied(c, CALL, p, message)
            assert c.scalar(ROW, p) == before
            assert c.scalar(EVENTS, p) == event_count
            assert c.execute(ACCOUNTING, p).one() == accounting
            point.rollback()
    for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
        with c.begin_nested() as point:
            c.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
            denied(c, CALL, p, "execution lease")
            assert c.scalar(ROW, p) == before
            point.rollback()
    resumed = []
    if renewal is not None:
        from tools.verification.c_phase_resume_cases import verify as verify_resume

        anchor = "    paused:=session_until IS NULL OR session_until<stamp+"
        assert original.count(anchor) == 1
        with c.begin_nested() as point:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            c.execute(
                text(
                    original.replace(
                        anchor,
                        "    session_until:=least(session_until,"
                        "stamp+interval '120 seconds');\n" + anchor,
                        1,
                    )
                )
            )
            paused_bytes = bytes(c.scalar(CALL, p))
            paused = c.scalar(ROW, p)
            assert paused["state"] == "awaiting_auth"
            assert paused["worker_id"] is paused["lease_expires_at"] is None
            assert paused["fence"] == before["fence"] + 1
            assert c.execute(ACCOUNTING, p).one() == accounting
            c.execute(text(LEASE), dict(worker="", fence=""))
            assert bytes(c.scalar(READ, p)) == paused_bytes
            resumed = verify_resume(c, p, renewal, paused_bytes)
            point.rollback()
    content = bytes(c.scalar(CALL, p))
    after = c.scalar(ROW, p)
    result = ProductJobCheckpoint.model_validate_json(content)
    result.require_continuation(checkpoint)
    assert len(result.completed) == 2 and result.current.phase == "news"
    assert result.completed[1].reference.operation_id == receipt.run_id
    assert result.completed[1].reference.content_sha256 == bundle.sha256
    assert result.current.started_at == result.completed[1].completed_at
    assert result.execution_deadline == checkpoint.execution_deadline
    assert after["revision"] == before["revision"] + 1
    assert after["fence"] == before["fence"] and after["state"] == "processing"
    assert bytes(c.scalar(CALL, p)) == content
    assert bytes(c.scalar(READ, p)) == content
    assert c.scalar(EVENTS, p) == event_count + 1
    assert c.execute(ACCOUNTING, p).one() == accounting
    # Hashes and source references cannot be replaced even by an internal writer.
    altered = json.loads(content)
    altered["completed"][1]["reference"]["content_sha256"] = "0" * 64
    denied(
        c,
        text(
            "SELECT gmi.validate_product_job_checkpoint(j,:content) "
            "FROM gmi.product_jobs j WHERE request_id=:request"
        ),
        p | dict(content=json.dumps(altered).encode()),
        "collection reference differs",
    )
    from tools.verification.c_news_source_cases import verify as verify_news_source

    source_results = verify_news_source(c, p, captured, result)
    return [
        *source_results,
        "ordinary IGDB failure retains root; configured independent history dispatches",
        *(
            [
                "both no-header history terminals consume one call "
                "without response/evidence",
                "foreign owner/binding, closed run and terminal replay refused; "
                "lost lease cannot advance",
                "history failure event independently read; "
                "root and B-to-C handoff preserved",
            ]
            if receipt.plan.histories
            else []
        ),
        "v3 bundle publishes, reads and replays through restricted runtime interfaces",
        "persisted B-to-C snapshot rederives a typed news binding without providers",
        "missing custody, stale fence and expired phase refuse collection handoff",
        "late handoff failure rolls back checkpoint/events with accounting unchanged",
        "collection enters news exactly once without resetting product clocks or fees",
        "changed collection digest is rejected against saved artifact custody",
        *(f"after collected-source pause: {item}" for item in resumed),
    ]
