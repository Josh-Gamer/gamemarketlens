"""B model ownership with real workers/cost transport and synthetic transactions."""

from __future__ import annotations

import asyncio
import hashlib
import json
import threading
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import completing_only
from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import (
    ProductModelExecutionRecorder,
)
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_contract import (
    StrategySynthesisContent,
)
from game_market_intel.research_reports.strategy_inputs import StrategyRequest
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.services.owned_competition_collection import CollectedCompetition
from game_market_intel.services.owned_competition_models import (
    CompletedCompetition,
    OwnedCompetitionModels,
)
from game_market_intel.services.owned_strategy import StrategyExecutionFailed

if TYPE_CHECKING:
    from test_owned_competition_collection import CollectionOwner
    from test_strategy_core import FakeResponses
    from test_strategy_provider import Ledger, Transport
else:
    from tests.unit.test_owned_competition_collection import CollectionOwner
    from tests.unit.test_strategy_core import FakeResponses
    from tests.unit.test_strategy_provider import Ledger, Transport


class Responses(FakeResponses):
    def parse(self, **kwargs: Any) -> SimpleNamespace:
        result = super().parse(**kwargs)
        if kwargs["text_format"] is StrategySynthesisContent:
            source = json.loads(kwargs["input"])
            rows = source["evidence"]
            value = result.output_parsed.model_dump(mode="json")
            for row in value["findings"]:
                row["subject_ids"] = ["subject-0"]
                row["supports"] = [rows[0]["evidence_id"]]
                row["counterevidence"] = []
            result.output_parsed = StrategySynthesisContent.model_validate_json(
                json.dumps(value)
            )
        return result


class RecordedTransport(Transport):
    def __init__(self, db: ModelOwner) -> None:
        super().__init__(db.ledger)
        self.db = db
        self.fake = Responses()

    def create(self, **request: Any) -> dict[str, Any]:
        assert not self.db.open
        self.db.transport_threads.append(threading.get_ident())
        self.db.on_create()
        raw = super().create(**request)
        raw["metadata"] = request["metadata"]
        return raw


