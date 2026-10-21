"""Actual SC39 service/UoW/SQL checks with synthetic accounts and no dispatch."""

from dataclasses import replace
from datetime import datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
    StrategyJobCommand,
    TranslationJobCommand,
)
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.product_jobs import ProductJobAccepted, ProductJobRejected
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.owned_product_request import (
    OwnedProductRequestService,
    ProductStart,
)
from game_market_intel.storage.persistence_errors import PersistenceError
from game_market_intel.storage.postgresql.product_job_worker import (
    PostgresqlProductJobWorkerStore,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork as OwnedUnitOfWork,
)
from tests.unit.test_joint_game_evidence import manifest, scope
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.automatic_plan_pg import transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_endpoint_cases import CONFIGURE
from tools.verification.product_job_worker_cases import checkpoint_isolation
from tools.verification.strategy_fixtures import request_for
from tools.verification.strategy_timing_pg import revised


def verify(resources, prepared):
    admin, runtime, *_ = resources
    proofs, _originals, policy, cost, admission = prepared
    proof = proofs[2]
    policy = revised(policy, continuing=True, version="uniform-research-policy-v6")
    control = dict(
        revision=2,
        accepting=True,
        claiming=False,
        maximum_nonterminal=20,
        maximum_progress=2,
        accepted_per_minute=100,
        accepted_per_owner_minute=100,
        wait_seconds=900,
        lease_seconds=30,
        recovery_batch=10,
    )
    with runtime.operator_engine.begin() as c:
        c.scalar(
            text("SELECT gmi.configure_uniform_research_policy(:p,true)"),
            dict(p=canonical(policy)),
        )
        c.scalar(
            text(CONFIGURE),
            dict(request=uuid4(), expected=1, value=canonical_mapping(control)),
        )
    admission(True)
    with transaction(runtime, proof) as s:
        now = s.scalar(text("SELECT clock_timestamp()"))
    identity = manifest(scope(("igdb", "steam_store"))).model_copy(
        update=dict(verified_at=now, expires_at=now + timedelta(hours=1))
    )
    stored = StoredProductCommand(
        command=ReportJobCommand(identity=identity, report_language=None)
    )
    context = ProductExecutionContext(proof.owner, uuid4(), "d" * 64)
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
    quote.require_command(stored, now)

    def factory(owner):
        return OwnedUnitOfWork(runtime.factories.authenticated, owner_user_id=owner)

    verify_transaction_envelope(runtime, proof)
    service = OwnedProductJobService(factory)
    # The predecessor intentionally has no active daily policy. Verify that
    # refusal, then install a synthetic fixture policy without altering reports.
    full_context = ProductExecutionContext(proofs[0].owner, uuid4(), "d" * 64)
    with authorization_scope(proofs[0]):
        capacity_result = service.accept_validated(
            full_context,
            stored,
            quote.model_copy(
                update=dict(
                    owner_user_id=full_context.owner_user_id,
                    request_id=full_context.attempt_id,
                )
            ),
        )
        assert isinstance(capacity_result, ProductJobRejected)
        assert capacity_result.reason == "daily_unconfigured", capacity_result.reason
    limits = dict(
        version="synthetic-repository-queue-v1",
        timezone="UTC",
        successful_reports=5,
        paid_attempts=8,
        risk_units=1000000,
    )
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.daily_product_policies(version,limits) "
                "VALUES(:version,CAST(:limits AS jsonb))"
            ),
            dict(version=limits["version"], limits=canonical_mapping(limits)),
        )
        c.execute(
            text("UPDATE gmi.daily_product_control SET active_version=:v"),
            dict(v=limits["version"]),
        )
    before = snapshot_data(admin)
    with authorization_scope(proof), factory(proof.owner) as uow:
        assert uow.product_jobs.preflight(context) is None
        uow.rollback()
    assert snapshot_data(admin) == before
    with (
        authorization_scope(proof),
        patch.object(
            OwnedUnitOfWork,
            "commit",
            side_effect=RuntimeError("synthetic precommit failure"),
        ),
    ):
        try:
            outcome = service.accept_validated(context, stored, quote)
        except RuntimeError as error:
            assert str(error) == "synthetic precommit failure"
        else:
            reason = (
                outcome.reason
                if isinstance(outcome, ProductJobRejected)
                else "accepted"
            )
            raise AssertionError("Precommit injection did not run: " + reason)
    assert snapshot_data(admin) == before
    with authorization_scope(proof):
        accepted = service.accept_validated(context, stored, quote)
        assert isinstance(accepted, ProductJobAccepted) and not accepted.replayed
        status = service.read(proof.owner, context.attempt_id)
        assert status == accepted.job and status.state == "queued"
        assert status.execution_started_at is None
        original_replay = service.replay_request(context)
        assert original_replay is not None and original_replay.replayed
        assert original_replay.job == accepted.job
        assert service.replay_request(replace(context, attempt_id=uuid4())) is None
        with factory(proof.owner) as uow:
            assert uow.product_jobs.preflight(context) == original_replay
            busy = uow.product_jobs.preflight(replace(context, attempt_id=uuid4()))
            assert isinstance(busy, ProductJobRejected) and busy.reason == "owner_busy"
            uow.rollback()
    after = snapshot_data(admin)
    assert all(
        after[name] == value
        for name, value in before.items()
        if name not in {"product_jobs", "product_job_events"}
    )
    with authorization_scope(proofs[1]):
        assert service.read(proofs[1].owner, context.attempt_id) is None
        assert service.list(proofs[1].owner) == ()
        assert service.cancel(proofs[1].owner, context.attempt_id) is None
        assert service.reauthorize(proofs[1].owner, context.attempt_id) is None
        assert (
            service.replay_request(replace(context, owner_user_id=proofs[1].owner))
            is None
        )
    with authorization_scope(proof):
        replay = service.replay(context, stored)
        assert replay is not None and replay.replayed and replay.job == accepted.job
        assert service.list(proof.owner) == (accepted.job,)
        assert (
            service.list(
                proof.owner, before=(accepted.job.accepted_at, context.attempt_id)
            )
            == ()
        )
    assert snapshot_data(admin) == after
    try:
        service.read(proof.owner, context.attempt_id)
    except RuntimeError:
        pass
    else:
        raise AssertionError("Missing authentication permitted task polling.")
    with authorization_scope(proof):
        try:
            service.replay(
                ProductExecutionContext(proof.owner, context.attempt_id, "f" * 64),
                stored,
            )
        except PersistenceError:
            pass
        else:
            raise AssertionError("Changed idempotency binding was accepted.")
        try:
            service.replay_request(replace(context, request_sha256="e" * 64))
        except PersistenceError:
            pass
        else:
            raise AssertionError("Changed original HTTP request was accepted.")
        with factory(proof.owner) as uow:
            try:
                uow.product_jobs.preflight(replace(context, request_sha256="e" * 64))
            except PersistenceError:
                uow.rollback()
            else:
                raise AssertionError("Preflight accepted a changed request binding.")
    assert snapshot_data(admin) == after
    with runtime.operator_engine.begin() as c:
        c.scalar(
            text(CONFIGURE),
            dict(
                request=uuid4(),
                expected=2,
                value=canonical_mapping(control | dict(revision=3, accepting=False)),
            ),
        )
    closed = snapshot_data(admin)
    with authorization_scope(proof):
        replay = service.replay(context, stored)
        assert replay is not None and replay.job == accepted.job
        missing_context = ProductExecutionContext(proof.owner, uuid4(), "d" * 64)
        assert service.replay(missing_context, stored) is None
        refused = service.accept_validated(
            missing_context,
            stored,
            quote.model_copy(update=dict(request_id=missing_context.attempt_id)),
        )
        assert isinstance(refused, ProductJobRejected) and refused.reason == "closed"
        with factory(proof.owner) as uow:
            retained = uow.product_jobs.preflight(context)
            assert isinstance(retained, ProductJobAccepted) and retained.replayed
            assert retained.job == accepted.job
            denied = uow.product_jobs.preflight(missing_context)
            assert isinstance(denied, ProductJobRejected) and denied.reason == "closed"
            uow.rollback()
    assert snapshot_data(admin) == closed
    with authorization_scope(proof):
        cancelled = service.cancel(proof.owner, context.attempt_id)
        assert (
            cancelled is not None
            and cancelled.state == "cancelled"
            and cancelled.terminal
        )
        replay = service.replay(context, stored)
        assert replay is not None and replay.job == cancelled
        assert service.reauthorize(proof.owner, context.attempt_id) == cancelled
        original_replay = service.replay_request(context)
        assert original_replay is not None and original_replay.replayed
        assert original_replay.job == cancelled
    final = snapshot_data(admin)
    assert all(
        final[name] == value
        for name, value in closed.items()
        if name not in {"product_jobs", "product_job_events"}
    )
    with admin.connect() as c:
        assert c.execute(
            text(
                "SELECT command_content,quote_content,credential_digest "
                "FROM gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
            ),
            dict(o=proof.owner, r=context.attempt_id),
        ).one() == (None, None, None)
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.product_job_events "
                    "WHERE request_id=:r AND action='accepted'"
                ),
                dict(r=context.attempt_id),
            )
            == 1
        )
    worker_store = PostgresqlProductJobWorkerStore(runtime.authenticated_engine)
    assert worker_store.claim(uuid4()) is None
    with runtime.operator_engine.begin() as c:
        c.scalar(
            text(CONFIGURE),
            dict(
                request=uuid4(),
                expected=3,
                value=canonical_mapping(
                    control | dict(revision=4, accepting=True, claiming=True)
                ),
            ),
        )
    with transaction(runtime, proof) as s:
        quoted_at = s.scalar(text("SELECT clock_timestamp()"))
    next_context = ProductExecutionContext(proof.owner, uuid4(), "d" * 64)
    next_quote = quote.model_copy(
        update=dict(request_id=next_context.attempt_id, quoted_at=quoted_at)
    )
    with authorization_scope(proof):
        next_job = service.accept_validated(next_context, stored, next_quote)
        assert isinstance(next_job, ProductJobAccepted)
    claimed = worker_store.claim(uuid4())
    assert claimed is not None and claimed.context == next_context
    assert claimed.stored == stored and claimed.quote == next_quote
    with authorization_scope(proof):
        visible = service.read(proof.owner, next_context.attempt_id)
        assert visible is not None and visible.state == "processing"
        assert visible.execution_started_at is None
    renewed = worker_store.renew(claimed)
    assert renewed is not None and renewed.fence == claimed.lease.fence
    with authorization_scope(proof):
        stopped = service.cancel(proof.owner, next_context.attempt_id)
        assert stopped is not None and stopped.state == "cancelled"
    terminal = snapshot_data(admin)
    assert worker_store.renew(claimed) is None
    assert worker_store.reconcile() == 0
    assert snapshot_data(admin) == terminal
    verify_unused_rejection(resources, proof, stored, service, worker_store)
    started_context = ProductExecutionContext(proof.owner, uuid4(), "e" * 64)
    with authorization_scope(proof):
        started_job = service.accept_report(started_context, stored)
        assert isinstance(started_job, ProductJobAccepted) and not started_job.replayed
        assert service.accept_report(started_context, stored).replayed
    started_claim = worker_store.claim(uuid4())
    assert started_claim is not None and started_claim.context == started_context
    before_start = snapshot_data(admin)
    with (
        product_job_execution_scope(
            started_claim.lease, started_claim.authorization, now=now_for(admin)
        ),
        patch.object(
            OwnedUnitOfWork,
            "commit",
            side_effect=RuntimeError("synthetic start precommit failure"),
        ),
    ):
        try:
            service.start_report(started_claim)
        except RuntimeError as error:
            assert str(error) == "synthetic start precommit failure"
        else:
            raise AssertionError("Start precommit injection did not run.")
    assert snapshot_data(admin) == before_start
    requests = OwnedProductRequestService(factory, clock=lambda: now_for(admin))
    with product_job_execution_scope(
        started_claim.lease, started_claim.authorization, now=now_for(admin)
    ):
        start = service.start_report(started_claim)
        assert isinstance(start, ProductStart) and not start.replayed
        assert start.automatic_plan is not None
        assert start.attempt.execution_budget == start.automatic_plan.budget
        assert start.attempt.stages == started_claim.quote.stages
        assert not start.attempt.dispatched and start.attempt.spent_units == 0
        independently_read = requests.read(proof.owner, started_context.attempt_id)
        assert independently_read == start.attempt
        before_reject = snapshot_data(admin)
        assert worker_store.reject_unstarted(started_claim, "failed") is None
        assert snapshot_data(admin) == before_reject
        replayed_start = service.start_report(started_claim)
        assert isinstance(replayed_start, ProductStart) and replayed_start.replayed
        assert (
            replayed_start.automatic_plan is None
            and replayed_start.strategy_plan is None
        )
        checkpoint_isolation(
            resources, started_claim, runtime.factories.authenticated, now_for(admin)
        )
        closed = requests.close_unfinished(started_context)
        assert closed.closed_at is not None and closed.spent_units == 0
    with authorization_scope(proof):
        final_start = service.read(proof.owner, started_context.attempt_id)
        assert (
            final_start is not None
            and final_start.state == "failed"
            and final_start.terminal
        )
        assert final_start.report_id is None
    assert worker_store.renew(started_claim) is None
    verify_extensions(resources, prepared, service, worker_store, requests)
    from tools.verification.product_queue_refresh_cases import verify as verify_refresh

    refresh_checks = verify_refresh(resources, proofs, stored, service, worker_store)
    with runtime.operator_engine.begin() as c:
        c.scalar(
            text(CONFIGURE),
            dict(
                request=uuid4(),
                expected=4,
                value=canonical_mapping(control | dict(revision=5, accepting=False)),
            ),
        )
    admission(False)
    return [
        "checkpoint waits for the cost mutex without blocking owner renewal",
        "checkpoint keeps fresh authorization and preserves fees, reports and claims",
        "native translation and strategy acceptance validates all saved originals",
        "extension start binds one journal; exact replay cannot issue another plan",
        "unused extension closure preserves originals and counts no paid success",
        "normal report acceptance compiles its quote without issuing an execution plan",
        "start precommit rollback preserves input, pending hold and all journals",
        "start binds plan; replay cannot dispatch; unused closure stays fenced",
        "unused refusal releases only its pending hold; next task remains claimable",
        "stale/foreign/started rejection cannot change fees or stored progress",
        "expired authentication pauses unused work without closing its reservation",
        "non-worker roles cannot reject; rollback preserves all unrelated rows",
        "private worker claim commits before dispatch and restores exact inputs",
        "worker renewal preserves fence; stored cancellation prevents renewal",
        "bounded worker reconciliation does not change terminal records",
        "real service precommit failure rolls back job, event and pending hold",
        "committed acceptance is independently readable without a paid attempt",
        "owner-scoped read/list/cancel/reauthorize hide foreign tasks",
        "polling and response-loss replay preserve data and session idle time",
        "missing authentication and changed request binding refuse safely",
        "closed admission preserves replay; new request is explicitly not accepted",
        "preflight refusal is read-only; available capacity is not admission",
        "preflight preserves exact replay and rejects changed request binding",
        "pending cancellation purges input; terminal replay adds no work or fee",
    ] + refresh_checks


