"""Native storage gates over rollback-only synthetic publication fixtures.

The report metadata/artifacts below reuse a synthetic predecessor snapshot and
rebind its SQL envelope. This proves lease/isolation/atomic checkpoint behavior,
not canonical report generation, semantic acceptance or HTTP recovery.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from sqlalchemy import insert, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.storage.postgresql.owner_context import (
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from tools.verification.automatic_plan_pg import transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_execution_cases import CANCEL, GATE, LEASE
from tools.verification.product_job_schema_cases import rejected
from tools.verification.product_job_terminal_cases import verify as terminal_cases
from tools.verification.product_job_terminal_cases import verify_empty

REPORTS = AutomaticReportRow.__table__
ARTIFACTS = AutomaticReportArtifactRow.__table__
CHECKPOINT = "SELECT gmi.checkpoint_product_job(:owner,:request,:phase,:report)"
READ = "SELECT gmi.read_product_job(:owner,:request)"


def denied_insert(session, table, row, expected):
    point = session.begin_nested()
    try:
        session.execute(insert(table).values(**row))
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001"
        assert expected in str(error.orig)
        point.rollback()
    else:
        point.rollback()
        raise AssertionError("Publication ignored the current product execution.")


def regeneration_guards(connection, session, args, row, artifacts):
    """Rollback-only guard probes, not a new paid or canonical generated report."""
    parent_id = row["report_id"]
    original_hash = next(a["sha256"] for a in artifacts if a["artifact_kind"] == "json")
    point = connection.begin_nested()
    connection.exec_driver_sql("RESET ROLE")
    stored = session.scalar(
        text(
            "SELECT convert_from(command_content,'UTF8')::jsonb FROM gmi.product_jobs "
            "WHERE owner_user_id=:owner AND request_id=:request"
        ),
        args,
    )
    stored["command"]["parent"] = dict(
        report_id=parent_id, original_sha256=original_hash
    )
    quote = session.scalar(
        text(
            "SELECT convert_from(quote_content,'UTF8')::jsonb FROM gmi.product_jobs "
            "WHERE owner_user_id=:owner AND request_id=:request"
        ),
        args,
    )
    quote["quoted_at"] = session.scalar(text("SELECT clock_timestamp()")).isoformat()
    validate = (
        "SELECT gmi.product_job_validate_quote(:owner,:request,:hash,"
        "CAST(:command AS jsonb),CAST(:quote AS jsonb))"
    )
    probe = args | dict(command=json.dumps(stored), quote=json.dumps(quote))
    assert session.scalar(text(validate), probe) > 0
    for changed in (
        dict(parent=dict(report_id=parent_id, original_sha256="f" * 64)),
        dict(
            parent=dict(report_id="report-ffffffffffff", original_sha256=original_hash)
        ),
        dict(report_language="zh-CN"),
    ):
        altered = stored | dict(command=stored["command"] | changed)
        rejected(session, validate, probe | dict(command=json.dumps(altered)), "P0001")
    # The immutable accepted command remains unchanged. A root task cannot
    # publish a child instead; canonical queued regeneration remains a separate
    # pipeline case rather than bypassing the task transition guard here.
    check = (
        "SELECT gmi.require_product_job_report(jsonb_populate_record("
        "NULL::gmi.automatic_reports,CAST(:row AS jsonb)))"
    )
    selected = args | dict(row=json.dumps(row, default=str))
    assert session.scalar(text(check), selected) == args["request"]
    child = row | dict(
        report_id="report-" + uuid4().hex[:12],
        parent_report_id=parent_id,
        refinement_kind="rerun_same_scope",
        generation_number=row["generation_number"] + 1,
    )
    rejected(session, check, args | dict(row=json.dumps(child, default=str)), "P0001")
    # An accepted root cannot silently change its requested language.
    changed = row | dict(
        regeneration_descriptor=row["regeneration_descriptor"]
        | dict(report_language="zh-CN")
    )
    rejected(session, check, args | dict(row=json.dumps(changed, default=str)), "P0001")
    session.execute(
        text(
            "UPDATE gmi.automatic_report_artifacts "
            "SET content=content||decode('20','hex'),byte_count=byte_count+1 "
            "WHERE owner_user_id=:owner AND report_id=:report AND artifact_kind='json'"
        ),
        args,
    )
    rejected(session, validate, probe, "P0001")
    point.rollback()
    connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")


def verify(resources, proof, start, request_hash, stored, legacy_proof):
    admin, runtime, *_ = resources
    args = start | dict(
        hash=request_hash,
        operation=uuid4(),
        bind=True,
        phase="synthesis",
        report="report-" + uuid4().hex[:12],
    )
    before = snapshot_data(admin)
    terminal_results = []
    with admin.connect() as c:
        source = dict(
            c.execute(
                select(REPORTS)
                .where(
                    REPORTS.c.report_family == "joint_game_evidence",
                    REPORTS.c.lifecycle_state == "active",
                )
                .limit(1)
            )
            .mappings()
            .one()
        )
        artifacts = [
            dict(row)
            for row in c.execute(
                select(ARTIFACTS).where(
                    ARTIFACTS.c.owner_user_id == source["owner_user_id"],
                    ARTIFACTS.c.report_id == source["report_id"],
                )
            ).mappings()
        ]
    assert len(artifacts) == 2
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.product_jobs "
                    "WHERE owner_user_id=:owner AND closed_at IS NULL"
                ),
                dict(owner=legacy_proof.owner),
            )
            == 0
        )
    command = stored.command
    assert command.kind == "report"
    row = source | dict(
        owner_user_id=proof.owner,
        report_id=args["report"],
        root_report_id=args["report"],
        parent_report_id=None,
        parent_snapshot=None,
        generation_number=0,
        refinement_kind="initial",
        refinement_note=None,
        safe_operation_metadata=source["safe_operation_metadata"]
        | dict(
            run_id=str(args["operation"]),
            manifest_id=str(command.identity.manifest_id),
        ),
        regeneration_descriptor=source["regeneration_descriptor"]
        | dict(
            scope=command.identity.scope.model_dump(mode="json"),
        ),
    )
    artifacts = [
        a | dict(owner_user_id=proof.owner, report_id=args["report"]) for a in artifacts
    ]
    saved_hash = next(a["sha256"] for a in artifacts if a["artifact_kind"] == "json")
    for engine in (
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
    ):
        with engine.begin() as c:
            rejected(c, CHECKPOINT, args, "42501")
    with admin.connect() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        with authorization_scope(proof), Session(bind=c) as s:
            set_transaction_local_owner_context(s, proof.owner)
            bind_transaction_authorization(s, proof.owner)
            s.execute(
                text(LEASE),
                dict(worker=str(start["worker"]), fence=str(start["fence"])),
            )
            assert s.scalar(text(GATE), args)
            rejected(
                s,
                "SELECT gmi.require_product_job_report(NULL::gmi.automatic_reports)",
                {},
                "42501",
            )
            rejected(s, "SELECT gmi.product_job_report_write_guard()", {}, "42501")

            # A different legacy owner must not wait on our global fee lock.
            def legacy_publication():
                legacy_id = "report-" + uuid4().hex[:12]
                legacy = source | dict(
                    owner_user_id=legacy_proof.owner,
                    report_id=legacy_id,
                    root_report_id=legacy_id,
                )
                with transaction(runtime, legacy_proof) as other:
                    other.execute(text("SET LOCAL statement_timeout='2s'"))
                    assert other.scalar(
                        text("SELECT gmi.lock_automatic_report_owner(:owner)"),
                        dict(owner=legacy_proof.owner),
                    )
                    point = other.begin_nested()
                    other.execute(insert(REPORTS).values(**legacy))
                    point.rollback()

            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(legacy_publication).result(timeout=10)
            initial = s.scalar(text(READ), args)
            phase = s.scalar(text(CHECKPOINT), args | dict(report=None))
            assert phase["state"] == "processing" and phase["report_id"] is None
            assert phase["revision"] == initial["revision"] + 1
            assert s.scalar(text(CHECKPOINT), args | dict(report=None)) == phase
            rejected(s, CHECKPOINT, args, "P0001")
            # Missing current lease, a different identity or an unbound run must
            # fail before a new report is inserted, not at a later journal write.
            s.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(start["fence"])))
            denied_insert(s, REPORTS, row, "Product job execution lease unavailable.")
            s.execute(
                text(LEASE),
                dict(worker=str(start["worker"]), fence=str(start["fence"])),
            )
            denied_insert(
                s,
                REPORTS,
                row
                | dict(
                    safe_operation_metadata=row["safe_operation_metadata"]
                    | dict(manifest_id=str(uuid4()))
                ),
                "Saved report differs from accepted product job.",
            )
            denied_insert(
                s,
                REPORTS,
                row
                | dict(
                    safe_operation_metadata=row["safe_operation_metadata"]
                    | dict(run_id=str(uuid4()))
                ),
                "Accepted product job requires a bound operation.",
            )
            s.execute(insert(REPORTS).values(**row))
            rejected(s, CHECKPOINT, args, "P0001")
            s.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(start["fence"])))
            denied_insert(
                s, ARTIFACTS, artifacts[0], "Product job execution lease unavailable."
            )
            s.execute(
                text(LEASE),
                dict(worker=str(start["worker"]), fence=str(start["fence"])),
            )
            for artifact in artifacts:
                s.execute(insert(ARTIFACTS).values(**artifact))
            regeneration_guards(c, s, args, row, artifacts)
            rejected(s, CHECKPOINT, args, "P0001")
            attempt = ProductAttempt.model_validate_json(
                json.dumps(
                    s.scalar(
                        text(
                            "SELECT state FROM gmi.daily_product_attempts "
                            "WHERE owner_user_id=:owner AND attempt_id=:request"
                        ),
                        args,
                    )
                )
            )
            terminal_results.extend(verify_empty(c, s, args, attempt))
            stamp = s.scalar(text("SELECT clock_timestamp()"))
            try:
                attempt.bind_original(args["report"], saved_hash, stamp)
            except ValueError as error:
                assert "completed root stages" in str(error)
            else:
                raise AssertionError("An unfinished root was bound as a saved result.")
            # Explicit rollback-only completed-root fixture. No fee command or
            # external request is executed; full pipeline acceptance remains open.
            for stage in ("extraction", "synthesis"):
                attempt = attempt.dispatch(stage, stamp).settle(stage, 0, stamp)
            bound = attempt.bind_original(args["report"], saved_hash, stamp)
            s.execute(
                text(
                    "UPDATE gmi.daily_product_attempts SET state=CAST(:value AS jsonb),"
                    "revision=revision+1,updated_at=clock_timestamp() "
                    "WHERE owner_user_id=:owner AND attempt_id=:request"
                ),
                args | dict(value=bound.model_dump_json()),
            )
            # A wrong persisted digest is rejected even when the journal agrees
            # with that digest. Never equate a row/hash label with valid bytes.
            c.exec_driver_sql("RESET ROLE")
            point = c.begin_nested()
            c.execute(
                text(
                    "UPDATE gmi.automatic_report_artifacts "
                    "SET content=content||decode('20','hex'),byte_count=byte_count+1 "
                    "WHERE owner_user_id=:owner AND report_id=:report "
                    "AND artifact_kind='json'"
                ),
                args,
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            rejected(s, CHECKPOINT, args, "P0001")
            point.rollback()
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            unchanged = s.scalar(text(READ), args)
            c.exec_driver_sql("RESET ROLE")
            point = c.begin_nested()
            c.exec_driver_sql(
                "ALTER TABLE gmi.product_job_events ADD CONSTRAINT "
                "synthetic_checkpoint_failure CHECK(reason<>'known_result')"
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            rejected(s, CHECKPOINT, args, "23514")
            assert s.scalar(text(READ), args) == unchanged
            point.rollback()
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            # After the injected event failure is removed, the unchanged task
            # may record the same verified storage checkpoint exactly once.
            checkpoint = s.scalar(text(CHECKPOINT), args)
            assert (
                checkpoint["report_id"] == args["report"]
                and checkpoint["state"] == "processing"
            )
            assert checkpoint["revision"] == phase["revision"] + 1
            assert s.scalar(text(CHECKPOINT), args) == checkpoint
            assert s.scalar(text(READ), args) == checkpoint
            for key in ("execution_started_at", "execution_deadline", "wait_deadline"):
                assert checkpoint[key] == initial[key]
            assert bound.dispatched and bound.result is None
            terminal_results.extend(terminal_cases(c, s, args, bound))
            cancelled = s.scalar(text(CANCEL), args)
            assert (
                cancelled["state"] == "recovering"
                and cancelled["report_id"] == args["report"]
            )
            rejected(s, CHECKPOINT, args, "P0001")
            denied_insert(
                s, ARTIFACTS, artifacts[0], "Product job execution lease unavailable."
            )
            assert (
                s.scalar(
                    select(REPORTS.c.report_id).where(
                        REPORTS.c.owner_user_id == proof.owner,
                        REPORTS.c.report_id == args["report"],
                    )
                )
                == args["report"]
            )
        c.rollback()
    assert snapshot_data(admin) == before
    return terminal_results + [
        "publication components keep helper access private and checkpoint owner-bound",
        "phase checkpoints replay without duplicate events or success counts",
        "legacy publication does not wait on a different owner global fee lock",
        "late event failure rolls back the preceding report checkpoint update",
        "report insert rejects stale worker, wrong identity and unlinked operation",
        "artifact insert independently rejects stale and cancelled workers",
        "parent quote rejects wrong parent/hash, language and changed original bytes",
        "accepted root publication cannot silently become a child",
        "checkpoint rejects missing artifacts/journal and mismatched saved bytes",
        "saved report checkpoint replays with unchanged execution and wait clocks",
        "cancellation retains the saved result and prevents further publication",
        "publication fixtures roll back without fee, slot or saved-report changes",
    ]