class ModelOwner(CollectionOwner):
    """Not SQL acceptance: the candidate SQL has its own isolated verifier."""

    def __init__(self) -> None:
        super().__init__()
        self.recorder = Mock(spec=ProductModelExecutionRecorder)
        self.operation = replace(self.operation, execution=self.recorder)
        self.model: StrategyReceipt | None = None
        self.pending_model: StrategyReceipt | None = None
        self.saved_bytes: bytes | None = None
        self.pending_bytes: bytes | None = None
        self.queue = Mock()
        self.ledger = Ledger()
        self.model_executions = Mock()
        self.model_actions: list[tuple[str, bool, int]] = []
        self.transport_threads: list[int] = []
        self.on_create: Callable[[], None] = lambda: None
        self.transport = RecordedTransport(self)
        self.collected: CollectedCompetition | None = None
        self.last_model_action = ""
        self.fail_action: str | None = None
        self.reject_action: str | None = None

    async def prepare(self) -> None:
        self.collected = await super().execute()
        self.strategy.read_collection_bytes.side_effect = lambda *_: self.payload
        self.strategy.plan.return_value = self.current.plan.model_plan
        self.strategy.command.side_effect = self.model_command
        self.actions.clear()
        self.validations.clear()
        self.commits = self.rollbacks = 0

    def __enter__(self) -> ModelOwner:
        super().__enter__()
        self.pending_model, self.pending_bytes = self.model, self.saved_bytes
        return self

    def commit(self) -> None:
        super().commit()
        self.model, self.saved_bytes = self.pending_model, self.pending_bytes
        if self.last_model_action == self.fail_action:
            raise RuntimeError("Synthetic lost model commit acknowledgement.")

    def model_inputs(self) -> tuple[str, UUID, str, StrategyPlan, StrategyRequest]:
        return (
            self.current.report_id,
            self.current.run_id,
            self.current.binding_sha256,
            self.current.plan.model_plan,
            self.request,
        )

    def model_command(
        self,
        report: str,
        run: UUID,
        action: str,
        **kwargs: Any,
    ) -> StrategyReceipt | None:
        assert self.open
        expected_report, expected_run, binding, plan, request = self.model_inputs()
        assert (report, run) == (expected_report, expected_run)
        self.last_model_action = action
        self.model_actions.append((action, completing_only(), threading.get_ident()))
        if action == self.reject_action:
            raise ResearchCostUnavailable()
        if action == "inspect":
            return self.model
        assert kwargs["binding"] == binding
        assert kwargs["plan"] == plan
        if action == "reserve":
            assert kwargs["request"] == request and self.model is None
            self.pending_model = StrategyReceipt(
                run_id=run,
                owner_user_id=self.operation.owner,
                report_id=report,
                binding_sha256=binding,
                plan=plan,
                state="reserved",
                synthesis_state="reserved",
                review_state="reserved",
                synthesis_reserved=plan.cost.reserve("extraction"),
                review_reserved=plan.cost.reserve("synthesis"),
                synthesis_spent=None,
                review_spent=None,
                slot_released=False,
                created_at=self.clock,
                updated_at=self.clock,
                artifact_sha256=None,
            )
        else:
            assert self.model is not None
            value = self.model.model_dump(mode="json")
            stage = kwargs.get("stage")
            if action in {"dispatch", "settle"}:
                assert stage in {"synthesis", "review"}
                alias = "extraction" if stage == "synthesis" else "synthesis"
                if action == "dispatch":
                    assert value[stage + "_state"] == "reserved"
                    if stage == "review":
                        assert value["synthesis_state"] == "settled"
                    value.update(state="running")
                    value[stage + "_state"] = "dispatched"
                else:
                    assert value[stage + "_state"] == "dispatched"
                    value[stage + "_state"] = "settled"
                    value[stage + "_spent"] = kwargs["amount"]
                self.ledger.events.append(action + ":" + alias)
            elif action == "complete":
                self.pending_bytes = kwargs["payload"]
                value.update(
                    state="completed",
                    slot_released=True,
                    artifact_sha256=hashlib.sha256(kwargs["payload"]).hexdigest(),
                )
            elif action == "fail":
                for role in ("synthesis", "review"):
                    if value[role + "_state"] == "reserved":
                        value[role + "_state"] = "released"
                unknown = any(
                    value[role + "_state"] == "dispatched"
                    for role in ("synthesis", "review")
                )
                value.update(
                    state="uncertain" if unknown else "failed", slot_released=True
                )
            else:
                raise AssertionError(action)
            self.pending_model = StrategyReceipt.model_validate_json(json.dumps(value))
        return self.pending_model

    async def models(self) -> CompletedCompetition:
        assert self.collected is not None
        service = OwnedCompetitionModels(
            self.factory,
            BffWorkerExecutor(),
            self.queue,
            clock=lambda: self.clock,
        )
        with authorization_scope(self.proof), product_execution_scope(self.product):
            return await service.execute(
                self.current.report_id,
                self.operation,
                self.request,
                self.collected,
                client=cast(OpenAIClient, self.transport),
            )


