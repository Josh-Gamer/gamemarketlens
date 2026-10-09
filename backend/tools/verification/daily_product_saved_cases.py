"""Synthetic native original publication, journal atomicity and completion checks."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import event, text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import VerifiedProductResult
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_request import OwnedProductRequestService
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceError,
)
from game_market_intel.storage.postgresql.daily_product import (
    PostgresqlDailyProductRepository,
)
from tests.unit.report_history_test_support import make_request
from tools.verification.native_identity_pg import snapshot_data


def verify(resources, proof, owner, factory, admission, policy, output):
    admin, runtime, *_ = resources
    context = ProductExecutionContext(owner, uuid4(), "8" * 64)
    requests = OwnedProductRequestService(factory, clock=lambda: datetime.now(UTC))
    start_gate = Barrier(2)

    def begin():
        with authorization_scope(proof):
            start_gate.wait(timeout=5)
            return requests.begin(context, language=None, strategy_enabled=False)

    with ThreadPoolExecutor(max_workers=2) as pool:
        started = [pool.submit(begin) for _ in range(2)]
        starts = [future.result(timeout=10) for future in started]
    assert sum(not row.replayed for row in starts) == 1
    assert starts[0].attempt == starts[1].attempt
    first = next(row for row in starts if not row.replayed)
    assert first.context == context
    with authorization_scope(proof):
        before = snapshot_data(admin)
        replay = requests.begin(context, language=None, strategy_enabled=False)
        assert replay.replayed and replay.attempt == first.attempt
        assert snapshot_data(admin) == before
        wrong = ProductExecutionContext(owner, context.attempt_id, "7" * 64)
        try:
            requests.begin(wrong, language=None, strategy_enabled=False)
        except PersistenceConflictError:
            pass
        else:
            raise AssertionError("One request ID changed its meaning.")
        assert snapshot_data(admin) == before
    with authorization_scope(proof), product_execution_scope(context):
        operation = admission.reserve(owner, policy.model)
    for stage in ("extraction", "synthesis"):
        admission.dispatch(operation, stage)
        binding = ModelRequestBinding(
            operation_id=operation.operation_id,
            stage=stage,
            model=policy.model,
            request_sha256=("9" if stage == "extraction" else "a") * 64,
        )
        operation.execution.register(binding, policy)
        operation.execution.invoked(binding)
        admission.settle(operation, stage, 1)
    admission.close(operation)
    history = OwnedAutomaticReportHistoryService(
        factory, clock=lambda: datetime.now(UTC)
    )
    completion = OwnedProductCompletionService(factory)
    request = make_request("report-" + uuid4().hex[:12])
    prepared = prepare_automatic_report_publication(request)
    injected = []

    def fault(connection, cursor, statement, parameters, ctx, many):
        if statement.startswith("INSERT INTO gmi.daily_product_events("):
            injected.append(True)
            connection.exec_driver_sql("SELECT 1/0")

    before = snapshot_data(admin)
    event.listen(runtime.authenticated_engine, "before_cursor_execute", fault)
    try:
        with authorization_scope(proof), product_execution_scope(context):
            try:
                history.publish(owner, request)
            except PersistenceError:
                pass
            else:
                raise AssertionError("Faulted original binding committed.")
    finally:
        event.remove(runtime.authenticated_engine, "before_cursor_execute", fault)
    assert injected and snapshot_data(admin) == before

    with authorization_scope(proof), product_execution_scope(context):
        published = history.publish(owner, request)
        assert published.committed and published.outcome == "created"
        detail = history.read(owner, prepared.report_id)
        assert detail.report_json_bytes == prepared.report_json_bytes
        with factory(owner) as u:
            bound = u.daily_products.read(context.attempt_id)
            assert bound.original.report_id == prepared.report_id
            assert bound.original.content_sha256 == detail.json_sha256
            assert bound.result is None
            u.rollback()
        before_replay = snapshot_data(admin)
        replay = history.publish(owner, request)
        assert replay.outcome == "replayed" and replay.committed
        assert snapshot_data(admin) == before_replay
    before = snapshot_data(admin)
    injected.clear()
    event.listen(runtime.authenticated_engine, "before_cursor_execute", fault)
    try:
        with authorization_scope(proof):
            try:
                completion.finish(context, None)
            except PersistenceError:
                pass
            else:
                raise AssertionError("Faulted complete product counted success.")
    finally:
        event.remove(runtime.authenticated_engine, "before_cursor_execute", fault)
    assert injected and snapshot_data(admin) == before
    with admin.connect() as c:
        journal_time = c.scalar(text("SELECT clock_timestamp()"))
    # Freeze only the repository clock after saved publication. Validation takes
    # place later on the host, deterministically reproducing an ahead host clock.
    with (
        authorization_scope(proof),
        patch.object(
            PostgresqlDailyProductRepository, "_now", return_value=journal_time
        ),
    ):
        future = VerifiedProductResult(
            owner_user_id=owner,
            attempt_id=context.attempt_id,
            report_id=prepared.report_id,
            content_sha256=detail.json_sha256,
            verified_at=journal_time + timedelta(microseconds=1),
        )
        with factory(owner) as u:
            try:
                u.daily_products.complete(future)
            except ValueError:
                u.rollback()
            else:
                raise AssertionError("A future completion receipt was accepted.")
        assert snapshot_data(admin) == before
        complete = completion.finish(context, None)
        assert complete.successful_report and complete.result is not None
        assert complete.result.verified_at == complete.closed_at == journal_time
        with factory(owner) as u:
            after = u.daily_products.snapshot().usage
            assert after.successful_reports == 1
            assert after.paid_attempts == 2  # earlier binding case plus this product
            u.rollback()
        before_replay = snapshot_data(admin)
        assert completion.finish(context, None) == complete
        replay = requests.begin(context, language=None, strategy_enabled=False)
        assert replay.replayed and replay.attempt == complete
        assert requests.read(owner, context.attempt_id) == complete
        assert snapshot_data(admin) == before_replay
        assert history.read(owner, prepared.report_id).json_sha256 == detail.json_sha256
    result = {
        "scope": "synthetic_native_saved_product",
        "concurrent_duplicate_grants_one_execution": True,
        "request_replay_reads_original_plan_without_dispatch": True,
        "same_request_id_cannot_change_meaning": True,
        "original_and_binding_rollback_together": True,
        "saved_original_is_not_full_success": True,
        "duplicate_publication_has_no_new_journal_or_fee": True,
        "completion_failure_does_not_count_success": True,
        "completion_requires_owned_validated_reopen": True,
        "ahead_host_clock_does_not_reject_validated_result": True,
        "future_receipt_still_refused_without_writes": True,
        "completed_replay_has_no_write": True,
        "production_sql": 0,
        "provider_calls": 0,
        "http_acceptance": False,
    }
    (output / "daily-saved-cases.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
