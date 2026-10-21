"""Real bounded request/settlement construction with synthetic semantic responses."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import (
    StrategySynthesisContent,
)
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_provider import (
    StrategyCostClient,
    StrategyResultInvalid,
)
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftReview,
    DraftSynthesis,
)
from game_market_intel.storage.competition_snapshot import StoredCompetitionSnapshot
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload

if TYPE_CHECKING:
    from test_owned_competition_models import ModelOwner
    from test_strategy_core import NOW, FakeResponses, bundle
    from test_strategy_provider import OWNER, Ledger, Transport, plan
    from test_strategy_semantic_units import draft, word
else:
    from tests.unit.test_owned_competition_models import ModelOwner
    from tests.unit.test_strategy_core import NOW, FakeResponses, bundle
    from tests.unit.test_strategy_provider import OWNER, Ledger, Transport, plan
    from tests.unit.test_strategy_semantic_units import draft, word


class SemanticResponses(FakeResponses):
    def __init__(self, fault: str | None = None) -> None:
        super().__init__()
        self.fault = fault

    def parse(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        if kwargs["text_format"] is DraftSynthesis:
            source = json.loads(kwargs["input"])
            supplied = source["numeric_catalog"]["facts"]
            data = draft().model_dump()
            prices = [fact for fact in supplied if fact["meaning"] == "price"]
            selected = prices[:2] if len(prices) >= 2 else supplied[:2]
            assert len(selected) == len(data["findings"]) == 2
            for row, fact in zip(data["findings"], selected, strict=True):
                row["text"] = word(f"Observed snapshot: {fact['marker']}.")
                row["supports"] = (fact["evidence_id"],)
                row["subject_ids"] = (fact["subject_id"],)
            if self.fault in {"one_invalid", "all_invalid"}:
                data["findings"][0]["text"] = word("Unbound 999")
                if self.fault == "all_invalid":
                    data["findings"][1]["text"] = word("Unbound 888")
            if self.fault == "unknown_source":
                data["findings"][0]["supports"] = ("e-unknown",)
            if self.fault == "overlapping_roles":
                data["findings"][0]["counterevidence"] = data["findings"][0]["supports"]
            if self.fault == "missing_summary":
                data["executive_finding_ids"] = (
                    "finding-0",
                    "missing-feedback",
                    "finding-1",
                )
            return SimpleNamespace(output_parsed=DraftSynthesis.model_validate(data))
        assert kwargs["text_format"] is DraftReview
        source = json.loads(kwargs["input"])["draft"]
        decisions = [
            {
                "finding_id": row["finding_id"],
                "status": "limited",
                "reason": word(
                    "This source supports a snapshot, not daily availability."
                ),
                "checked_evidence_ids": [*row["supports"], *row["counterevidence"]],
            }
            for row in source["findings"]
        ]
        if self.fault == "empty_review":
            decisions[0]["reason"] = word("")
        if self.fault == "review_reject":
            decisions[0]["status"] = "reject"
        return SimpleNamespace(
            output_parsed=DraftReview.model_validate_json(
                json.dumps(
                    {
                        "decisions": decisions,
                        "limitations": word("Retained observations only."),
                    }
                )
            )
        )


def execute(
    content_fault: str | None = None, *, transport_fault: str | None = None
) -> tuple[StrategyCostClient, Transport, Ledger, StrategyPlan]:
    policy = StrategyPlan.model_validate(
        {**plan().model_dump(), "version": "strategic-plan-v3", "deadline_seconds": 270}
    )
    ledger = Ledger()
    transport = Transport(ledger, transport_fault)
    transport.fake = SemanticResponses(content_fault)
    client = StrategyCostClient(
        cast(OpenAIClient, transport),
        ledger,
        ResearchCostOperation(UUID(int=152), OWNER, policy.cost),
        policy,
        check=lambda: policy.require_current(OWNER, NOW),
    )
    return client, transport, ledger, policy


def generate(client: StrategyCostClient) -> SavedSemanticResearch:
    return generate_strategy(
        bundle(),
        client=client,
        model="synthetic-model",
        run_id=UUID(int=152),
        clock=lambda: NOW,
        check=lambda: None,
        semantic=True,
    )


def test_semantic_generation_uses_two_bound_calls_and_exact_saved_outputs() -> None:
    client, transport, ledger, policy = execute()
    saved = generate(client)
    assert not saved.artifact.partial
    assert len(saved.artifact.accepted) == 2
    assert SavedSemanticResearch.model_validate_json(saved.model_dump_json()) == saved
    assert ledger.events == [
        "dispatch:extraction",
        "create:extraction",
        "settle:extraction",
        "dispatch:synthesis",
        "create:synthesis",
        "settle:synthesis",
    ]
    assert ledger.spent == 880
    assert policy.reservation_usd_nano == plan().reservation_usd_nano
    assert [r["text"]["format"]["name"] for r in transport.requests] == [
        "DraftSynthesis",
        "DraftReview",
    ]
    support_schema = transport.requests[0]["text"]["format"]["schema"]["$defs"][
        "DraftFinding"
    ]["properties"]["supports"]
    assert support_schema["maxItems"] == 12
    assert "Distinct evidence IDs" in support_schema["description"]
    assert "none may also appear" in support_schema["description"]
    for request in transport.requests:
        assert request["store"] is True and request["tools"] == []
        assert request["tool_choice"] == "none"
        assert request["max_output_tokens"] == 512
        assert request["truncation"] == "disabled"
        assert "same order" not in request["instructions"]
        visible = json.loads(request["input"])
        assert visible["wording_protocol"] == "semantic-numeric-wording-v1"
        supplied = visible["numeric_catalog"]["facts"]
        expected = saved.artifact.synthesis.findings[0].text.numeric_facts.facts[0]
        actual = next(row for row in supplied if row["reference"] == expected.reference)
        assert actual == {
            **expected.model_dump(mode="json"),
            "reference": expected.reference,
            "marker": expected.marker,
        }
        assert actual["marker"] in (
            saved.artifact.synthesis.findings[0].text.proof.template.en
        )
    with pytest.raises(ResearchCostUnavailable):
        client.parse(
            model="synthetic-model",
            instructions="retry",
            input="retry",
            text_format=DraftSynthesis,
            store=False,
        )
    assert len(transport.requests) == 2


@pytest.mark.parametrize(
    "fault", ["one_invalid", "overlapping_roles", "empty_review", "review_reject"]
)
def test_local_failure_reaches_saved_partial_without_repair_call(fault: str) -> None:
    client, transport, ledger, _ = execute(fault)
    saved = generate(client)
    assert saved.artifact.partial
    assert [row.finding_id for row in saved.artifact.accepted] == ["finding-1"]
    assert saved.artifact.executive == saved.artifact.accepted
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880 and len(transport.requests) == 2
    if fault in {"one_invalid", "overlapping_roles"}:
        reviewed = json.loads(transport.requests[1]["input"])["draft"]
        assert [row["finding_id"] for row in reviewed["findings"]] == ["finding-1"]
        assert "Unbound 999" not in transport.requests[1]["input"]
    if fault == "overlapping_roles":
        excluded = saved.artifact.synthesis.excluded
        assert len(excluded) == 1
        assert excluded[0].unit_id == "finding-0"
        assert excluded[0].reason == "finding_content_invalid"


@pytest.mark.parametrize("fault", ["all_invalid", "unknown_source"])
def test_no_review_dispatch_when_draft_has_no_publishable_units_or_bad_identity(
    fault: str,
) -> None:
    client, transport, ledger, _ = execute(fault)
    with pytest.raises(ValueError, match="validated|permission"):
        generate(client)
    assert len(transport.requests) == 1
    assert ledger.spent == 440
    # This transport boundary does not own durable failure/release.
    assert ledger.states == {"extraction": "settled", "synthesis": "reserved"}


@pytest.mark.parametrize("stage", ["extraction", "synthesis"])
@pytest.mark.parametrize("fault", ["schema", "refusal", "empty", "usage", "transport"])
def test_transport_and_settlement_guards_remain_global(stage: str, fault: str) -> None:
    client, transport, ledger, _ = execute(transport_fault=fault)
    transport.fault_stage = stage
    with pytest.raises(ProviderExecutionError):
        generate(client)
    calls = 1 if stage == "extraction" else 2
    assert len(transport.requests) == calls
    uncertain = fault in {"usage", "transport"}
    assert ledger.spent == 440 * (calls - int(uncertain))
    assert ledger.states[stage] == ("dispatched" if uncertain else "settled")
    assert isinstance(
        client.failure, ResearchCostUncertain if uncertain else StrategyResultInvalid
    )


@pytest.mark.parametrize("new_plan", [True, False])
def test_exact_plan_version_owns_output_protocol_without_implicit_upgrade(
    new_plan: bool,
) -> None:
    client, transport, ledger, policy = execute()
    if not new_plan:
        policy = plan()
        client = StrategyCostClient(
            cast(OpenAIClient, transport),
            ledger,
            ResearchCostOperation(UUID(int=152), OWNER, policy.cost),
            policy,
            check=lambda: None,
        )
    with pytest.raises(ResearchCostUnavailable):
        client.parse(
            model="synthetic-model",
            instructions="wrong version",
            input="{}",
            text_format=StrategySynthesisContent if new_plan else DraftSynthesis,
            store=True,
        )
    assert not transport.requests and not ledger.events


@pytest.mark.parametrize("fault", [None, "one_invalid", "empty_review"])
def test_owned_collection_model_and_saved_read_keep_semantic_protocol(
    fault: str | None,
) -> None:
    async def run() -> None:
        owner = ModelOwner()
        plan_data = owner.current.plan.model_dump()
        plan_data["version"] = "strategic-competition-plan-v6"
        plan_data["model_plan"].update(
            version="strategic-plan-v3",
            deadline_seconds=270,
        )
        plan_data["deadline_seconds"] += 150
        policy = CompetitionPlan.model_validate(plan_data)
        owner.current = owner.current.model_copy(update={"plan": policy})
        owner.pending = owner.current
        await owner.prepare()
        owner.transport.fake = SemanticResponses(fault)
        completed = await owner.models()
        assert isinstance(completed.saved, SavedSemanticResearch)
        assert completed.saved.artifact.partial is (fault is not None)
        assert completed.model_receipt.plan == policy.model_plan
        assert completed.model_receipt.state == "completed"
        assert completed.model_receipt.slot_released
        assert completed.model_receipt.synthesis_spent == 440
        assert completed.model_receipt.review_spent == 440
        assert owner.saved_bytes is not None and owner.payload is not None
        snapshot = StoredCompetitionSnapshot(
            StoredStrategyPayload.capture(owner.saved_bytes),
            owner.payload,
            owner.current,
            owner.product,
        )
        assert snapshot.artifact.competition
        assert (
            snapshot.validate(
                owner.current.report_id,
                completed.model_receipt,
                now=NOW,
            )
            == completed.saved
        )
        assert len(owner.transport.requests) == 2
        # Readback dispatches nothing and cannot upgrade to the historical protocol.
        old = completed.model_receipt.model_copy(
            update={
                "plan": policy.model_plan.model_copy(
                    update={"version": "strategic-plan-v2"},
                )
            },
        )
        with pytest.raises(ResearchCostUnavailable):
            snapshot.validate(owner.current.report_id, old, now=NOW)
        assert len(owner.transport.requests) == 2

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault", [None, "one_invalid", "empty_review", "missing_summary"]
)
def test_partial_artifact_cannot_reach_complete_product_transaction(
    fault: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hashlib import sha256
    from unittest.mock import MagicMock

    from game_market_intel.research_reports.product_execution import (
        ProductExecutionContext,
    )
    from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
    from game_market_intel.research_reports.strategy_versions import original_bundle
    from game_market_intel.services.owned_product_completion import (
        OwnedProductCompletionService,
    )
    from game_market_intel.storage.persistence_errors import PersistenceConflictError

    client, _, _, policy = execute(fault)
    saved = generate(client)
    raw = saved.model_dump_json().encode()
    payload = StoredStrategyPayload.capture(raw)
    report = payload.reports[0]
    receipt = MagicMock(spec=StrategyReceipt)
    receipt.plan = policy
    receipt.state = "completed"
    receipt.run_id = UUID(int=152)
    receipt.report_id = report
    receipt.artifact_sha256 = sha256(raw).hexdigest()
    assert payload.validate(report, receipt) == saved

    # Unit test of the publication gate, not a database accounting acceptance.
    captured = MagicMock()
    captured.attempt.original.report_id = report
    captured.attempt.kind = "strategy"
    captured.attempt.stages = ()
    captured.attempt.result = object()
    captured.originals = {}
    subjects = original_bundle(saved).scope.subjects
    for subject in subjects:
        snapshot = MagicMock()
        detail = snapshot.validate.return_value
        detail.report.owner_user_id = OWNER
        detail.report.report_family = "synthetic-original"
        detail.json_sha256 = subject.original_sha256
        captured.originals[subject.original_report_id] = snapshot
    captured.attempt.original.content_sha256 = subjects[0].original_sha256
    captured.translation = None
    captured.strategy = (payload, receipt)
    captured.unchanged.return_value = True
    monkeypatch.setattr(OwnedProductCompletionService, "_capture", lambda *_: captured)
    factory = MagicMock()
    service = OwnedProductCompletionService(factory)
    context = ProductExecutionContext(OWNER, UUID(int=153), "b" * 64)
    if fault:
        with pytest.raises(PersistenceConflictError):
            service.finish(context, None)
        factory.assert_called_once_with(OWNER)
    else:
        assert service.finish(context, None) is captured.attempt
        assert factory.call_count == 2
    unit = factory.return_value.__enter__.return_value
    unit.daily_products.complete.assert_not_called()
    unit.commit.assert_not_called()
