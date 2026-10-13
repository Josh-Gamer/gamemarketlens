"""Actual SC32 product admission, ownership, rollback and idempotent replay.

Fresh fictional accounts only. No source transport or model client is created.
A real V2 session remains bounded; a separate V3 sign-in exercises full B.
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_request import OwnedProductRequestService
from game_market_intel.storage.persistence_errors import PersistenceError
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_revalidation_cases import issue
from tools.verification.session_idle60_pg import adoption

READ = text("SELECT gmi.read_competition_product_authority(:owner)")


def verify(resources, prepared, *, orchestration_ids=None):
    admin, runtime, *_ = resources
    old, other, factory, run, report, plan = prepared
    service = OwnedProductRequestService(
        factory, clock=lambda: datetime.now(UTC), competition_enabled=True
    )
    cases = []

    def context():
        return ProductExecutionContext(old.owner, uuid4(), "d" * 64)

    def begin(selected):
        return service.begin(selected, language=None, strategy_enabled=True)

    initial = snapshot_data(admin)
    with authorization_scope(old), factory(old.owner) as u:
        authority = u.strategy.competition_plan()
        assert authority.plan == plan
        assert u._session.scalar(READ, dict(owner=other.owner)) == {
            "outcome": "authentication_required"
        }
    with authorization_scope(other), factory(other.owner) as u:
        assert u.strategy.competition_plan() is None
        assert u._session.scalar(READ, dict(owner=old.owner)) == {
            "outcome": "authentication_required"
        }
    for engine in (runtime.operator_engine, runtime.pre_auth_engine):
        try:
            with engine.connect() as c:
                c.scalar(READ, dict(owner=old.owner))
        except DBAPIError as exc:
            assert exc.orig.sqlstate == "42501"
        else:
            raise AssertionError("Non-application principal read product authority.")
    with authorization_scope(old), factory(old.owner) as u:
        try:
            u._session.execute(text("SELECT * FROM gmi.competition_collection_control"))
        except DBAPIError as exc:
            assert exc.orig.sqlstate == "42501"
        else:
            raise AssertionError("Function-only catalog acquired table access.")
    assert snapshot_data(admin) == initial
    cases.append("owned_authority_no_cross_owner_or_table_privilege")

    # The current B budget cannot silently upgrade an existing idle30 session.
    try:
        with authorization_scope(old):
            begin(context())
    except PersistenceError:
        pass
    else:
        raise AssertionError("V2 session admitted a full B product.")
    assert snapshot_data(admin) == initial
    cases.append("stored_idle30_refuses_full_budget_without_journal_changes")

    # Close synthetic admission before the existing operator transition.
    control = initial["research_cost_control"][0]
    configure_cost = text(
        "SELECT gmi.configure_research_cost("
        "CAST(:policy AS jsonb),:limit,:concurrent,:enabled,NULL,0,1,false)"
    )
    cost_args = dict(
        policy=json.dumps(control["policy"]),
        limit=control["limit_units"],
        concurrent=control["max_active"],
    )
    with runtime.operator_engine.begin() as c:
        assert c.scalar(configure_cost, cost_args | dict(enabled=False))
    adoption(resources)
    with runtime.operator_engine.begin() as c:
        assert c.scalar(configure_cost, cost_args | dict(enabled=control["enabled"]))
    gateway = gateway_for(resources, NEW, absent_first=False)
    with admin.connect() as c:
        identity = c.scalar(
            text(
                "SELECT external_identity_id FROM gmi.external_identities "
                "WHERE user_id=:o"
            ),
            dict(o=old.owner),
        )
    with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
        request, signed = issue(
            runtime, old.owner, identity, 931, V3, revalidate=gateway.ensure
        )
    proof = BusinessSessionAuthorization(
        old.owner,
        signed.session_id,
        request.session_token_hash,
        signed.absolute_expires_at,
        V3,
        signed.idle_expires_at,
    )
    with admin.connect() as c:
        historical_id = c.scalar(
            text(
                "SELECT attempt_id FROM gmi.daily_product_operations "
                "WHERE operation_id=:r"
            ),
            dict(r=run),
        )
    with authorization_scope(proof):
        historical = service.read(proof.owner, historical_id)
        assert historical.execution_budget is None
        assert historical.expires_at - historical.created_at == timedelta(minutes=30)
        root_context = context()
        root = begin(root_context)
        assert not root.replayed and root.competition_authority == authority
        assert root.attempt.execution_budget == authority.budget
        assert root.attempt.expires_at - root.attempt.created_at == timedelta(
            minutes=35
        )
        assert service.read(proof.owner, root_context.attempt_id) == root.attempt
        extension_context = context()
        extension = service.begin_extension(extension_context, report, "strategy")
        assert not extension.replayed and extension.competition_authority == authority
        assert extension.attempt.original.report_id == report
        assert extension.attempt.execution_budget == authority.budget
        assert extension.attempt.expires_at - extension.attempt.created_at == timedelta(
            minutes=14
        )
    cases.append("real_root_and_saved_extension_commit_budget_before_dispatch")

    before = snapshot_data(admin)
    with authorization_scope(other):
        assert service.read(other.owner, root_context.attempt_id) is None
    assert snapshot_data(admin) == before
    cases.append("committed_product_cross_owner_hidden")

    # An exception immediately before commit cannot leave a partial reservation.
    failed_context = context()
    try:
        with (
            authorization_scope(proof),
            patch.object(
                PostgresqlAuthenticatedPersistenceUnitOfWork,
                "commit",
                side_effect=RuntimeError("synthetic before-commit failure"),
            ),
        ):
            begin(failed_context)
    except RuntimeError as exc:
        assert str(exc) == "synthetic before-commit failure"
    else:
        raise AssertionError("Commit fault was not exercised.")
    assert snapshot_data(admin) == before
    cases.append("precommit_failure_rolls_back_attempt_day_and_event")

    duplicate = context()
    barrier = Barrier(2)

    def submit():
        with authorization_scope(proof):
            barrier.wait(timeout=10)
            return begin(duplicate)

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = [
            future.result(timeout=15)
            for future in [workers.submit(submit), workers.submit(submit)]
        ]
    assert sorted(value.replayed for value in results) == [False, True]
    assert results[0].attempt == results[1].attempt
    assert sum(value.competition_authority is not None for value in results) == 1
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.daily_product_events "
                    "WHERE attempt_id=:a AND action='reserve'"
                ),
                dict(a=duplicate.attempt_id),
            )
            == 1
        )
    cases.append("concurrent_duplicate_has_one_commit_and_one_readonly_replay")

    with admin.connect() as c:
        receipts = c.scalar(
            text(
                "SELECT receipts FROM gmi.competition_collection_control "
                "WHERE owner_user_id=:o"
            ),
            dict(o=proof.owner),
        )
    configure = text(
        "SELECT gmi.configure_competition_collection("
        ":o,CAST(:p AS jsonb),CAST(:r AS jsonb),:enabled)"
    )
    args = dict(o=proof.owner, p=plan.model_dump_json(), r=json.dumps(receipts))
    with runtime.operator_engine.begin() as c:
        assert c.scalar(configure, args | dict(enabled=False))
    before = snapshot_data(admin)
    with authorization_scope(proof):
        replay = begin(root_context)
        replay_extension = service.begin_extension(
            extension_context, report, "strategy"
        )
        assert replay.replayed and replay.attempt == root.attempt
        assert (
            replay_extension.replayed and replay_extension.attempt == extension.attempt
        )
        assert replay.competition_authority is None
        assert replay_extension.competition_authority is None
    assert snapshot_data(admin) == before
    cases.append("catalog_revocation_preserves_readonly_replay_and_original_deadline")

    with runtime.operator_engine.begin() as c:
        assert c.scalar(configure, args | dict(enabled=True))
    before = snapshot_data(admin)
    with authorization_scope(proof), factory(proof.owner) as u:
        current = u.strategy.competition_plan()
        assert current.revision > authority.revision and current.plan == authority.plan
    try:
        with authorization_scope(proof), factory(proof.owner) as u:
            selected = context()
            u.daily_products.reserve(
                selected.attempt_id,
                selected.request_sha256,
                "report",
                root.attempt.stages,
                execution_budget=authority.budget,
            )
            u.commit()
    except PersistenceError:
        pass
    else:
        raise AssertionError("Revoked/re-enabled catalog accepted a stale revision.")
    assert snapshot_data(admin) == before
    cases.append("same_plan_reenable_requires_current_revision_at_atomic_insert")

    with authorization_scope(proof):
        renewed_context = context()
        renewed = begin(renewed_context)
        assert renewed.competition_authority == current
        assert renewed.attempt.execution_budget.authority_revision == current.revision
        for selected in (root_context, extension_context, duplicate, renewed_context):
            closed = service.close_unfinished(selected)
            assert closed.closed_at is not None
            assert closed.spent_units == 0 and closed.held_units == 0
            assert all(stage.state == "cancelled" for stage in closed.stages)
            assert service.read(proof.owner, selected.attempt_id) == closed
        assert service.read(proof.owner, historical_id) == historical
    final = snapshot_data(admin)
    for table in (
        "automatic_reports",
        "automatic_report_artifacts",
        "competition_collection_runs",
        "research_cost_operations",
        "strategy_attempts",
        "source_turns",
        "model_queue",
    ):
        assert final[table] == initial[table], table + " changed during admission"
    assert all(
        row["usage"]["paid_attempts"] == 0
        and row["usage"]["successful_reports"] == 0
        and row["usage"]["spent_units"] == 0
        for row in final["daily_product_days"]
    )
    cases.append(
        "fenced_unstarted_products_close_without_dispatch_fees_or_report_changes"
    )
    if orchestration_ids is not None:
        from tools.verification.competition_orchestration_cases import verify as execute

        cases += execute(resources, prepared, proof, service, orchestration_ids)
    return cases
