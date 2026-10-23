"""Rollback-only SC42 native worker fences; no model or image provider calls.

The queue is admitted/claimed/started through restricted commands. A typed
completed-root journal fixture binds one already-valid synthetic saved original;
that fixture is not a generated report or an accounting acceptance claim.
Image claims/outcomes always use the actual restricted interfaces. A synthetic
worker transfer probes fence isolation; real lease expiry/reconciliation is
separate and is not labelled a process-kill/restart acceptance.
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.joint_contract import JointIdentityManifest
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.owner_context import (
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_claim_cases import ADMIT, CANCEL, CLAIM, RENEW
from tools.verification.product_job_endpoint_cases import CONFIGURE, CONTROL
from tools.verification.product_job_execution_cases import GATE, LEASE
from tools.verification.product_job_publication_cases import CHECKPOINT
from tools.verification.product_job_recovery_cases import RECONCILE, ROW
from tools.verification.product_job_start_cases import START
from tools.verification.strategy_timing_pg import revised

CONFIG = "SELECT gmi.private_report_visual(:trial,:report,:digest,:game)"
STATUS = "SELECT gmi.read_saved_artwork_status(:trial,:report,:digest,:game,:use)"
COMMAND = (
    "SELECT gmi.saved_report_visual_command(CAST(:document AS jsonb),"
    ":use,:claim,:consume)"
)
CACHE = (
    "SELECT gmi.saved_report_visual_cache(CAST(:document AS jsonb),"
    ":use,'store',:claim,:payload)"
)
OUTCOME = (
    "SELECT gmi.record_saved_artwork_outcome(CAST(:document AS jsonb),"
    ":use,:claim,'fetch_failed')"
)


def denied(session, sql, values):
    """A native false/null or the specific closed lease/auth guard must reject."""
    point = session.begin_nested()
    try:
        value = session.scalar(text(sql), values)
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001"
        assert any(
            message in str(error.orig)
            for message in (
                "Product job execution lease unavailable.",
                "Product execution authentication unavailable.",
            )
        ), str(error.orig)
    else:
        assert value is None or value is False, value
    finally:
        point.rollback()


def verify(resources, proof, policy, cost, original, trial):
    """Run before the caller consumes this original's Web or PDF allowance.

    `resources`, policy and cost are the existing automatic_plan_fixture.prepare
    values. `proof` must own `original`, a saved_visual_pg.seed rich-artwork
    original with its registered IGDB manifest. SC42 must already be admitted.
    Queue setup uses the real operator engine and retains its isolated audit;
    all subsequent worker probes roll back. No new container or dependency is
    needed. A real lease wait is bounded to 31 seconds without changing the clock.
    """
    admin, runtime, *_ = resources
    assert admin.url.database.startswith("gmi_g16w_")
    assert admin.url.username.startswith("gmi_g16w_admin_")
    assert cost.synthetic
    # Control commands intentionally require the dedicated login identity, not
    # an admin SET ROLE. Commit only this isolated configuration and its audit
    # before taking the rollback baseline for all worker mutations below.
    with runtime.operator_engine.begin() as operator:
        control = operator.scalar(text(CONTROL), dict(request=uuid4()))
        selected = dict(
            revision=control["revision"] + 1,
            accepting=True,
            claiming=True,
            maximum_nonterminal=20,
            maximum_progress=2,
            accepted_per_minute=20,
            accepted_per_owner_minute=3,
            wait_seconds=1800,
            lease_seconds=30,
            recovery_batch=10,
        )
        assert (
            operator.scalar(
                text(CONFIGURE),
                dict(
                    request=uuid4(),
                    expected=control["revision"],
                    value=json.dumps(selected),
                ),
            )
            == selected
        )
    before = snapshot_data(admin)
    value = JointReportExport.model_validate_json(original.report_json_bytes)
    assert value.descriptor.report_language is None
    digest = hashlib.sha256(original.report_json_bytes).hexdigest()
    policy = revised(policy, continuing=True, version="uniform-research-policy-v6")
    passed = []
    with admin.connect() as connection:
        with Session(bind=connection) as session, authorization_scope(proof):
            # Catalog-only bootstrap deliberately leaves daily admission closed.
            # Supply finite synthetic limits in this rollback-only transaction,
            # as in product_job_admission_cases; do not exempt the worker owner.
            assert (
                session.scalar(
                    text("SELECT active_version FROM gmi.daily_product_control")
                )
                is None
            )
            assert (
                session.scalar(
                    text("SELECT gmi.designated_test_account(:owner)"),
                    dict(owner=proof.owner),
                )
                is False
            )
            active_reports = session.scalar(
                text(
                    "SELECT count(*) FROM gmi.automatic_reports "
                    "WHERE owner_user_id=:owner AND lifecycle_state='active'"
                ),
                dict(owner=proof.owner),
            )
            assert 0 < active_reports < 5, ("worker fixture capacity", active_reports)
            limits = dict(
                version="synthetic-artwork-worker-v1",
                timezone="UTC",
                successful_reports=5,
                paid_attempts=8,
                risk_units=1000000,
            )
            session.execute(
                text(
                    "INSERT INTO gmi.daily_product_policies(version,limits) "
                    "VALUES(:version,CAST(:limits AS jsonb))"
                ),
                dict(version=limits["version"], limits=json.dumps(limits)),
            )
            session.execute(
                text("UPDATE gmi.daily_product_control SET active_version=:version"),
                dict(version=limits["version"]),
            )
            source = session.execute(
                text(
                    "SELECT safe_operation_metadata FROM gmi.automatic_reports "
                    "WHERE owner_user_id=:owner AND report_id=:report"
                ),
                dict(owner=proof.owner, report=original.report_id),
            ).scalar_one()
            assert (
                session.scalar(
                    text(
                        "SELECT count(*) FROM gmi.saved_report_visual_admissions "
                        "WHERE owner_user_id=:owner AND report_id=:report"
                    ),
                    dict(owner=proof.owner, report=original.report_id),
                )
                == 0
            )
            connection.exec_driver_sql("SET LOCAL ROLE gmi_operator_runtime")
            assert (
                session.scalar(
                    text("SELECT gmi.configure_uniform_research_policy(:policy,true)"),
                    dict(policy=canonical(policy)),
                )
                is not None
            )
            configure_synthetic_cost(
                session,
                cost,
                limit=1000000,
                concurrent=2,
                enabled=True,
            )
            connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            set_transaction_local_owner_context(session, proof.owner)
            bind_transaction_authorization(session, proof.owner)
            now = session.scalar(text("SELECT clock_timestamp()"))
            identity = JointIdentityManifest(
                manifest_id=UUID(source["manifest_id"]),
                scope=value.descriptor.scope,
                verified_at=now,
                expires_at=now + timedelta(hours=1),
            )
            command = StoredProductCommand(
                command=ReportJobCommand(
                    identity=identity,
                    report_language=None,
                )
            )
            context = ProductExecutionContext(proof.owner, uuid4(), "a" * 64)
            plan = compile_research_plan(
                policy,
                context,
                identity.scope.research_object,
                cost,
                translation_cost=None,
                authorization=proof,
                now=now,
            )
            quote = ProductJobQuote.automatic(plan)
            quote.require_command(command, now)
            args = dict(
                owner=proof.owner,
                request=context.attempt_id,
                hash=context.request_sha256,
                command=command.encoded(),
                quote=canonical(quote),
                worker=uuid4(),
            )
            accepted = session.scalar(text(ADMIT), args)
            assert accepted["accepted"], accepted
            lease = session.scalar(text(CLAIM), args)
            assert lease["request_id"] == str(context.attempt_id)
            now = session.scalar(text("SELECT clock_timestamp()"))
            plan = compile_research_plan(
                policy,
                context,
                identity.scope.research_object,
                cost,
                translation_cost=None,
                authorization=proof,
                now=now,
            )
            quote.require_same_plan(ProductJobQuote.automatic(plan))
            args.update(fence=lease["fence"], started=now, plan=canonical(plan))
            started = session.scalar(text(START), args)
            assert started["started"] and not started["replayed"]
            session.execute(
                text(LEASE),
                dict(
                    worker=str(args["worker"]),
                    fence=str(args["fence"]),
                ),
            )
            args.update(operation=UUID(source["run_id"]), bind=True)
            assert session.scalar(text(GATE), args)
            attempt = ProductAttempt.model_validate_json(json.dumps(started["attempt"]))
            stamp = session.scalar(text("SELECT clock_timestamp()"))
            for stage in ("extraction", "synthesis"):
                attempt = attempt.dispatch(stage, stamp).settle(stage, 0, stamp)
            attempt = attempt.bind_original(original.report_id, digest, stamp)
            # Same rollback-only typed completed-root setup as publication cases.
            # No real cost receipt is asserted and no image claim is fabricated.
            session.execute(
                text(
                    "UPDATE gmi.daily_product_attempts SET state=CAST(:value AS jsonb),"
                    "revision=revision+1,updated_at=clock_timestamp() "
                    "WHERE owner_user_id=:owner AND attempt_id=:request"
                ),
                args | dict(value=attempt.model_dump_json()),
            )
            args.update(phase="publication", report=original.report_id)
            checkpoint = session.scalar(text(CHECKPOINT), args)
            assert checkpoint["report_id"] == original.report_id
            values = dict(
                trial=trial,
                report=original.report_id,
                digest=digest,
                game=int(value.report.research_object.canonical_source_id),
                use="web",
            )
            status = session.scalar(text(STATUS), values)
            assert status == dict(state="not_started", can_prepare=False)
            # A browser cannot win first preparation while the job owns the result.
            session.execute(text(LEASE), dict(worker="", fence=""))
            denied(session, CONFIG, values)
            session.execute(
                text(LEASE),
                dict(
                    worker=str(args["worker"]),
                    fence=str(args["fence"]),
                ),
            )
            denied(session, CONFIG, values | dict(digest="f" * 64))
            document = session.scalar(text(CONFIG), values)
            assert document is not None
            values.update(
                document=json.dumps(document),
                claim=uuid4(),
                consume=True,
                payload=b"synthetic-byte-contract-probe",
            )
            assert session.scalar(text(COMMAND), values) is True
            denied(session, COMMAND, values | dict(claim=uuid4()))
            values["consume"] = False
            assert session.scalar(text(COMMAND), values) is True
            passed.append(
                "native active worker claims once; browser and wrong original denied"
            )

            def deny_bound_operations():
                denied(session, CONFIG, values)
                denied(session, COMMAND, values)
                denied(session, CACHE, values)
                denied(session, OUTCOME, values)
                denied(
                    session,
                    COMMAND,
                    values
                    | dict(
                        use="pdf",
                        claim=uuid4(),
                        consume=True,
                    ),
                )

            for worker, fence in (
                ("", ""),
                (str(uuid4()), str(args["fence"])),
                (str(args["worker"]), str(args["fence"] + 1)),
            ):
                session.execute(text(LEASE), dict(worker=worker, fence=fence))
                deny_bound_operations()
            session.execute(
                text(LEASE),
                dict(
                    worker=str(args["worker"]),
                    fence=str(args["fence"]),
                ),
            )
            passed.append(
                "plain browser, wrong worker and stale fence cannot check/store/record"
            )

            for fault in ("cancel", "session"):
                point = connection.begin_nested()
                if fault == "cancel":
                    result = session.scalar(text(CANCEL), args)
                    assert result["state"] == "recovering"
                else:
                    connection.exec_driver_sql("RESET ROLE")
                    session.execute(
                        text(
                            "UPDATE gmi.application_sessions "
                            "SET revoked_at=clock_timestamp() "
                            "WHERE session_id=:session"
                        ),
                        dict(session=proof.session),
                    )
                    connection.exec_driver_sql(
                        "SET LOCAL ROLE gmi_authenticated_runtime"
                    )
                deny_bound_operations()
                point.rollback()
            passed.append(
                "native cancellation and session revocation stop every image mutation"
            )

            # Inject a valid transition under all native row constraints. This is
            # fence fault injection, not a claim of running a whole restart path.
            point = connection.begin_nested()
            replacement = uuid4()
            connection.exec_driver_sql("RESET ROLE")
            session.execute(
                text(
                    "UPDATE gmi.product_jobs SET worker_id=:replacement,fence=fence+1,"
                    "revision=revision+1,claimed_at=clock_timestamp(),"
                    "lease_expires_at=clock_timestamp()+interval '30 seconds' "
                    "WHERE owner_user_id=:owner AND request_id=:request"
                ),
                args | dict(replacement=replacement),
            )
            connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            deny_bound_operations()
            session.execute(
                text(LEASE),
                dict(
                    worker=str(replacement),
                    fence=str(args["fence"] + 1),
                ),
            )
            assert session.scalar(text(CONFIG), values) == document
            denied(session, COMMAND, values)
            denied(session, CACHE, values)
            denied(session, OUTCOME, values)
            assert (
                session.scalar(
                    text(COMMAND),
                    values
                    | dict(
                        use="pdf",
                        claim=uuid4(),
                        consume=True,
                    ),
                )
                is True
            )
            point.rollback()
            passed.append(
                "replacement fence cannot reuse old claim; only unused PDF may claim"
            )

            # Successful byte storage is native and atomic; decoder/content
            # validity is exercised by the caller's real synthetic image bundle.
            point = connection.begin_nested()
            assert session.scalar(text(CACHE), values) == b"\x01"
            assert session.scalar(text(STATUS), values) == dict(
                state="ready",
                can_prepare=False,
            )
            denied(session, OUTCOME, values)
            point.rollback()
            assert session.scalar(text(STATUS), values) == dict(
                state="preparing",
                can_prepare=False,
            )
            passed.append(
                "native store/ready is atomic; failure cannot replace saved bytes"
            )

            renewed = session.scalar(text(RENEW), args)
            assert renewed["worker_id"] == str(args["worker"])
            connection.exec_driver_sql("RESET ROLE")
            wait = session.scalar(
                text(
                    "SELECT extract(epoch FROM lease_expires_at-clock_timestamp()) "
                    "FROM gmi.product_jobs "
                    "WHERE owner_user_id=:owner AND request_id=:request"
                ),
                args,
            )
            assert 0 < wait <= 30
            time.sleep(float(wait) + 0.05)
            connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            deny_bound_operations()
            assert session.scalar(text(STATUS), values) == dict(
                state="unknown",
                can_prepare=False,
            )
            assert session.scalar(text(RECONCILE)) >= 1
            deny_bound_operations()
            connection.exec_driver_sql("RESET ROLE")
            orphan = session.scalar(text(ROW), args)
            assert orphan["state"] == "recovering" and orphan["worker_id"] is None
            assert orphan["report_id"] == original.report_id
            assert orphan["fence"] > args["fence"]
            claim = session.scalar(
                text(
                    "SELECT claims->'web'->>'claim' "
                    "FROM gmi.saved_report_visual_admissions "
                    "WHERE owner_user_id=:owner AND report_id=:report"
                ),
                args,
            )
            assert claim == str(values["claim"])
            passed.append("real lease expiry preserves root/claim and fences old work")
        connection.rollback()
    assert snapshot_data(admin) == before
    return passed + [
        "all worker probes roll back without durable fees, counts or report changes"
    ]
