"""Automatic target queue/receipt guards on real isolated PostgreSQL roles."""

from __future__ import annotations

import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from tools.verification.automatic_plan_pg import insert_parent, product, transaction
from tools.verification.competition_store_cases import COMMAND, OBSERVATION, QUEUE
from tools.verification.native_identity_pg import snapshot_data


def verify(admin, runtime, proof, receipt, configure):
    passed = []
    profile = receipt.plan.profiles[0].igdb_id
    token = f"igdb-{profile}-token"
    ticket = uuid4()

    def command(s, action="inspect", stage=None, **changes):
        args = dict(
            o=proof.owner,
            r=receipt.report_id,
            run=receipt.run_id,
            action=action,
            stage=stage,
            binding=receipt.binding_sha256,
            plan=receipt.plan.model_dump_json(),
            payload=None,
        )
        return s.scalar(COMMAND, args | changes)

    def queue(s, action="enter", **changes):
        args = dict(
            o=proof.owner,
            ticket=ticket,
            run=receipt.run_id,
            provider="igdb",
            step=f"competition-igdb-{profile}",
            action=action,
            remaining=114000,
        )
        return s.scalar(QUEUE, args | changes)

    def permit(s, **changes):
        assert queue(s, **changes)["outcome"] == "running"
        s.execute(
            text("SELECT set_config('app.source_turn_id',:t,true)"),
            dict(t=str(ticket)),
        )

    def check(label, callback, *, reject=False):
        before = snapshot_data(admin)
        try:
            with transaction(runtime, proof) as s:
                callback(s)
                if reject:
                    raise AssertionError(label + " was accepted")
                s.rollback()
        except DBAPIError as error:
            if not reject:
                raise
            assert error.orig.sqlstate == "P0001", (label, error.orig.sqlstate)
        assert snapshot_data(admin) == before, label
        passed.append(label)

    check(
        "automatic dispatch still requires its source turn",
        lambda s: command(s, "source_dispatch", token),
        reject=True,
    )
    for label, changes in (
        ("unplanned profile", dict(step="competition-igdb-999999999")),
        ("unplanned history", dict(provider="itad", step="competition-history-5")),
        ("wrong provider", dict(provider="itad")),
        ("unregistered run", dict(run=uuid4())),
        ("unchanged per-turn cap", dict(remaining=120001)),
    ):
        check(label, lambda s, changes=changes: queue(s, **changes), reject=True)

    def full(s):
        permit(s)
        for stage in ("token", "validate", "games", "revoke"):
            call = f"igdb-{profile}-{stage}"
            command(s, "source_dispatch", call)
            command(s, "source_return", call, payload=OBSERVATION)
            command(s, "source_settle", call)
        assert queue(s, "finish")["outcome"] == "closed"
        h = uuid4()
        assert (
            queue(
                s,
                ticket=h,
                provider="itad",
                step="competition-history-0",
                remaining=102000,
            )["remaining_ms"]
            == 12000
        )
        s.execute(
            text("SELECT set_config('app.source_turn_id',:t,true)"), dict(t=str(h))
        )
        command(s, "source_dispatch", "history-0")
        command(s, "source_return", "history-0", payload=OBSERVATION)
        final = AutomaticCollectionRun.model_validate_json(
            json.dumps(command(s, "source_settle", "history-0"))
        )
        assert all(row.state == "settled" for row in final.collection_receipts)
        assert all(row.spent_usd_nano == 0 for row in final.collection_receipts)
        assert final.deadline_at == receipt.deadline_at
        assert final.automatic_budget == receipt.automatic_budget

    check("automatic profile and history settle without deadline renewal", full)

    def late(s):
        permit(s, provider="itad", step="competition-history-0", remaining=102000)
        command(s, "source_dispatch", "history-0")
        closed = command(s, "fail")
        assert closed["state"] == "uncertain"
        assert closed["collection_receipts"][-1]["spent_usd_nano"] is None
        command(s, "source_return", "history-0", payload=OBSERVATION)
        final = command(s, "source_settle", "history-0")
        assert final["state"] == "failed" and final["bundle_sha256"] is None
        assert final["closed_at"] == closed["closed_at"]
        assert final["collection_receipts"][-1]["spent_usd_nano"] == 0
        assert all(
            row["state"] == "released" for row in final["collection_receipts"][:-1]
        )

    check("automatic unknown source outcome retains bound late settlement", late)
    with transaction(runtime, proof) as s:
        permit(s)
    configure(False)
    check(
        "disabled uniform policy prevents new source turn",
        lambda s: queue(s, ticket=uuid4()),
        reject=True,
    )

    def revoked_after_turn(s):
        s.execute(
            text("SELECT set_config('app.source_turn_id',:t,true)"),
            dict(t=str(ticket)),
        )
        command(s, "source_dispatch", token)

    check(
        "policy disabled after queue grant prevents dispatch",
        revoked_after_turn,
        reject=True,
    )
    with transaction(runtime, proof) as s:
        assert queue(s, "finish")["outcome"] == "closed"
    return passed


def legacy(runtime, proof, execution, target):
    """The existing finite catalog path keeps its receipt shape and deadline."""
    plan = target.plan
    rows = [CollectionReceipt(call=call).model_dump(mode="json") for call in plan.calls]
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),true)"),
            dict(o=proof.owner, p=plan.model_plan.model_dump_json()),
        )
        assert c.scalar(
            text(
                "SELECT gmi.configure_competition_collection("
                ":o,CAST(:p AS jsonb),CAST(:r AS jsonb),true)"
            ),
            dict(o=proof.owner, p=plan.model_dump_json(), r=json.dumps(rows)),
        )
    parent = product(execution).model_copy(
        update=dict(attempt_id=uuid4(), execution_budget=None)
    )
    with transaction(runtime, proof) as s:
        insert_parent(s, parent)
    run = uuid4()
    with transaction(runtime, proof) as s:
        now = s.scalar(text("SELECT clock_timestamp()"))
        for stage in ("extraction", "synthesis"):
            parent = parent.dispatch(stage, now).settle(stage, 0, now)
        s.execute(
            text(
                "UPDATE gmi.daily_product_attempts SET state=CAST(:s AS jsonb),"
                "revision=revision+1 WHERE owner_user_id=:o AND attempt_id=:a"
            ),
            dict(s=parent.model_dump_json(), o=proof.owner, a=parent.attempt_id),
        )
        assert s.scalar(
            text("SELECT gmi.daily_product_operation(:o,:a,:h,'strategy',:r,true)"),
            dict(o=proof.owner, a=parent.attempt_id, h=parent.request_sha256, r=run),
        )
        repo = PostgresqlStrategyRepository(s, proof.owner, lambda: None)
        receipt = repo.register_collection(
            target.original_report_id,
            run,
            ProductExecutionContext(
                proof.owner, parent.attempt_id, parent.request_sha256
            ),
            original_sha256=target.original_sha256,
            binding=target.sha256,
            plan=plan,
            translation_required=False,
        )
        assert type(receipt) is CompetitionCollectionRun
        assert "automatic_budget" not in receipt.model_dump()
        assert (
            (receipt.deadline_at - receipt.created_at).total_seconds()
            == receipt.collection_seconds
            == 246
        )
        closed = repo.collection_command(
            receipt.report_id, run, "fail", binding=target.sha256, plan=plan
        )
        assert closed.state == "failed" and closed.deadline_at == receipt.deadline_at
    return (
        "legacy catalog registration retains its original receipt and 246-second bound"
    )
