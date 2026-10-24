"""Rollback-only saved-root fixtures; storage handoff, not canonical C generation."""

import json
from hashlib import sha256
from uuid import uuid4

from sqlalchemy import insert, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import DailyUsage
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.joint_contract import digest as identity_digest
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.published_results import (
    canonical_public_json_bytes,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    regeneration_scope_sha256,
)
from game_market_intel.research_reports.report_history_validation import (
    validate_active_report,
)
from game_market_intel.storage.postgresql.product_job_phase_handoff import HANDOFF
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from tools.verification.product_job_execution_cases import GATE, LEASE
from tools.verification.product_job_terminal_cases import write_fixture

CALL = text("SELECT gmi.handoff_product_job_research(:owner,:request)")
ROW = text("SELECT to_jsonb(j) FROM gmi.product_jobs j WHERE request_id=:request")
READ = text("SELECT gmi.read_product_job_checkpoint(:owner,:request)")
ACCOUNTING = text(
    "SELECT state,(SELECT usage FROM gmi.daily_product_days "
    "WHERE owner_user_id=:owner AND day=a.day),"
    "(SELECT jsonb_build_array(spent_units,held_units,active_count) "
    "FROM gmi.research_cost_control) FROM gmi.daily_product_attempts a "
    "WHERE owner_user_id=:owner AND attempt_id=:request"
)


def denied(c, statement, p, message):
    try:
        with c.begin_nested():
            c.execute(statement, p)
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001" and message in str(error.orig)
    else:
        raise AssertionError("Invalid research handoff was accepted")