def verify_unused_rejection(resources, proof, stored, service, worker_store):
    admin, runtime, *_ = resources
    context = ProductExecutionContext(proof.owner, uuid4(), "f" * 64)
    with authorization_scope(proof):
        accepted = service.accept_report(context, stored)
        assert isinstance(accepted, ProductJobAccepted)
    claim = worker_store.claim(uuid4())
    assert claim is not None and claim.context == context
    before = snapshot_data(admin)
    args = dict(
        owner=proof.owner,
        request=context.attempt_id,
        worker=claim.lease.worker_id,
        fence=claim.lease.fence,
        reason="plan_changed",
    )
    statement = text(
        "SELECT gmi.reject_unstarted_product_job("
        ":owner,:request,:worker,:fence,:reason)"
    )
    for engine in (
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
    ):
        with engine.connect() as c:
            try:
                c.scalar(statement, args)
            except DBAPIError as error:
                assert getattr(error.orig, "sqlstate", None) == "42501"
            else:
                raise AssertionError("Non-worker role rejected a task.")
            finally:
                c.rollback()
    for changed in (
        dict(worker_id=uuid4()),
        dict(fence=claim.lease.fence + 1),
        dict(owner_user_id=uuid4()),
    ):
        stale = replace(claim, lease=claim.lease.model_copy(update=changed))
        assert worker_store.reject_unstarted(stale, "failed") is None
    assert snapshot_data(admin) == before
    # Authentication loss is determined from stored state, never the caller's guess.
    # This rollback-only synthetic revocation changes no actual session evidence.
    with admin.connect() as c:
        c.execute(
            text(
                "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() "
                "WHERE session_id=:s"
            ),
            dict(s=proof.session),
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        result = c.scalar(statement, args)
        assert result["state"] == "awaiting_auth" and result["closed_at"] is None
        c.exec_driver_sql("RESET ROLE")
        assert (
            c.scalar(
                text(
                    "SELECT reservation_pending FROM gmi.product_jobs "
                    "WHERE request_id=:r"
                ),
                dict(r=context.attempt_id),
            )
            is True
        )
        c.rollback()
    assert snapshot_data(admin) == before
    rejected = worker_store.reject_unstarted(claim, "plan_changed")
    assert rejected is not None and rejected.state == "failed" and rejected.terminal
    assert rejected.execution_started_at is None and rejected.report_id is None
    after = snapshot_data(admin)
    assert all(
        after[k] == v
        for k, v in before.items()
        if k not in {"product_jobs", "product_job_events"}
    )
    with admin.connect() as c:
        row = c.execute(
            text(
                "SELECT reservation_pending,command_content,quote_content,"
                "credential_digest "
                "FROM gmi.product_jobs WHERE request_id=:r"
            ),
            dict(r=context.attempt_id),
        ).one()
        assert row == (False, None, None, None)
        assert (
            c.scalar(
                text(
                    "SELECT reason FROM gmi.product_job_events WHERE request_id=:r "
                    "AND action='failed'"
                ),
                dict(r=context.attempt_id),
            )
            == "plan_changed"
        )
    assert worker_store.reject_unstarted(claim, "failed") is None
    assert worker_store.reconcile() == 0 and worker_store.claim(uuid4()) is None
    assert snapshot_data(admin) == after


def verify_extensions(resources, prepared, service, worker_store, requests):
    admin, runtime, *_ = resources
    proofs, originals, _policy, cost, _admission = prepared
    proof = proofs[0]
    translation = cost.model_copy(
        update=dict(version=cost.version + ".translation-v1", translation_output=512)
    )
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
            dict(p=translation.model_dump_json()),
        )
    original_rows = snapshot_data(admin)
    contexts = {}
    for kind in ("translation", "strategy"):
        request = request_for(originals, now_for(admin))
        target = request.selections[0]
        stored = StoredProductCommand(
            command=(
                TranslationJobCommand(
                    report_id=target.report_id,
                    original_sha256=target.original_sha256,
                    language="zh-CN",
                )
                if kind == "translation"
                else StrategyJobCommand(request=request)
            )
        )
        context = ProductExecutionContext(proof.owner, uuid4(), stored.sha256)
        contexts[str(context.attempt_id)] = kind
        before_accept = snapshot_data(admin)
        with authorization_scope(proof):
            accepted = service.accept_extension(context, stored)
            assert isinstance(accepted, ProductJobAccepted) and not accepted.replayed
            assert accepted.job.execution_started_at is None
            replay = service.accept_extension(context, stored)
            assert replay.replayed and replay.job == accepted.job
        after_accept = snapshot_data(admin)
        assert all(
            after_accept[name] == value
            for name, value in before_accept.items()
            if name not in {"product_jobs", "product_job_events"}
        )
        claim = worker_store.claim(uuid4())
        assert claim is not None and claim.context == context
        assert claim.stored == stored and claim.quote.kind == kind
        with product_job_execution_scope(
            claim.lease, claim.authorization, now=now_for(admin)
        ):
            start = service.start_extension(claim)
            assert isinstance(start, ProductStart) and not start.replayed
            assert start.attempt.stages == claim.quote.stages
            assert start.attempt.original is not None
            assert start.attempt.original.report_id == target.report_id
            assert start.attempt.original.content_sha256 == target.original_sha256
            assert not start.attempt.dispatched and start.attempt.spent_units == 0
            assert (start.strategy_plan is not None) == (kind == "strategy")
            assert requests.read(proof.owner, context.attempt_id) == start.attempt
            before_replay = snapshot_data(admin)
            repeated = service.start_extension(claim)
            assert isinstance(repeated, ProductStart) and repeated.replayed
            assert repeated.attempt == start.attempt
            assert repeated.strategy_plan is None and repeated.automatic_plan is None
            assert snapshot_data(admin) == before_replay
            closed = requests.close_unfinished(context)
            assert closed.closed_at is not None and closed.result is None
            assert closed.spent_units == 0 and not closed.dispatched
        with authorization_scope(proof):
            final = service.read(proof.owner, context.attempt_id)
            assert final is not None and final.state == "failed" and final.terminal
            assert final.report_id == target.report_id
        with admin.connect() as c:
            row = c.execute(
                text(
                    "SELECT command_content,quote_content,credential_digest,"
                    "reservation_pending FROM gmi.product_jobs WHERE request_id=:r"
                ),
                dict(r=context.attempt_id),
            ).one()
            assert row == (None, None, None, False)
            usage = c.scalar(
                text(
                    "SELECT usage FROM gmi.daily_product_days "
                    "WHERE owner_user_id=:o AND day=:d"
                ),
                dict(o=proof.owner, d=start.attempt.window.day),
            )
            assert all(
                usage[key] == 0
                for key in (
                    "reserved_attempts",
                    "reserved_reports",
                    "paid_attempts",
                    "successful_reports",
                    "spent_units",
                    "held_units",
                )
            )
        assert worker_store.renew(claim) is None
        assert worker_store.reconcile() == 0 and worker_store.claim(uuid4()) is None
    final_rows = snapshot_data(admin)
    audited = {
        "daily_product_events",
        "administration_incidents",
        "administration_incident_events",
        "administration_notifications",
        "product_personal_risk",
    }
    additions = {}
    for name in audited:
        assert all(row in final_rows[name] for row in original_rows[name]), name
        additions[name] = [
            row for row in final_rows[name] if row not in original_rows[name]
        ]
    events = additions["daily_product_events"]
    assert len(events) == 4
    assert {(row["attempt_id"], row["revision"], row["action"]) for row in events} == {
        (request, revision, action)
        for request in contexts
        for revision, action in ((1, "reserve"), (2, "fence"))
    }
    assert all(row["owner_user_id"] == str(proof.owner) for row in events)
    incidents = additions["administration_incidents"]
    assert len(incidents) == 2
    assert {row["subject_id"] for row in incidents} == set(contexts)
    assert all(
        row["owner_user_id"] == str(proof.owner)
        and row["scope"] == "product"
        and row["revision"] == 1
        for row in incidents
    )
    incident_ids = {row["incident_id"]: row["subject_id"] for row in incidents}
    incident_events = additions["administration_incident_events"]
    assert len(incident_events) == 2
    for row in incident_events:
        assert row["incident_id"] in incident_ids
        request_id = incident_ids[row["incident_id"]]
        assert row["revision"] == 1 and row["event"] == "product_stopped"
        assert row["source"] == "product"
        assert row["source_key"] == f"{proof.owner}/{request_id}/2"
        assert row["facts"] == dict(
            product_kind=contexts[request_id],
            action="fence",
            closed=True,
            complete_saved=False,
            original_saved=True,
            held_units=0,
            actual_units=0,
            unknown_stages=0,
            dispatched_stages=0,
        )
    notifications = additions["administration_notifications"]
    assert len(notifications) == 2
    assert {row["incident_id"] for row in notifications} == set(incident_ids)
    assert all(
        row["revision"] == 1
        and row["notification_key"] == "product:failure"
        and row["kind"] == "fault"
        for row in notifications
    )
    risks = additions["product_personal_risk"]
    assert len(risks) == 2
    assert {row["attempt_id"] for row in risks} == set(contexts)
    for row in risks:
        terminal = next(
            event
            for event in events
            if event["attempt_id"] == row["attempt_id"] and event["action"] == "fence"
        )
        assert row["owner_user_id"] == str(proof.owner)
        assert row["revision"] == 2 and row["pending"] is False
        assert datetime.fromisoformat(row["closed_at"]) == datetime.fromisoformat(
            terminal["state"]["closed_at"]
        )
    for name in original_rows:
        if name not in audited | {
            "product_jobs",
            "product_job_events",
            "daily_product_days",
            "daily_product_attempts",
        }:
            assert final_rows[name] == original_rows[name], name