def test_source_to_models_preserves_request_receipts_and_daily_accounting() -> None:
    async def run() -> None:
        db = ModelOwner()
        await db.prepare()
        source_calls = list(db.profiles.called)
        source_receipt = db.current
        result = await db.models()
        assert result.collection_receipt == source_receipt == db.current
        assert result.model_receipt == db.model
        assert db.saved_bytes is not None
        assert SavedCompetition.model_validate_json(db.saved_bytes) == result.saved
        assert (
            result.saved.artifact.analysis_id
            == "strategy-" + db.operation.operation_id.hex
        )
        assert len(result.saved.artifact.accepted) == 1
        assert len(db.transport.requests) == 2
        assert db.profiles.called == source_calls
        assert [r[0] for r in db.model_actions] == [
            "inspect",
            "reserve",
            "dispatch",
            "settle",
            "dispatch",
            "settle",
            "complete",
        ]
        assert db.ledger.events == [
            "dispatch:extraction",
            "create:extraction",
            "settle:extraction",
            "dispatch:synthesis",
            "create:synthesis",
            "settle:synthesis",
        ]
        assert db.model is not None
        assert db.model.synthesis_spent == db.model.review_spent == 440
        assert db.daily_products.settle_bound.call_count == 2
        assert db.model_executions.record.call_count == 2
        assert db.daily_products.claim_bound.call_count == 2
        assert db.recorder.registration_committed.call_count == 2
        assert db.recorder.observe.call_count == 2
        db.recorder.finish.assert_called_once()
        db.recorder.register.assert_not_called()
        db.daily_products.finish.assert_not_called()
        db.queue.cancel.assert_not_called()
        db.queue.acquire.assert_called_once()
        assert all(
            t != threading.get_ident()
            for t in [
                *db.validations,
                *db.transport_threads,
                *(r[2] for r in db.model_actions),
            ]
        )
        assert all(flag == (action == "settle") for action, flag, _ in db.model_actions)
        assert not db.open and db.commits == 6
        for request in db.transport.requests:
            assert request["metadata"]["gml_operation_id"] == str(
                db.operation.operation_id
            )
        for call in db.daily_products.operation.call_args_list:
            assert call.args[:3] == (db.product, "strategy", db.operation.operation_id)
        # A saved result cannot become a permit to execute again.
        with pytest.raises(ResearchCostUnavailable):
            await db.models()
        assert len(db.transport.requests) == 2

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault", ["receipt", "bytes", "absent", "original", "plan", "deadline", "session"]
)
def test_queue_exit_revalidates_before_any_model_reservation(fault: str) -> None:
    async def run() -> None:
        db = ModelOwner()
        await db.prepare()

        def queue(*args: object, **kwargs: object) -> None:
            assert not db.open
            if fault == "receipt":
                db.current = db.current.model_copy(
                    update={"updated_at": db.clock + timedelta(seconds=1)}
                )
            elif fault == "bytes":
                db.payload = b"{}"
            elif fault == "absent":
                db.payload = None
            elif fault == "original":
                db.originals[db.current.report_id] = b"{}"
            elif fault == "plan":
                db.strategy.plan.return_value = None
            elif fault == "deadline":
                db.clock = db.current.created_at + timedelta(
                    seconds=db.current.plan.deadline_seconds
                )
            else:
                db.clock = db.proof.admission_deadline

        db.queue.acquire.side_effect = queue
        with pytest.raises((ResearchCostUnavailable, ValueError)):
            await db.models()
        assert db.transport.requests == [] and db.model is None
        assert all(row[0] == "inspect" for row in db.model_actions)
        db.queue.cancel.assert_called_once()
        assert not db.open

    asyncio.run(run())


@pytest.mark.parametrize("action", ["reserve", "dispatch", "settle", "complete"])
def test_unknown_commit_never_retries_or_overwrites_the_result(action: str) -> None:
    async def run() -> None:
        db = ModelOwner()
        await db.prepare()
        db.fail_action = action
        with pytest.raises(ResearchCostUncertain):
            await db.models()
        assert "fail" not in [row[0] for row in db.model_actions]
        assert (
            len(db.transport.requests)
            == {"reserve": 0, "dispatch": 0, "settle": 1, "complete": 2}[action]
        )
        assert not db.open
        if action == "complete":
            assert db.model is not None and db.model.state == "completed"
        db.daily_products.finish.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("fault", ["transport", "usage", "incomplete"])
def test_provider_unknown_is_preserved_across_the_parse_facade(fault: str) -> None:
    async def run() -> None:
        db = ModelOwner()
        await db.prepare()
        db.transport.fault = fault
        with pytest.raises(ResearchCostUncertain):
            await db.models()
        assert len(db.transport.requests) == 1
        assert "fail" not in [row[0] for row in db.model_actions]
        assert db.saved_bytes is None
        db.recorder.finish.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("stage", ["extraction", "synthesis"])
@pytest.mark.parametrize("fault", ["schema", "numeric", "refusal", "empty"])
def test_known_invalid_output_finishes_execution_without_erasing_usage(
    stage: str,
    fault: str,
) -> None:
    async def run() -> None:
        db = ModelOwner()
        await db.prepare()
        db.transport.fault, db.transport.fault_stage = fault, stage
        with pytest.raises(StrategyExecutionFailed) as error:
            await db.models()
        assert db.model is not None and db.model.state == "failed"
        assert db.model.slot_released is True
        assert db.model.synthesis_state == "settled"
        assert db.model.synthesis_spent == 440
        assert db.model.review_state == (
            "released" if stage == "extraction" else "settled"
        )
        assert db.model.review_spent == (None if stage == "extraction" else 440)
        assert db.model_actions[-1][0:2] == ("fail", True)
        calls = 1 if stage == "extraction" else 2
        assert len(db.transport.requests) == calls
        assert db.daily_products.settle_bound.call_count == calls
        db.recorder.finish.assert_called_once()
        assert db.saved_bytes is None and not db.open
        assert str(error.value) == "Strategic research did not complete."
        response = _service_failure(error.value)
        assert response.status_code == 503
        assert "report_result_unavailable" in bytes(response.body).decode()
        uncertain = _service_failure(StrategyExecutionFailed(None))
        assert "research_attempt_uncertain" in bytes(uncertain.body).decode()

    asyncio.run(run())


