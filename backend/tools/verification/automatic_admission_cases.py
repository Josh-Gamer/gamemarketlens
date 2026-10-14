"""Real service/UOW/SQL admission with fictional accounts and no transports."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.public_product_configuration import PUBLIC_DAILY_LIMITS
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_request import OwnedProductRequestService
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceError,
)
from game_market_intel.storage.postgresql.daily_product import DailyProductRefused
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.controlled_policy_cases import apply, parameters, state
from tools.verification.native_identity_pg import snapshot_data

CONFIGURE = text("SELECT gmi.configure_uniform_research_policy(:p,:enabled)")


def verify(resources, prepared, output):
    admin, runtime, *_ = resources
    proofs, originals, policy, _, admission = prepared
    games = tuple(
        JointReportExport.model_validate_json(o).report.research_object
        for o in originals
    )
    limits = PUBLIC_DAILY_LIMITS
    operator = runtime.operator_engine
    apply(operator, parameters(state(operator), daily=True, manual=False))
    with runtime.operator_engine.begin() as c:
        assert c.scalar(CONFIGURE, dict(p=canonical(policy), enabled=True))
    # Synthetic fixture dimensions: administrator is not a quota exemption.
    with admin.begin() as c:
        identity = c.execute(
            text("SELECT * FROM gmi.external_identities WHERE user_id=:o"),
            dict(o=proofs[0].owner),
        ).mappings()
        identity = identity.one()
        c.execute(
            text(
                "INSERT INTO gmi.administration_grants "
                "(user_id,external_identity_id,issuer_sha256,subject_sha256,"
                "revision,capabilities,changed_at) VALUES(:o,:i,"
                "encode(sha256(convert_to(:issuer,'UTF8')),'hex'),"
                "encode(sha256(convert_to(:subject,'UTF8')),'hex'),"
                "1,ARRAY['observe'],clock_timestamp())"
            ),
            dict(
                o=proofs[0].owner,
                i=identity["external_identity_id"],
                issuer=identity["issuer"],
                subject=identity["subject"],
            ),
        )
        long_term = c.execute(
            text("SELECT * FROM gmi.external_identities WHERE user_id=:o"),
            dict(o=proofs[2].owner),
        ).mappings()
        long_term = long_term.one()
    with runtime.operator_engine.begin() as c:
        c.scalar(
            text("SELECT gmi.configure_test_account('grant',1,:o,:i,:issuer,:subject)"),
            dict(
                o=proofs[2].owner,
                i=long_term["external_identity_id"],
                issuer=long_term["issuer"],
                subject=long_term["subject"],
            ),
        )
    admission(True)

    def factory(owner):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated,
            owner_user_id=owner,
        )

    service = OwnedProductRequestService(
        factory,
        clock=lambda: datetime.now(UTC),
        automatic_enabled=True,
    )
    passed = []

    def context(index=0, digest="d" * 64):
        return ProductExecutionContext(proofs[index].owner, uuid4(), digest)

    def begin(ctx, index=0, game=0):
        with authorization_scope(proofs[index]):
            return service.begin(
                ctx,
                language=None,
                strategy_enabled=True,
                selected=games[game],
            )

    def rejected(label, action, error=PersistenceError, reason=None):
        before = snapshot_data(admin)
        try:
            action()
        except error as exc:
            if error is RuntimeError:
                assert type(exc) is RuntimeError
                assert str(exc) == "synthetic precommit failure"
            if reason is not None:
                assert exc.reason == reason, label
        else:
            raise AssertionError(label + " accepted")
        assert snapshot_data(admin) == before, label
        passed.append(label)

    with patch.object(
        PostgresqlAuthenticatedPersistenceUnitOfWork,
        "commit",
        side_effect=RuntimeError("synthetic precommit failure"),
    ):
        rejected(
            "precommit failure rolls back plan/day/attempt/event",
            lambda: begin(context()),
            RuntimeError,
        )

    initial = []
    for index, label in enumerate(("administrator", "ordinary", "long-term")):
        ctx = context(index)
        start = begin(ctx, index, index)
        plan = start.automatic_plan
        assert plan is not None and not start.replayed
        assert plan.policy == policy and plan.owner_user_id == proofs[index].owner
        assert start.attempt.stages == plan.stages
        assert start.attempt.execution_budget == plan.budget
        with authorization_scope(proofs[index]), factory(proofs[index].owner) as u:
            daily = u.daily_products.snapshot()
            assert daily.limits == limits and daily.exempt == (index == 2)
            assert daily.usage.reserved_reports == 1
            assert daily.usage.paid_attempts == daily.usage.successful_reports == 0
            saved = u._session.scalar(
                text("SELECT gmi.read_automatic_research_plan(:o,:a)"),
                dict(o=proofs[index].owner, a=ctx.attempt_id),
            )
            assert bytes(saved) == canonical(plan)
            u.rollback()
        initial.append((ctx, start))
        passed.append(label + " receives automatic plan through real service/SQL")

    # Reopening the journal does not compile or dispatch again.
    before = snapshot_data(admin)
    duplicate = begin(initial[0][0])
    assert duplicate.replayed and duplicate.automatic_plan is None
    assert duplicate.attempt == initial[0][1].attempt
    assert snapshot_data(admin) == before
    rejected(
        "same request ID cannot change digest",
        lambda: begin(
            ProductExecutionContext(
                proofs[0].owner,
                initial[0][0].attempt_id,
                "e" * 64,
            )
        ),
        PersistenceConflictError,
    )
    rejected(
        "another account cannot submit owner's request", lambda: begin(initial[0][0], 1)
    )
    with authorization_scope(proofs[1]):
        assert service.read(proofs[1].owner, initial[0][0].attempt_id) is None
    passed.append("replay is read-only and cross-owner reads are isolated")

    barrier = Barrier(2)
    ctx = context(1)

    def submit():
        barrier.wait(timeout=10)
        return begin(ctx, 1)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(submit), pool.submit(submit)]
        results = [f.result(timeout=20) for f in futures]
    assert sorted(r.replayed for r in results) == [False, True]
    assert results[0].attempt == results[1].attempt
    assert sum(r.automatic_plan is not None for r in results) == 1
    passed.append("concurrent duplicate creates one immutable plan/reservation")

    for index, existing in ((0, 1), (1, 2)):
        for number in range(existing, 5):
            begin(context(index), index, number % len(games))
        rejected(
            "administrator quota" if index == 0 else "ordinary quota",
            lambda: begin(context(index), index),
            DailyProductRefused,
            "daily_reports",
        )
    for _ in range(5):
        begin(context(2), 2)
    passed.append("long-term exemption preserves normal automatic entry beyond five")

    # Synthetic allowance fixture exercises the real owned allowance read.
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.administration_allowances"
                "(owner_user_id,day,policy_version,revision,limits)"
                " VALUES(:o,(clock_timestamp() AT TIME ZONE 'UTC')::date,:p,1,"
                "CAST(:limits AS jsonb))"
            ),
            dict(
                o=proofs[1].owner,
                p=limits.version,
                limits=json.dumps(
                    dict(
                        successful_reports=6, paid_attempts=8, risk_units=10_000_000_000
                    )
                ),
            ),
        )
    begin(context(1), 1)
    rejected(
        "supplement consumed once",
        lambda: begin(context(1), 1),
        DailyProductRefused,
        "daily_reports",
    )
    passed.append("current-day owned allowance applies to automatic admission")

    # Disable policy leaves committed evidence readable and forbids fresh plans.
    with runtime.operator_engine.begin() as c:
        assert c.scalar(CONFIGURE, dict(p=canonical(policy), enabled=False))
    rejected(
        "disabled policy cannot fall back to fixed plan", lambda: begin(context(2), 2)
    )
    before = snapshot_data(admin)
    duplicate = begin(initial[2][0], 2)
    assert duplicate.replayed and duplicate.attempt == initial[2][1].attempt
    assert snapshot_data(admin) == before
    with admin.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM gmi.uniform_research_policies")) == 1
        assert c.scalar(text("SELECT count(*) FROM gmi.uniform_research_events")) == 2
        assert c.scalar(text("SELECT active_count FROM gmi.research_cost_control")) == 0
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.competition_collection_control"))
            == 0
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.strategy_control WHERE owner_user_id=:o"
                ),
                dict(o=proofs[1].owner),
            )
            == 0
        )
    passed.append("no account/game A/B catalog, execution slot or provider dispatch")
    result = dict(
        cases=passed,
        production_sql=0,
        live_calls=0,
        selected_game_http="NOT YET VERIFIED",
    )
    (output / "automatic-admission.json").write_text(
        json.dumps(result, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result), flush=True)
