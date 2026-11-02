"""Post-C owner reads sealed results; source failures never trigger recollection.

These are service/custody unit checks, not production SQL or final product proof.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Literal, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from game_market_intel.product_job_checkpoint import (
    CommercialTargetPhaseReference,
    CompletedProductPhase,
    ProductJobCheckpoint,
    ProductPhaseClock,
    ProductPhaseReference,
)
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_execution import (
    ProductModelExecutionRecorder,
)
from game_market_intel.services import automatic_strategy_news as reader
from game_market_intel.services import automatic_strategy_phase as phase_reader
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_saved_news import Fixture, fixture
    from test_saved_news_projection import absence_case
    from test_strategy_news_bundle import base_for, capture
else:
    from tests.unit.test_saved_news import Fixture, fixture
    from tests.unit.test_saved_news_projection import absence_case
    from tests.unit.test_strategy_news_bundle import base_for, capture


def checkpoint_for(case: Fixture) -> tuple[ProductJobCheckpoint, ProductJobQuote]:
    plan = case.evidence.execution
    quote = ProductJobQuote.automatic(plan)
    inventory = ProductJobPhaseInventory.automatic(plan)
    root = case.value.original
    rows = []
    kind: str
    start = plan.created_at
    for item in inventory.phases:
        if item.phase == "strategy":
            break
        if item.phase in {"commercial_target", "commercial_comparisons"}:
            end, kind, digest = start, item.phase, "c" * 64
        elif item.phase == "research":
            end, kind, digest = root.bound_at, "original", root.content_sha256
        elif item.phase == "competition_collection":
            end, kind, digest = case.value.binding.created_at, "collection", "b" * 64
        else:
            assert item.phase == "news"
            end = case.value.completed_at
            kind = (
                "news_absence" if case.value.outcome.kind == "no_evidence" else "news"
            )
            digest = case.value.sha256
        rows.append(
            CompletedProductPhase(
                phase=item.phase,
                started_at=start,
                deadline_at=start + timedelta(seconds=item.seconds),
                completed_at=end,
                reference=CommercialTargetPhaseReference(
                    kind="commercial_target",
                    content_sha256=digest,
                    operation_id=UUID(int=76),
                )
                if item.phase == "commercial_target"
                else ProductPhaseReference(
                    kind=cast(Any, kind),
                    report_id=root.report_id,
                    content_sha256=digest,
                    operation_id=UUID(int=77),
                ),
            )
        )
        start = end
    return (
        ProductJobCheckpoint(
            version="product-job-checkpoint-v2"
            if plan.version == "automatic-research-plan-v6"
            else "product-job-checkpoint-v1",
            owner_user_id=plan.owner_user_id,
            request_id=plan.attempt_id,
            request_sha256=plan.request_sha256,
            quote_sha256=quote.sha256,
            plan_sha256=plan.sha256,
            execution_started_at=plan.created_at,
            execution_deadline=plan.deadline_at,
            inventory=inventory,
            completed=tuple(rows),
            current=ProductPhaseClock(
                phase="strategy",
                started_at=start,
                deadline_at=start
                + timedelta(seconds=inventory.phases[len(rows)].seconds),
            ),
        ),
        quote,
    )


class CapturedOwner:
    def __init__(self, case: Fixture, monkeypatch: pytest.MonkeyPatch) -> None:
        self.case = case
        self.plan = case.evidence.execution
        self.context = case.value.context
        self.checkpoint, self.quote = checkpoint_for(case)
        self.now = case.value.completed_at
        self.snapshot = capture(case)
        self.base = base_for(case)
        proof = object()
        self.worker: Any = SimpleNamespace(product=self.context, authorization=proof)
        self.operation = ResearchCostOperation(
            UUID(int=79),
            self.context.owner_user_id,
            self.plan.model_plan.cost,
            authorization=cast(Any, proof),
            execution=MagicMock(spec=ProductModelExecutionRecorder),
            product=self.context,
        )
        self.work = MagicMock()
        self.open = False
        self.factory = MagicMock(return_value=self.work)
        self.work.__enter__.side_effect = self.enter
        self.work.__exit__.side_effect = self.exit
        self.work.strategy.read_automatic_plan_bytes.return_value = (
            self.plan.model_dump_json().encode()
        )
        self.work.daily_products.read.return_value = case.evidence.after
        self.work.strategy.capture_strategy_phase_clock.return_value = (
            self.checkpoint.model_dump_json().encode(),
            self.now,
        )
        self.work.news_outcomes.read.side_effect = self.read_saved
        original = self.work.automatic_reports.read_active_snapshot.return_value
        original.validate.side_effect = self.validate_original
        for module in (reader, phase_reader):
            monkeypatch.setattr(
                module, "current_product_job_execution", lambda *_: self.worker
            )

    def enter(self) -> Any:
        assert not self.open
        self.open = True
        return self.work

    def exit(self, *_: Any) -> bool:
        self.open = False
        return False

    def read_saved(self, context: Any, report: str, run: UUID) -> Any:
        assert self.open
        assert (context, report, run) == (
            self.context,
            self.case.value.original.report_id,
            UUID(int=77),
        )
        return self.snapshot

    def validate_original(self) -> Any:
        assert not self.open
        return SimpleNamespace(report_json_bytes=self.case.canonical)

    def run(self) -> Any:
        return reader.read_news_strategy(
            cast(Any, self.factory),
            self.operation,
            self.plan,
            self.base,
            self.quote,
            collection_binding_sha256=self.case.value.binding.collection_binding_sha256,
            clock=lambda: self.now,
            check=lambda: None,
        )


@pytest.mark.parametrize(
    ("kind", "source_failure"),
    [
        ("reviewed", False),
        ("reviewed", True),
        ("empty", False),
        ("empty", True),
        ("identity", False),
    ],
)
def test_saved_source_loss_and_reopening_keep_base_without_recollection(
    kind: Literal["reviewed", "empty", "identity"],
    source_failure: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = CapturedOwner(fixture(kind, source_failure=source_failure), monkeypatch)
    before = owner.snapshot, owner.checkpoint, owner.case.evidence.after
    first, reopened = owner.run(), owner.run()
    assert first == reopened and first.base == owner.base
    assert first.news == owner.case.value
    assert first.evidence[: len(owner.base.evidence)] == owner.base.evidence
    assert (owner.snapshot, owner.checkpoint, owner.case.evidence.after) == before
    assert owner.work.news_outcomes.read.call_count == 2
    assert owner.work.daily_products.lock_execution.call_count == 4
    assert owner.work.rollback.call_count == 4
    owner.work.commit.assert_not_called()
    owner.work.strategy.command.assert_not_called()
    assert not owner.open


@pytest.mark.parametrize("reason", ["news_timeout", "source_wait_expired"])
def test_all_news_waits_exhausted_leave_strategy_available(
    reason: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    case = fixture("empty", source_failure=True)
    rows = []
    for row in case.value.collection:
        if reason == "news_timeout":
            assert row.observation is not None
            row = row.model_copy(
                update={
                    "observation": row.observation.model_copy(
                        update={"status_code": 504, "body_complete": False}
                    ),
                    "outcome": None,
                }
            )
            rows.append(row.fail("news_timeout", row.updated_at))
        else:
            row = row.model_copy(
                update={
                    "state": "reserved",
                    "observation": None,
                    "spent_usd_nano": None,
                    "outcome": None,
                }
            )
            rows.append(row.release("source_wait_expired", row.updated_at))
    owner = CapturedOwner(absence_case(case, tuple(rows), ()), monkeypatch)
    value = owner.run()
    assert value.base == owner.base
    assert value.news.outcome.kind == "no_evidence"
    assert all(
        row.outcome is not None
        and row.outcome.kind != "projection"
        and row.outcome.reason == reason
        for row in value.news.collection
    )
    assert all(
        row.state == "no_evidence"
        for row in owner.case.evidence.after.stages
        if row.stage in {"news_research", "news_review"}
    )
    owner.work.commit.assert_not_called()
    owner.work.strategy.command.assert_not_called()


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "changed_plan",
        "changed_checkpoint",
        "changed_attempt",
        "hash",
        "kind",
        "owner",
        "binding",
        "root",
        "worker",
        "expired",
        "unknown_fee",
    ],
)
def test_invalid_custody_or_protection_is_not_ordinary_source_absence(
    fault: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = CapturedOwner(fixture(source_failure=True), monkeypatch)
    if fault == "missing":
        owner.work.news_outcomes.read.side_effect = ResearchCostUnavailable()
    elif fault == "changed_plan":
        owner.work.strategy.read_automatic_plan_bytes.side_effect = [
            owner.plan.model_dump_json().encode(),
            b"{}",
        ]
    elif fault == "changed_checkpoint":
        owner.work.strategy.capture_strategy_phase_clock.side_effect = [
            (owner.checkpoint.model_dump_json().encode(), owner.now),
            (b"{}", owner.now),
        ]
    elif fault == "changed_attempt":
        changed = owner.case.evidence.after.dispatch("strategic_synthesis", owner.now)
        owner.snapshot = replace(owner.snapshot, attempt=changed)
    elif fault == "hash":
        owner.snapshot = replace(
            owner.snapshot,
            seal=owner.snapshot.seal.model_copy(update={"outcome_sha256": "f" * 64}),
        )
    elif fault == "kind":
        last = owner.checkpoint.completed[-1]
        ref = last.reference.model_copy(update={"kind": "news_absence"})
        owner.checkpoint = owner.checkpoint.model_copy(
            update={
                "completed": (
                    *owner.checkpoint.completed[:-1],
                    last.model_copy(update={"reference": ref}),
                )
            }
        )
        owner.work.strategy.capture_strategy_phase_clock.return_value = (
            owner.checkpoint.model_dump_json().encode(),
            owner.now,
        )
    elif fault == "owner":
        owner.snapshot = replace(owner.snapshot, owner=UUID(int=99))
    elif fault == "binding":
        owner.plan = owner.plan.model_copy(update={"request_sha256": "f" * 64})
    elif fault == "root":
        original = owner.work.automatic_reports.read_active_snapshot.return_value
        original.validate.side_effect = lambda: SimpleNamespace(report_json_bytes=b"{}")
    elif fault == "worker":
        owner.worker = None
    elif fault == "expired":
        assert owner.checkpoint.current is not None
        owner.now = owner.checkpoint.current.deadline_at
    else:
        owner.work.daily_products.lock_execution.side_effect = ResearchCostUnavailable()
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        owner.run()
    owner.work.commit.assert_not_called()
    owner.work.strategy.command.assert_not_called()
    assert not owner.open