def verify_transaction_envelope(runtime, proof):
    settings = (
        "statement_timeout",
        "lock_timeout",
        "app.current_user_id",
        "app.password_session_id",
        "app.password_credential_digest",
        "app.password_deadline",
        "app.password_policy_version",
        "app.product_job_worker",
        "app.product_job_fence",
    )
    # Names are fixed test constants, never request input. Reuse one connection
    # to prove commit/rollback cannot leak one owner into the following scope.
    query = text(
        "SELECT "
        + ",".join("current_setting('" + name + "',true)" for name in settings)
    )
    with runtime.authenticated_engine.connect() as connection:
        baseline = tuple(value or "" for value in connection.execute(query).one())
        connection.rollback()
        factory = AuthenticatedPostgresqlSessionFactory(
            sessionmaker(
                bind=connection, class_=Session, autoflush=False, expire_on_commit=False
            )
        )
        for terminal in ("commit", "rollback"):
            with (
                authorization_scope(proof),
                OwnedUnitOfWork(factory, owner_user_id=proof.owner) as uow,
            ):
                assert tuple(connection.execute(query).one()) == (
                    "5s",
                    "1s",
                    str(proof.owner),
                    str(proof.session),
                    proof.credential_digest.hex(),
                    proof.deadline.isoformat(),
                    proof.policy_version,
                    "",
                    "",
                )
                getattr(uow, terminal)()
            assert (
                tuple(value or "" for value in connection.execute(query).one())
                == baseline
            )
            connection.rollback()


def now_for(admin):
    with admin.connect() as connection:
        return connection.scalar(text("SELECT pg_catalog.clock_timestamp()"))


def canonical_mapping(value):
    import json

    return json.dumps(value, sort_keys=True, separators=(",", ":"))
