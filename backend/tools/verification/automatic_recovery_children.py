"""Both child paths use the same durable recovery and immutable report custody."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from functools import partial
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    check_response,
)
from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.automatic_recovery_cases import SyntheticLookup, denied
from tools.verification.strategy_fixtures import request_for


def verify(resources, store, setup):
    admin, runtime, *_, owners = resources
    proofs, retained, plan, originals = setup
    owner = owners[0]
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )

    def uow(target):
        return factory(owner_user_id=target)

    queue = PostgresqlModelQueue(uow)
    translation_policy = plan.cost.model_copy(
        update={
            "version": plan.cost.version + ".translation-v1",
            "translation_output": 512,
        }
    )
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
            {"p": translation_policy.model_dump_json()},
        )
        assert c.scalar(
            text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),true)"),
            {"o": owner, "p": plan.model_dump_json()},
        )
    translation_binding = TranslationBinding.for_original(
        owner, originals[0], version="joint-report-translation-v1"
    )
    request = request_for(retained, datetime.now(UTC))
    request_hash = fingerprint([str(owner), request.model_dump(mode="json")])

    def counters():
        with admin.connect() as c:
            return c.execute(
                text(
                    "SELECT held_units,spent_units,active_count "
                    "FROM gmi.research_cost_control"
                )
            ).one()

    baseline = counters()
    prior_strategy = None
    for kind, selected_stage in (
        ("translation", "translation"),
        ("strategy", "extraction"),
        ("strategy", "synthesis"),
    ):
        operation = uuid4()

        def child(action, *, stage=None, amount=None):
            with authorization_scope(proofs[0]), uow(owner) as transaction:
                if kind == "translation":
                    result = transaction.report_translation.command(
                        translation_binding.report_id,
                        operation,
                        action,
                        binding=translation_binding,
                        policy=translation_policy,
                    )
                else:
                    result = transaction.strategy.command(
                        request.selections[0].report_id,
                        operation,
                        action,
                        binding=request_hash,
                        plan=plan,
                        request=request if action == "reserve" else None,
                        prior=prior_strategy if action == "reserve" else None,
                        stage=stage,
                        amount=amount,
                    )
                transaction.commit()
                return result

        with authorization_scope(proofs[0]):
            queue.acquire(owner, kind, operation)
        child("reserve")
        child("dispatch", stage="synthesis" if kind == "strategy" else None)
        if selected_stage == "synthesis":
            child("settle", stage="synthesis", amount=0)
            child("dispatch", stage="review")
        recorder = BoundModelExecution(uow, kind, operation, owner, proofs[0])
        policy = translation_policy if kind == "translation" else plan.cost
        binding = ModelRequestBinding(
            operation_id=operation,
            stage=selected_stage,
            model=policy.model,
            request_sha256="b" * 64,
        )
        recorder.register(binding)
        lookup = SyntheticLookup(binding, "resp_child_" + operation.hex)
        observed = bound_observation(binding, {**lookup.value, "status": "in_progress"})
        assert observed is not None
        recorder.observe(observed)
        child("fail")
        recorder.finish()
        assert store.claim() is None
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.model_recovery_jobs SET next_at=clock_timestamp() "
                    "WHERE operation_id=:o"
                ),
                {"o": operation},
            )
        lease = store.claim()
        assert lease is not None and lease.binding.stage == selected_stage
        assert lease.kind == kind
        if kind == "translation":
            # A crashed reader consumes its lease. Late completion cannot settle.
            with admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.model_recovery_checks "
                        "SET issued_at=statement_timestamp()-interval '2 minutes',"
                        "expires_at=statement_timestamp()-interval '1 minute' "
                        "WHERE lease_id=:l"
                    ),
                    {"l": lease.lease_id},
                )
                c.execute(
                    text(
                        "UPDATE gmi.model_recovery_jobs "
                        "SET lease_expires=statement_timestamp()-interval '1 minute',"
                        "next_at=clock_timestamp() WHERE operation_id=:o"
                    ),
                    {"o": operation},
                )
            assert not store.finish(lease, RecoveryCheck(result="not_found"))
            newer = store.claim()
            assert newer is not None and newer.attempt == 2
            assert newer.lease_id != lease.lease_id
            assert not store.finish(lease, RecoveryCheck(result="not_found"))
            lease = newer
        checked = check_response(lease, lookup, clock=lambda: datetime.now(UTC))
        assert checked.result == "terminal_usage"
        altered = checked.model_dump(mode="json")
        altered["observation"]["binding"]["operation_id"] = str(uuid4())
        denied(
            runtime.authenticated_engine,
            text("SELECT gmi.finish_model_recovery(:l,CAST(:r AS jsonb))"),
            {"l": lease.lease_id, "r": json.dumps(altered)},
        )
        before = counters()
        assert store.finish(lease, checked)
        assert store.finish(lease, checked)
        recorder.finish()
        after = counters()
        assert before.active_count == after.active_count == 0
        assert after.held_units == baseline.held_units
        assert (
            after.spent_units == before.spent_units + checked.evidence.amount_usd_nano
        )
        assert lookup.calls == 1
        if kind == "strategy":
            prior_strategy = operation

    with authorization_scope(proofs[0]), uow(owner) as transaction:
        for raw in originals:
            identifier = json.loads(raw)["report"]["report_id"]
            assert (
                transaction.automatic_reports.read_active(identifier).report_json_bytes
                == raw
            )
    print(
        "SC20 translation, strategy synthesis/review, expired lease, "
        "wrong binding and unchanged originals PASS",
        flush=True,
    )
