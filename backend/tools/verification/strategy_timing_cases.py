"""Synthetic source/model progression through the installed timing SQL guards."""

from __future__ import annotations

import hashlib
import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.research_reports.automatic_collection_plan import (
    bind_target_collection,
)
from game_market_intel.research_reports.competition_bindings import collection_payload
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.storage.postgresql.automatic_candidates import append_candidates
from game_market_intel.storage.postgresql.automatic_collection import register_target
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from tools.verification.automatic_plan_pg import transaction
from tools.verification.automatic_root_fixture import complete_root
from tools.verification.competition_model_cases import MODEL
from tools.verification.model_risk_cases import CONFIGURE as QUEUE
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.strategy_fixtures import request_for


def verify(
    resources,
    proof,
    execution,
    parent,
    raw,
    admission,
    *,
    elapsed=135,
    late_settlement=False,
):
    admin, runtime, *_ = resources
    owner = proof.owner
    raw = complete_root(admin, runtime, proof, parent, raw)
    original = JointReportExport.model_validate_json(raw)
    run = uuid4()
    with transaction(runtime, proof) as s:
        now = s.scalar(text("SELECT clock_timestamp()"))
        assert s.scalar(
            text("SELECT gmi.daily_product_operation(:o,:a,:h,'strategy',:r,true)"),
            dict(o=owner, a=parent.attempt_id, h=parent.request_sha256, r=run),
        )
    target = bind_target_collection(
        execution,
        ProductExecutionContext(owner, parent.attempt_id, parent.request_sha256),
        execution.policy,
        report_id=original.report.report_id,
        original_sha256=hashlib.sha256(raw).hexdigest(),
        original_bytes=raw,
        now=now,
    )
    expected_version = {
        "strategic-plan-v1": "strategic-competition-plan-v3",
        "strategic-plan-v2": "strategic-competition-plan-v5",
        "strategic-plan-v3": "strategic-competition-plan-v6",
    }[execution.model_plan.version]
    assert target.plan.version == expected_version
    with transaction(runtime, proof) as s:
        initial = register_target(s, execution, target, raw, run)
    prior = snapshot_data(admin)
    with transaction(runtime, proof) as s:
        assert register_target(s, execution, target, raw, run) == initial
    assert snapshot_data(admin) == prior
    with transaction(runtime, proof) as s:
        repo = PostgresqlStrategyRepository(s, owner, lambda: None)
        receipt = initial
        # Offline failure of the target profile: no token/provider dispatch.
        for row in initial.collection_receipts:
            if row.call.stage != "history":
                receipt = repo.collection_command(
                    receipt.report_id,
                    run,
                    "source_release",
                    call=row.call,
                    binding=receipt.binding_sha256,
                    plan=receipt.plan,
                )
        now = s.scalar(text("SELECT clock_timestamp()"))
        phase = append_candidates(s, execution, target, receipt, None, now=now)
        assert phase.receipt.automatic_budget == initial.automatic_budget
        assert phase.receipt.deadline_at == initial.deadline_at
        receipt = repo.collection_command(
            initial.report_id,
            run,
            "release_unused",
            binding=phase.receipt.binding_sha256,
            plan=phase.receipt.plan,
        )
        now = s.scalar(text("SELECT clock_timestamp()"))
        originals = {receipt.report_id: raw}
        base = build_bundle(
            request_for((raw,), now),
            originals,
            receipt.plan.model_plan.source_grants,
            now=now,
        )
        bundle = CompetitionBundle(
            base=base,
            collected_at=now,
            discovery=None,
            decisions=(),
            profiles=(),
            histories=(),
            collection_limitations=phase.binding.limitations,
        )
        payload = collection_payload(
            bundle, receipt, expected_base=base, originals=originals, now=now
        )
        saved = repo.publish_collection(receipt, payload)
        assert saved.state == "collected"
        assert all(row.state == "released" for row in saved.collection_receipts)
    with transaction(runtime, proof) as s:
        repo = PostgresqlStrategyRepository(s, owner, lambda: None)
        assert repo.read_collection_bytes(initial.report_id, run) == payload
    uses = (*saved.plan.profiles, *(row.use for row in saved.plan.histories))
    manual = any(row.retention_until is None for row in uses)
    with admin.connect() as c:
        retained_until = c.scalar(
            text(
                "SELECT retention_until FROM gmi.competition_collection_artifacts "
                "WHERE owner_user_id=:o AND run_id=:r"
            ),
            dict(o=owner, r=run),
        )
        expected = None if manual else min(row.retention_until for row in uses)
        assert retained_until == expected

    admission(False)
    with runtime.operator_engine.begin() as c:
        digest = c.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        c.scalar(QUEUE, dict(digest=digest, active=2, unresolved=3, held=1_000_000))
    admission(True)

    def command(s, action, **changes):
        args = dict(
            o=owner,
            r=initial.report_id,
            run=run,
            action=action,
            stage=None,
            binding=saved.binding_sha256,
            plan=execution.model_plan.model_dump_json(),
            inputs=json.dumps(
                [
                    dict(
                        report_id=initial.report_id,
                        original_sha256=target.original_sha256,
                    )
                ]
            )
            if action == "reserve"
            else None,
            amount=None,
            payload=None,
        )
        args.update(changes)
        return s.scalar(MODEL, args)

    with transaction(runtime, proof) as s:
        assert s.scalar(
            text("SELECT gmi.model_queue_command(:o,'strategy',:r,'enter')"),
            dict(o=owner, r=run),
        ) in {"ready", "queue_duplicate"}
        command(s, "reserve")
        command(s, "dispatch", stage="synthesis")
        command(s, "settle", stage="synthesis", amount=17)
    # Test-only elapsed time: exercise the database's original operation anchor.
    # No sleep, provider call, lease extension or production timestamp mutation.
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.strategy_attempts SET created_at="
                "created_at-make_interval(secs=>:elapsed) WHERE run_id=:r"
            ),
            dict(r=run, elapsed=elapsed),
        )

    def rejected(action, **changes):
        before = snapshot_data(admin)
        try:
            with transaction(runtime, proof) as s:
                command(s, action, **changes)
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("Expired strategic action was accepted.")
        assert snapshot_data(admin) == before

    document = dict(
        schema_version=(
            "saved_strategic_research_v3"
            if execution.model_plan.version == "strategic-plan-v3"
            else "saved_strategic_research_v2"
        ),
        artifact=dict(analysis_id="strategy-" + run.hex, bundle=json.loads(payload)),
    )
    encoded = json.dumps(document).encode()
    expired = elapsed > execution.model_plan.deadline_seconds
    if expired:
        rejected("dispatch", stage="review")
    else:
        with transaction(runtime, proof) as s:
            command(s, "dispatch", stage="review")
        if late_settlement:
            with admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.strategy_attempts SET created_at="
                        "clock_timestamp()-interval '271 seconds' WHERE run_id=:r"
                    ),
                    dict(r=run),
                )
        with transaction(runtime, proof) as s:
            command(s, "settle", stage="review", amount=19)
        if late_settlement:
            rejected("complete", payload=encoded)
        else:
            wrong_version = dict(
                document,
                schema_version=(
                    "saved_strategic_research_v2"
                    if execution.model_plan.version == "strategic-plan-v3"
                    else "saved_strategic_research_v3"
                ),
            )
            rejected("complete", payload=json.dumps(wrong_version).encode())
    with transaction(runtime, proof) as s:
        result = (
            command(s, "fail")
            if expired or late_settlement
            else command(s, "complete", payload=encoded)
        )
        assert result["slot_released"]
        assert result["synthesis_spent"] == 17
        assert result["review_spent"] == (None if expired else 19)
        if expired or late_settlement:
            assert result["state"] == "failed" and result["artifact_sha256"] is None
        else:
            assert result["state"] == "completed"
            assert result["artifact_sha256"] == hashlib.sha256(encoded).hexdigest()
    with transaction(runtime, proof) as s:
        observed = command(s, "inspect")
        assert observed == result | {"replacement_allowed": False}
    if not manual:
        # Synthetic expiry proves the finite publication cannot become unlimited
        # solely because its timing version changed. No retained bytes renewed.
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.competition_collection_artifacts SET "
                    "retention_until=clock_timestamp()-interval '1 second' "
                    "WHERE owner_user_id=:o AND run_id=:r"
                ),
                dict(o=owner, r=run),
            )
        with transaction(runtime, proof) as s:
            repo = PostgresqlStrategyRepository(s, owner, lambda: None)
            assert repo.read_collection_bytes(initial.report_id, run) is None
    # This component fixture does not claim full report verification. Mirror the
    # two known synthetic charges through the restricted journal and close with
    # no successful-product result before another policy can be configured.
    with transaction(runtime, proof) as s:
        values = dict(o=owner, a=parent.attempt_id)
        current = s.scalar(
            text(
                "SELECT state FROM gmi.daily_product_attempts "
                "WHERE owner_user_id=:o AND attempt_id=:a"
            ),
            values,
        )
        parent = ProductAttempt.model_validate_json(json.dumps(current))
        now = s.scalar(text("SELECT clock_timestamp()"))
        for stage, amount in (
            ("strategic_synthesis", result["synthesis_spent"]),
            ("strategic_review", result["review_spent"]),
        ):
            if amount is not None:
                parent = parent.dispatch(stage, now).settle(stage, amount, now)
        closed = parent.fail_after_fencing(now)
        s.execute(
            text(
                "UPDATE gmi.daily_product_attempts SET state=CAST(:p AS jsonb),"
                "revision=revision+1,updated_at=:t "
                "WHERE owner_user_id=:o AND attempt_id=:a"
            ),
            values | dict(p=closed.model_dump_json(), t=now),
        )
        rows = s.scalars(
            text(
                "SELECT state FROM gmi.daily_product_attempts "
                "WHERE owner_user_id=:o AND day=:d"
            ),
            dict(o=owner, d=closed.window.day),
        )
        usage = DailyUsage.from_attempts(
            owner,
            closed.window,
            [ProductAttempt.model_validate_json(json.dumps(row)) for row in rows],
        )
        assert usage.held_units == 0
        s.execute(
            text(
                "UPDATE gmi.daily_product_days SET usage=CAST(:p AS jsonb) "
                "WHERE owner_user_id=:o AND day=:d"
            ),
            dict(p=usage.model_dump_json(), o=owner, d=closed.window.day),
        )
    custody = "manual" if manual else "finite (including expiry refusal)"
    return [
        "new collection registration/replay preserves request bytes and deadlines",
        "optional collection failure preserves valid retained root evidence",
        f"{custody} custody is preserved after every optional source fails",
        (
            f"{execution.model_plan.version}: dispatch denied after {elapsed} seconds"
            if expired
            else "late known settlement survives expiry; publication denied"
            if late_settlement
            else "review and publication succeed at synthetic 135-second elapsed time"
        ),
        "known fees remain exact and unused reservations/occupancy release",
    ]