@pytest.mark.parametrize("unknown", [False, True])
def test_repeated_cancel_drains_publication_and_preserves_unknown(
    unknown: bool,
) -> None:
    async def run() -> None:
        db = ModelOwner()
        await db.prepare()
        loop = asyncio.get_running_loop()
        entered, release = asyncio.Event(), threading.Event()

        def hold() -> None:
            if db.last_model_action == "complete":
                loop.call_soon_threadsafe(entered.set)
                assert release.wait(5)

        db.before_commit = hold
        if unknown:
            db.fail_action = "complete"
        task = asyncio.create_task(db.models())
        try:
            await asyncio.wait_for(entered.wait(), 5)
            for _ in range(2):
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done() and db.open
        finally:
            release.set()
        with pytest.raises(
            ResearchCostUncertain if unknown else asyncio.CancelledError
        ):
            await task
        assert db.model is not None and db.model.state == "completed"
        assert [r[0] for r in db.model_actions].count("complete") == 1
        assert "fail" not in [r[0] for r in db.model_actions]
        assert not db.open

    asyncio.run(run())


def test_cancel_during_transport_settles_known_usage_before_closing() -> None:
    async def run() -> None:
        db = ModelOwner()
        await db.prepare()
        loop = asyncio.get_running_loop()
        entered, release = asyncio.Event(), threading.Event()

        def hold() -> None:
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(5)

        db.on_create = hold
        task = asyncio.create_task(db.models())
        try:
            await asyncio.wait_for(entered.wait(), 5)
            task.cancel()
            await asyncio.sleep(0)
            assert not task.done() and not db.open
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert db.model is not None and db.model.state == "failed"
        assert db.model.synthesis_spent == 440 and db.model.review_state == "released"
        assert len(db.transport.requests) == 1
        assert db.model_actions[-1][0:2] == ("fail", True)
        assert not db.open and db.saved_bytes is None

    asyncio.run(run())


def test_known_failure_and_unknown_failure_closure_remain_distinct() -> None:
    async def run() -> None:
        for unknown in (False, True):
            db = ModelOwner()
            await db.prepare()
            db.reject_action = "dispatch"
            if unknown:
                db.fail_action = "fail"
            with pytest.raises(
                ResearchCostUncertain if unknown else StrategyExecutionFailed
            ):
                await db.models()
            assert db.model is not None and db.model.state == "failed"
            assert db.transport.requests == [] and not db.open
            assert db.model_actions[-1][0:2] == ("fail", True)

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault", ["operation", "policy", "recorder", "product", "binding"]
)
def test_wrong_identity_cannot_enter_queue_or_sql(fault: str) -> None:
    async def run() -> None:
        db = ModelOwner()
        await db.prepare()
        if fault == "operation":
            db.operation = replace(db.operation, operation_id=UUID(int=999))
        elif fault == "policy":
            db.operation = replace(
                db.operation,
                policy=db.operation.policy.model_copy(update={"input_rate": 5}),
            )
        elif fault == "recorder":
            db.operation = replace(db.operation, execution=Mock(spec=[]))
        elif fault == "product":
            db.operation = replace(
                db.operation, product=replace(db.product, attempt_id=UUID(int=999))
            )
        else:
            assert db.collected is not None
            db.collected = replace(
                db.collected,
                receipt=db.current.model_copy(update={"binding_sha256": "b" * 64}),
            )
        with pytest.raises(ResearchCostUnavailable):
            await db.models()
        db.queue.acquire.assert_not_called()
        assert db.model_actions == [] and db.transport.requests == []

    asyncio.run(run())
