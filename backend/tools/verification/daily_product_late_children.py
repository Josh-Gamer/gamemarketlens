"""Expired translation and both strategy stages retain exact product accounting."""

import json
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import StageCharge
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql.automatic_recovery import (
    PostgresqlRecoveryStore,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.daily_product_late_cases import verify as late_cases
from tools.verification.strategy_fixtures import request_for


def verify(
    resources,
    proofs,
    retained,
    plan,
    prior_strategy,
    originals,
    output,
    *,
    settlement_first=False,
):
    admin, runtime, *_, owners = resources
    owner, proof = owners[0], proofs[0]
    store = PostgresqlRecoveryStore(runtime.authenticated_engine)

    def factory(target):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=target
        )

    queue = PostgresqlModelQueue(factory)
    # Earlier quota cases deliberately retain three unstarted reservations.
    # Close only those exact, unbound fixtures through the normal journal path;
    # never reset a paid attempt, counter, policy or immutable receipt.
    with authorization_scope(proof), factory(owner) as u:
        before = u.daily_products.snapshot().usage
        identities = u._session.scalars(
            text(
                "SELECT attempt_id FROM gmi.daily_product_attempts a "
                "WHERE owner_user_id=:owner AND day=:day "
                "AND state->>'closed_at' IS NULL "
                "AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements("
                "a.state->'stages') s WHERE s->>'state'<>'planned')"
            ),
            {"owner": owner, "day": before.window.day},
        ).all()
        assert len(identities) == 3
        released = 0
        for identity in identities:
            unused = u.daily_products.read(identity)
            assert unused.kind == "report"
            assert all(s.execution is None for s in unused.stages)
            released += unused.held_units
            closed = u.daily_products.fail_after_fencing(identity)
            assert not closed.dispatched and closed.spent_units == 0
        after = u.daily_products.snapshot().usage
        assert after.model_dump() == {
            **before.model_dump(),
            "reserved_reports": before.reserved_reports - 3,
            "reserved_attempts": before.reserved_attempts - 3,
            "held_units": before.held_units - released,
        }
        u.commit()
    translation_policy = plan.cost.model_copy(
        update={
            "version": plan.cost.version + ".translation-v1",
            "translation_output": 512,
        }
    )
    # Use a separate retained original: original[0] belongs to the already
    # verified abandonment case and cannot silently start another translation.
    original = TranslationBinding.for_original(
        owner, originals[2], version="joint-report-translation-v1"
    )
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.report_translation_attempts "
                    "WHERE owner_user_id=:owner AND report_id=:report"
                ),
                {"owner": owner, "report": original.report_id},
            )
            == 0
        )
    for kind, selected in (
        ("translation", "translation"),
        ("strategy", "extraction"),
        ("strategy", "synthesis"),
    ):
        policy = translation_policy if kind == "translation" else plan.cost
        stages = (
            (("language", "translation"),)
            if kind == "translation"
            else (
                ("strategic_synthesis", "extraction"),
                ("strategic_review", "synthesis"),
            )
        )
        context = ProductExecutionContext(owner, uuid4(), uuid4().hex * 2)
        with authorization_scope(proof), factory(owner) as u:
            u.daily_products.reserve(
                context.attempt_id,
                context.request_sha256,
                kind,
                tuple(
                    StageCharge(
                        stage=name,
                        cost_policy=policy,
                        reserved_units=policy.reserve(stage),
                        state="planned",
                    )
                    for name, stage in stages
                ),
            )
            u.commit()
        request = request_for(retained, datetime.now(UTC))
        request_hash = fingerprint([str(owner), request.model_dump(mode="json")])
        operation = uuid4()
        with authorization_scope(proof), factory(owner) as u:
            u.daily_products.operation(context, kind, operation, bind=True)
            u.commit()
        with authorization_scope(proof), product_execution_scope(context):
            execution = BoundModelExecution(factory, kind, operation, owner, proof)
            queue.acquire(owner, kind, operation)

        def child(action, stage=None, amount=None):
            with authorization_scope(proof), factory(owner) as u:
                if kind == "translation":
                    result = u.report_translation.command(
                        original.report_id,
                        operation,
                        action,
                        binding=original,
                        policy=policy,
                    )
                else:
                    result = u.strategy.command(
                        request.selections[0].report_id,
                        operation,
                        action,
                        binding=request_hash,
                        plan=plan,
                        prior=prior_strategy if action == "reserve" else None,
                        request=request if action == "reserve" else None,
                        stage=stage,
                        amount=amount,
                    )
                    if action == "settle":
                        u.daily_products.settle_bound(
                            context, kind, operation, "extraction", amount
                        )
                assert result is not None
                u.commit()

        child("reserve")
        child("dispatch", "synthesis" if kind == "strategy" else None)
        if selected == "synthesis":
            previous = ModelRequestBinding(
                operation_id=operation,
                stage="extraction",
                model=policy.model,
                request_sha256=uuid4().hex * 2,
            )
            execution.register(previous, policy)
            execution.invoked(previous)
            child("settle", "synthesis", 3)
            child("dispatch", "review")
        binding = ModelRequestBinding(
            operation_id=operation,
            stage=selected,
            model=policy.model,
            request_sha256=uuid4().hex * 2,
        )
        execution.register(binding, policy)
        if settlement_first:
            from tools.verification.daily_product_close_cases import verify_unfenced

            verify_unfenced(resources, context, proof)
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.model_queue SET "
                    "created_at=clock_timestamp()-interval '301 seconds',"
                    "deadline=clock_timestamp()-interval '1 second' "
                    "WHERE kind=:k AND operation_id=:o"
                ),
                {"k": kind, "o": operation},
            )
        assert store.claim() is None  # Exact queue expiry fences the child worker.
        with admin.connect() as c:
            assert (
                c.scalar(
                    text(
                        "SELECT state FROM gmi.model_queue "
                        "WHERE kind=:k AND operation_id=:o"
                    ),
                    {"k": kind, "o": operation},
                )
                == "expired"
            )
        if settlement_first:
            from tools.verification.daily_product_close_cases import (
                verify as close_case,
            )

            close_case(resources, context, proof, execution, binding, output)
        else:
            with authorization_scope(proof), factory(owner) as u:
                closed = u.daily_products.fail_after_fencing(context.attempt_id)
                u.commit()
            late_cases(
                resources,
                [(context, proof, execution, binding, closed)],
                output,
                scope=kind + "-" + selected,
                configure=False,
            )
        if kind == "strategy":
            prior_strategy = operation

    with authorization_scope(proof), factory(owner) as u:
        for raw in originals:
            identifier = json.loads(raw)["report"]["report_id"]
            assert u.automatic_reports.read_active(identifier).report_json_bytes == raw
    print(
        "SC21 expired translation, strategy synthesis/review and original custody PASS",
        flush=True,
    )
