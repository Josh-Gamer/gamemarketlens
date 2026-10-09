"""Synthetic native transaction/race cases; never live accounts or model calls."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import (
    DailyProductLimits,
    StageCharge,
    VerifiedProductResult,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceError,
    PersistenceNotFoundError,
)
from game_market_intel.storage.postgresql.daily_product import (
    DailyProductNotConfigured,
    DailyProductRefused,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

LIMITS = DailyProductLimits(
    version="synthetic-daily-native-v1",
    timezone="UTC",
    successful_reports=5,
    paid_attempts=7,
    risk_units=900,
)
PLAN = tuple(
    StageCharge(stage=name, reserved_units=10, state="planned")
    for name in ("extraction", "synthesis")
)


def verify(resources, proofs, output):
    admin, runtime, _, _, receiver, checker, owners = resources

    def factory(owner):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=owner
        )

    passed = []

    def snapshot(index=0):
        with authorization_scope(proofs[index]), factory(owners[index]) as u:
            result = u.daily_products.snapshot()
            u.commit()
            return result

    def reserve(attempt_id, index=0, *, digest="a" * 64):
        with authorization_scope(proofs[index]), factory(owners[index]) as u:
            result = u.daily_products.reserve(attempt_id, digest, "report", PLAN)
            u.commit()
            return result

    def change(attempt_id, method, *args, index=0):
        with authorization_scope(proofs[index]), factory(owners[index]) as u:
            result = getattr(u.daily_products, method)(attempt_id, *args)
            u.commit()
            return result

    def inventory():
        with admin.connect() as c:
            return tuple(
                c.scalar(text(f"SELECT count(*) FROM gmi.{table}"))
                for table in (
                    "daily_product_days",
                    "daily_product_attempts",
                    "daily_product_events",
                )
            )

    initial = snapshot()
    assert initial.limits is None and initial.exempt is False
    try:
        reserve(uuid4())
    except DailyProductNotConfigured:
        pass
    else:
        raise AssertionError("Unconfigured public policy admitted a paid product.")
    assert inventory() == (0, 0, 0)
    passed.append("unconfigured_ordinary_fails_without_writes")

    from tools.verification.daily_product_policy_cases import verify as policy_cases

    policy_cases(resources, LIMITS, output)

    before = inventory()
    aborted = uuid4()
    with authorization_scope(proofs[0]), factory(owners[0]) as u:
        u.daily_products.reserve(aborted, "a" * 64, "report", PLAN)
        u.rollback()
    assert inventory() == before
    assert change(aborted, "read") is None
    passed.append("outer_rollback_removes_attempt_balance_and_event")

    duplicate = uuid4()
    barrier = Barrier(2)

    def race_duplicate(_):
        barrier.wait(timeout=10)
        return reserve(duplicate)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(race_duplicate, i) for i in range(2)]
        results = [f.result(timeout=20) for f in futures]
    assert sorted(r.replayed for r in results) == [False, True]
    assert results[0].attempt == results[1].attempt
    assert inventory() == (1, 1, 1)
    before = inventory()
    try:
        reserve(duplicate, digest="b" * 64)
    except PersistenceConflictError:
        pass
    else:
        raise AssertionError("Duplicate request changed its bound scope.")
    assert inventory() == before
    passed.append("concurrent_same_id_is_one_reservation_and_scope_is_immutable")

    # There is one existing report reservation; only four of these six can win.
    barrier = Barrier(6)

    def race_capacity(_):
        barrier.wait(timeout=10)
        try:
            return reserve(uuid4())
        except DailyProductRefused as error:
            assert error.reason == "daily_reports"
            assert error.resets_at == snapshot().usage.window.resets_at
            return None

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(race_capacity, i) for i in range(6)]
        outcomes = [f.result(timeout=20) for f in futures]
    assert sum(item is not None for item in outcomes) == 4
    current = snapshot().usage
    assert (current.reserved_reports, current.reserved_attempts) == (5, 5)
    assert (current.successful_reports, current.paid_attempts) == (0, 0)
    assert current.held_units == 100
    passed.append("six_native_transactions_cannot_overshoot_five_report_slots")

    foreign = reserve(uuid4(), index=1)
    assert foreign.attempt.owner_user_id == owners[1]
    assert snapshot(1).usage.reserved_reports == 1
    assert change(duplicate, "read", index=1) is None
    try:
        change(duplicate, "dispatch", "extraction", index=1)
    except PersistenceNotFoundError:
        pass
    else:
        raise AssertionError("Foreign attempt was writable.")
    assert snapshot().usage.reserved_reports == 5
    passed.append("other_owner_has_independent_capacity_and_no_foreign_access")

    # A real PostgreSQL error at the final event write must undo both preceding
    # writes even when the outer transaction catches the failure and commits.
    # Do not change the catalog: its independent exact check must remain active.
    faulted = next(item.attempt.attempt_id for item in outcomes if item is not None)
    before = inventory()
    saved_before = change(faulted, "read")
    day_before = snapshot().usage
    injected = []

    def fail_event(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO gmi.daily_product_events("):
            injected.append(True)
            connection.exec_driver_sql("SELECT 1/0")

    event.listen(runtime.authenticated_engine, "before_cursor_execute", fail_event)
    try:
        with authorization_scope(proofs[0]), factory(owners[0]) as u:
            try:
                u.daily_products.dispatch(faulted, "extraction")
            except PersistenceError:
                pass
            else:
                raise AssertionError("Synthetic final-write failure did not occur.")
            u.commit()
    finally:
        event.remove(runtime.authenticated_engine, "before_cursor_execute", fail_event)
    assert injected == [True]
    assert inventory() == before
    assert change(faulted, "read") == saved_before
    assert snapshot().usage == day_before
    passed.append("final_write_failure_rolls_back_the_entire_journal_savepoint")

    closed = change(faulted, "fail_after_fencing")
    assert closed.dispatched is False and closed.held_units == 0
    assert snapshot().usage.reserved_reports == 4
    replacement = reserve(uuid4())
    assert replacement.replayed is False
    passed.append("predispatch_failure_releases_personal_reservation_only")

    for stage in ("extraction", "synthesis"):
        started = change(duplicate, "dispatch", stage)
        before = inventory()
        assert change(duplicate, "dispatch", stage) == started
        assert inventory() == before
        settled = change(duplicate, "settle", stage, 2)
        before = inventory()
        assert change(duplicate, "settle", stage, 2) == settled
        assert inventory() == before
    assert snapshot().usage.paid_attempts == 1
    assert snapshot().usage.successful_reports == 0
    assert snapshot().usage.spent_units == 4
    # This fixture tests journal transitions, not full report acceptance.
    with authorization_scope(proofs[0]), factory(owners[0]) as u:
        u.daily_products.bind_original(
            ProductExecutionContext(owners[0], duplicate, "a" * 64),
            "report-000000000071",
            "c" * 64,
        )
        u.commit()
    proof = VerifiedProductResult(
        owner_user_id=owners[0],
        attempt_id=duplicate,
        report_id="report-000000000071",
        content_sha256="c" * 64,
        verified_at=datetime.now(UTC),
    )
    with authorization_scope(proofs[0]), factory(owners[0]) as u:
        finished = u.daily_products.complete(proof)
        u.commit()
    assert finished.successful_report
    assert snapshot().usage.successful_reports == 1
    before = inventory()
    with authorization_scope(proofs[0]), factory(owners[0]) as u:
        assert u.daily_products.complete(proof) == finished
        u.commit()
    assert inventory() == before
    passed.append("two_stages_and_duplicate_receipts_count_once")

    uncertain_id = replacement.attempt.attempt_id
    change(uncertain_id, "dispatch", "extraction")
    unknown = change(uncertain_id, "fail_after_fencing")
    assert unknown.held_units == 10 and unknown.result is None
    closed_at = unknown.closed_at
    late = change(uncertain_id, "reconcile", "extraction", 3)
    assert late.closed_at == closed_at and late.result is None
    assert late.spent_units == 3 and late.held_units == 0
    before = inventory()
    assert change(uncertain_id, "reconcile", "extraction", 3) == late
    assert inventory() == before
    try:
        change(uncertain_id, "dispatch", "synthesis")
    except ValueError:
        pass
    else:
        raise AssertionError("Fenced product dispatched a later stage.")
    passed.append("unknown_and_late_verified_charge_never_reopen_execution")

    # Cross-day state uses the same repository with a synthetic server clock.
    # Only the clock is controlled; all locking, RLS and commits remain native.
    from unittest.mock import patch

    module = "game_market_intel.storage.postgresql.daily_product"
    tomorrow = datetime.now(UTC) + timedelta(days=1)
    with patch(
        module + ".PostgresqlDailyProductRepository._now", return_value=tomorrow
    ):
        next_day = snapshot().usage
        assert next_day.successful_reports == next_day.paid_attempts == 0
        assert next_day.spent_units == next_day.held_units == 0
        assert reserve(duplicate).attempt == finished
        fresh = reserve(uuid4())
        assert fresh.attempt.window.day == tomorrow.date()
        assert snapshot().usage.reserved_reports == 1
    assert snapshot().usage.successful_reports == 1
    passed.append("midnight_uses_new_day_without_resetting_old_receipts")

    for engine in (
        runtime.authenticated_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
        runtime.operator_engine,
        receiver,
        checker,
    ):
        for sql in (
            "DELETE FROM gmi.daily_product_attempts",
            "UPDATE gmi.daily_product_control SET active_version=NULL",
            "UPDATE gmi.daily_product_events SET revision=revision",
        ):
            try:
                with engine.begin() as c:
                    c.execute(text(sql))
            except DBAPIError:
                pass
            else:
                raise AssertionError("Runtime changed protected ledger/policy state.")
    passed.append("runtime_cannot_delete_history_rewrite_receipts_or_activate_policy")

    with authorization_scope(proofs[0]), factory(owners[0]) as u:
        repository = u.daily_products
        u.commit()
    try:
        repository.read(duplicate)
    except PersistenceError:
        pass
    else:
        raise AssertionError("Repository escaped its unit of work.")
    passed.append("closed_unit_of_work_revokes_repository_access")

    result = {
        "scope": "synthetic_native_repository_not_product_or_migration_acceptance",
        "checks": passed,
        "policy": LIMITS.model_dump(),
        "inventory": inventory(),
        "production_sql": 0,
        "provider_calls": 0,
    }
    (output / "daily-product-cases.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