def verify(c, p, command, attempt, root_fixture, renewal_proof):
    from tools.verification.c_phase_resume_cases import verify as verify_resume

    reports = AutomaticReportRow.__table__
    artifacts = AutomaticReportArtifactRow.__table__
    # Captured by the synthetic fixture owner before the restricted transaction;
    # the worker must not read another account's source snapshot through RLS.
    source, saved = root_fixture
    assert len(saved) == 2
    c.execute(text(LEASE), dict(worker=str(p["worker"]), fence=str(p["fence"])))
    initial = c.scalar(ROW, p)
    denied(c, CALL, p, "saved, settled root")
    assert c.scalar(ROW, p) == initial
    operation = uuid4()
    assert c.scalar(text(GATE), p | dict(operation=operation, bind=True))
    report = "report-" + identity_digest(str(operation))[:12]
    # A cloned publication must also carry the new report ID inside its typed
    # JSON artifact; DB keys alone are insufficient collection evidence.
    saved = [dict(a) for a in saved]
    artifact = next(a for a in saved if a["artifact_kind"] == "json")
    document = json.loads(artifact["content"])
    document["report"]["report_id"] = report
    document["descriptor"]["report_language"] = command.command.report_language
    for outcome in document["outcomes"]:
        outcome["binding_reference"] = str(command.command.identity.manifest_id)
    original = JointReportExport.model_validate_json(json.dumps(document))
    content = canonical_public_json_bytes(original)
    artifact.update(
        content=content, byte_count=len(content), sha256=sha256(content).hexdigest()
    )
    value = command.command
    row = source | dict(
        owner_user_id=p["owner"],
        report_id=report,
        root_report_id=report,
        parent_report_id=None,
        parent_snapshot=None,
        generation_number=0,
        refinement_kind="initial",
        refinement_note=None,
        scope_sha256=regeneration_scope_sha256(original.descriptor),
        safe_operation_metadata=source["safe_operation_metadata"]
        | dict(run_id=str(operation), manifest_id=str(value.identity.manifest_id)),
        regeneration_descriptor=source["regeneration_descriptor"]
        | dict(
            scope=value.identity.scope.model_dump(mode="json"),
            report_language=value.report_language,
        ),
    )
    saved = [a | dict(owner_user_id=p["owner"], report_id=report) for a in saved]
    # A cloned fixture must pass the real canonical reader before SQL insertion.
    validate_active_report(row, saved, p["owner"])
    # Publication uses its existing application grant, not extra owner rights.
    c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
    c.execute(insert(reports).values(**row))
    for a in saved:
        c.execute(
            insert(artifacts).values(
                **(a | dict(owner_user_id=p["owner"], report_id=report))
            )
        )
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    digest = next(a["sha256"] for a in saved if a["artifact_kind"] == "json")
    stamp = c.scalar(text("SELECT clock_timestamp()"))
    for name in ("extraction", "synthesis"):
        attempt = attempt.dispatch(name, stamp).settle(name, 1, stamp)
    attempt = attempt.bind_original(report, digest, stamp)
    # Typed synthetic journal with exact daily projection. Provider execution
    # and canonical root generation are expressly outside this fixture's proof.
    usage = write_fixture(c, p, attempt)
    assert usage.paid_attempts == 1 and usage.successful_reports == 0
    before = c.scalar(ROW, p)
    events = text(
        "SELECT count(*) FROM gmi.product_job_events WHERE request_id=:request"
    )
    original_events = c.scalar(events, p)
    accounting = c.execute(ACCOUNTING, p).one()
    # An error after root checkpoint publication must roll back both revisions.
    fault = HANDOFF.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
    anchor = "    UPDATE gmi.product_jobs SET revision=revision+1,"
    assert fault.count(anchor) == 1
    for variant, message in (
        (
            fault.replace(
                anchor, "    RAISE EXCEPTION 'Injected handoff failure';\n" + anchor, 1
            ),
            "Injected handoff failure",
        ),
    ):
        with c.begin_nested() as point:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            c.execute(text(variant))
            denied(c, CALL, p, message)
            assert c.scalar(ROW, p) == before
            assert c.scalar(events, p) == original_events
            point.rollback()
    # Fault injection narrows computed coverage without changing any session
    # row or guard. This proves the pause transaction, not natural expiry.
    with c.begin_nested() as point:
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        anchor = "    paused:=session_until IS NULL OR session_until<stamp+"
        assert fault.count(anchor) == 1
        narrowed = fault.replace(
            anchor,
            "    session_until:=least(session_until,stamp+interval '120 seconds');\n"
            + anchor,
            1,
        )
        c.execute(text(narrowed))
        paused_content = bytes(c.scalar(CALL, p))
        paused = c.scalar(ROW, p)
        receipt = ProductJobCheckpoint.model_validate_json(paused_content)
        assert len(receipt.completed) == 1 and receipt.current is None
        assert receipt.next_phase == receipt.inventory.phases[1].phase
        assert paused["state"] == "awaiting_auth"
        assert paused["worker_id"] is paused["lease_expires_at"] is None
        assert paused["fence"] == before["fence"] + 1
        assert paused["execution_deadline"] == before["execution_deadline"]
        assert paused["session_deadline"] == before["session_deadline"]
        assert paused["closed_at"] is None and paused["report_id"] == report
        assert c.execute(ACCOUNTING, p).one() == accounting
        denied(c, CALL, p, "execution lease")
        # Read under the owner-only context, since the old worker is fenced.
        c.execute(text(LEASE), dict(worker="", fence=""))
        assert bytes(c.scalar(READ, p)) == paused_content
        resume_results = verify_resume(c, p, renewal_proof, paused_content)
        point.rollback()
    assert c.scalar(ROW, p) == before
    assert c.execute(ACCOUNTING, p).one() == accounting
    from tools.verification.c_runtime_interface_cases import runtime

    with runtime(c):
        content = bytes(c.scalar(CALL, p))
    after = c.scalar(ROW, p)
    checkpoint = ProductJobCheckpoint.model_validate_json(content)
    prior = ProductJobCheckpoint.model_validate_json(
        bytes.fromhex(before["execution_checkpoint_content"][2:])
    )
    checkpoint.require_continuation(prior)
    assert len(checkpoint.completed) == 1
    assert checkpoint.current.phase == checkpoint.inventory.phases[1].phase
    assert checkpoint.completed[0].reference.content_sha256 == digest
    assert checkpoint.current.started_at == checkpoint.completed[0].completed_at
    assert after["state"] == "processing" and after["fence"] == before["fence"]
    assert after["report_id"] == report and after["closed_at"] is None
    assert after["execution_deadline"] == before["execution_deadline"]
    assert after["revision"] == before["revision"] + 2
    assert c.scalar(events, p) == original_events + 2
    assert bytes(c.scalar(CALL, p)) == content and c.scalar(ROW, p) == after
    assert c.scalar(events, p) == original_events + 2
    assert bytes(c.scalar(READ, p)) == content
    after_accounting = c.execute(ACCOUNTING, p).one()
    assert after_accounting == accounting
    checked = DailyUsage.model_validate_json(json.dumps(after_accounting[1]))
    assert checked.successful_reports == 0 and checked.paid_attempts == 1
    denied(
        c,
        text(
            "UPDATE gmi.product_jobs SET revision=revision+1,"
            "execution_checkpoint_content=execution_checkpoint_content || "
            "convert_to(' ','UTF8'),"
            "execution_checkpoint_sha256=encode(sha256(execution_checkpoint_content || "
            "convert_to(' ','UTF8')),'hex') WHERE request_id=:request"
        ),
        p,
        "rewrites history",
    )
    assert c.scalar(ROW, p) == after
    for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
        with c.begin_nested() as point:
            c.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
            denied(c, CALL, p, "execution lease")
            point.rollback()
        assert c.scalar(ROW, p) == after
    from tools.verification.c_phase_model_cases import after_root

    model_result = after_root(c, p)
    from tools.verification.c_phase_source_cases import after_root as source_after_root

    source_results = source_after_root(c, p, checkpoint)
    from tools.verification.c_phase_collection_cases import verify as verify_collection

    collection_results = verify_collection(c, p, checkpoint, renewal_proof)
    from tools.verification.c_original_news_cases import verify as verify_original

    original_results = verify_original(c, p, checkpoint)
    assert c.scalar(ROW, p) == after
    assert c.execute(ACCOUNTING, p).one() == after_accounting
    return [
        model_result,
        *source_results,
        *collection_results,
        *original_results,
        *resume_results,
        "runtime hands saved root to the next phase on its fixed deadline",
        "late handoff failure rolls back publication/checkpoint/event writes",
        "replay preserves exact receipt; stale worker/fence cannot hand off",
        "daily attempt/success/actual/held and shared fee records unchanged",
        "narrowed coverage pauses atomically; fenced worker denied; owner read passes",
        "completed prefix cannot be rewritten even with a valid replacement digest",
    ]
