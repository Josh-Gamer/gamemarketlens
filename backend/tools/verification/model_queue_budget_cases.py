"""Real restricted queue transactions with explicit synthetic clock boundaries."""

import json
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import StageCharge
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    ResearchCostOperation,
    configure_synthetic_cost,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.daily_product_policy_cases import configure
from tools.verification.model_risk_cases import CONFIGURE


def verify(resources, proofs, output):
    admin, runtime, *_, owners = resources

    def factory(owner):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=owner
        )

    queue = PostgresqlModelQueue(factory)
    admission = ResearchCostAdmission(factory, availability=True, queue=queue)
    cost = ResearchCostPolicy(
        version="queue-budget-synthetic-v1",
        model="synthetic-model",
        currency="USD",
        unit="usd_nano",
        synthetic=True,
        bound_method="responses-full-context-v1",
        input_ceiling=4096,
        extraction_output=512,
        synthesis_output=512,
        request_bytes=1048576,
        input_rate=4,
        cached_input_rate=1,
        output_rate=2,
        service_tier="default",
        source_policy="existing-free-sources-v1",
    )
    # Catalog-only bootstrap intentionally has no fee configuration.
    with Session(runtime.operator_engine) as session:
        configure_synthetic_cost(
            session, cost, limit=1_000_000, concurrent=2, enabled=False
        )
        for owner in owners:
            configure_synthetic_cost(
                session,
                cost,
                limit=1_000_000,
                concurrent=2,
                enabled=False,
                owner=owner,
                owner_limit=1_000_000,
                owner_concurrent=1,
                eligible=True,
            )
        session.commit()
    with runtime.operator_engine.begin() as c:
        digest = c.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        c.scalar(
            CONFIGURE, dict(digest=digest, active=2, unresolved=3, held=2_000_000_000)
        )
    configure(
        runtime.operator_engine,
        {
            "version": "synthetic-queue-budget-v1",
            "timezone": "UTC",
            "successful_reports": 5,
            "paid_attempts": 7,
            "risk_units": 2_000_000_000,
        },
        reason="initial",
    )
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
        c.execute(text("UPDATE gmi.research_cost_owners SET eligible=true"))
    with authorization_scope(proofs[0]), factory(owners[0]) as u:
        policy = u.research_cost.policy()

    def counters():
        with admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count "
                        "FROM gmi.research_cost_control"
                    )
                ).one()
            )

    def command(index, operation, action):
        with authorization_scope(proofs[index]):
            return queue._command(owners[index], "research", operation, action)

    before = counters()
    active = []
    for index in (0, 1):
        with authorization_scope(proofs[index]):
            active.append(admission.reserve(owners[index], policy.model))
    occupied = counters()
    assert occupied[2] == 2 and occupied[1] > before[1]
    third = uuid4()
    assert command(2, third, "enter") == "waiting"
    assert counters() == occupied
    with admin.begin() as c:
        # Explicit boundary fixture, not 80 seconds of observed production latency.
        c.execute(
            text(
                "UPDATE gmi.model_queue "
                "SET created_at=created_at-interval '80 seconds',"
                "deadline=deadline-interval '80 seconds' WHERE operation_id=:o"
            ),
            {"o": third},
        )
        lifetime = c.scalar(
            text(
                "SELECT extract(epoch FROM deadline-created_at) FROM gmi.model_queue "
                "WHERE operation_id=:o"
            ),
            {"o": third},
        )
        assert 329 <= lifetime <= 331
    assert command(2, third, "claim") == "waiting"
    assert counters() == occupied
    admission.close(active[0])
    assert command(2, third, "claim") == "ready"
    with authorization_scope(proofs[2]), factory(owners[2]) as u:
        assert u.research_cost.command(third, "reserve", policy=policy)["outcome"] == (
            "reserved"
        )
        u.commit()
    assert counters()[2] == 2
    admission.close(active[1])
    admission.close(
        ResearchCostOperation(third, owners[2], policy, authorization=proofs[2])
    )
    assert counters() == before

    cancelled = uuid4()
    assert command(2, cancelled, "enter") == "ready"
    assert command(2, cancelled, "cancel") == "cancelled"
    assert command(2, cancelled, "claim") == "queue_expired"
    assert counters() == before
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.model_queue "
                    "WHERE state IN ('waiting','ready','running','recovering')"
                )
            )
            == 0
        )

    context = ProductExecutionContext(owners[2], uuid4(), "c" * 64)
    plan = tuple(
        StageCharge(
            stage=stage,
            cost_policy=policy,
            reserved_units=policy.reserve(stage),
            state="planned",
        )
        for stage in ("extraction", "synthesis")
    )
    with authorization_scope(proofs[2]), factory(owners[2]) as u:
        attempt = u.daily_products.reserve(
            context.attempt_id, context.request_sha256, "report", plan
        ).attempt
        u.commit()
    operation = uuid4()
    try:
        with authorization_scope(proofs[2]), factory(owners[2]) as u:
            # Real operation/savepoint; clock fixture leaves only 299 seconds.
            repository = u.daily_products
            repository._now = lambda: attempt.expires_at - timedelta(seconds=299)
            repository.operation(context, "research", operation, bind=True)
            u.commit()
    except ModelQueueUnavailable:
        pass
    else:
        raise AssertionError("A stage with insufficient remaining budget was admitted.")
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.daily_product_operations "
                    "WHERE operation_id=:o"
                ),
                {"o": operation},
            )
            == 0
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.research_cost_operations "
                    "WHERE operation_id=:o"
                ),
                {"o": operation},
            )
            == 0
        )
    assert counters() == before
    with authorization_scope(proofs[2]), factory(owners[2]) as u:
        closed = u.daily_products.fail_after_fencing(context.attempt_id)
        assert closed.closed_at is not None and closed.result is None
        u.commit()
    evidence = {
        "restricted_two_slots_third_owner": True,
        "synthetic_ticket_age_seconds": 80,
        "waiting_holds_money_or_slot": False,
        "claim_after_predecessor_close": True,
        "cancel_prevents_claim": True,
        "insufficient_product_budget_rolls_back_binding": True,
        "final_active_queue": 0,
        "fee_counters_unchanged": True,
        "live_calls": 0,
        "production_sql": 0,
        "latency_scope": "task PostgreSQL with explicit boundary clock fixtures",
    }
    (output / "queue-runtime.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(evidence), flush=True)
