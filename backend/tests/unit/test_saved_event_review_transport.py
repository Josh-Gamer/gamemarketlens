"""Only one review POST may run. A failed decision does not erase metered usage."""

from __future__ import annotations

import copy
import hashlib
import json
import time
from typing import TYPE_CHECKING, Any, cast
from uuid import uuid4

import pytest

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.research_reports.news_agents import review_news_draft
from game_market_intel.research_reports.news_review import NewsEventArtifact
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.saved_event_review_input import (
    SavedEventReviewGrant,
)
from game_market_intel.research_reports.saved_event_review_provider import (
    SavedEventReviewClient,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_event_payload_metering import setup
    from test_news_provider import Recorder
else:
    from tests.unit.test_event_payload_metering import setup
    from tests.unit.test_news_provider import Recorder


class ReviewAdmission:
    def __init__(self, grant: SavedEventReviewGrant) -> None:
        self.grant = grant
        self.request: ModelRequestBinding | None = None
        self.settlements: dict[
            str, tuple[ModelExecutionObservation, int, str | None]
        ] = {}

    def dispatch_product(
        self, operation: ResearchCostOperation, binding: ModelRequestBinding
    ) -> None:
        assert (
            binding.stage == "synthesis"
            and binding.operation_id == self.grant.operation_id
        )
        assert binding.request_sha256 == self.grant.expected_request_sha256
        if self.request is not None:
            raise ResearchCostUnavailable()
        self.request = binding

    def dispatch(self, *args: object) -> None:
        raise AssertionError("Cannot run an unbound model stage")

    def settle(self, *args: object) -> None:
        raise AssertionError("A bound usage receipt is required")

    def settle_review(
        self,
        operation: ResearchCostOperation,
        receipt: ModelExecutionObservation,
        billing: dict[str, object],
        output_sha256: str | None,
        amount: int,
    ) -> None:
        assert (
            receipt.binding == self.request
            and operation.policy.usage_cost("synthesis", billing) == amount
        )
        value = (receipt, amount, output_sha256)
        assert self.settlements.setdefault(receipt.response_id, value) == value


@pytest.mark.parametrize("case_name", ["reviewed", "duplicate_decision", "truncated"])
def test_only_one_billable_review_and_retrieve_same_receipt(
    monkeypatch: pytest.MonkeyPatch, case_name: str
) -> None:
    sample = setup(monkeypatch, expanded=True, semantic_output=16_384)
    original = sample.run()
    prior = sample.client.binding
    archived = sample.transport.raw[0]
    raw = copy.deepcopy(sample.transport.raw[1])
    raw["id"] = "resp_single_continuation"
    message = raw["output"][0]
    if case_name == "duplicate_decision":
        review = json.loads(message["content"][0]["text"])
        review["decisions"][-1] = review["decisions"][0]
        message["content"][0]["text"] = json.dumps(review)
    elif case_name == "truncated":
        raw.update(
            status="incomplete", incomplete_details={"reason": "max_output_tokens"}
        )
        message["status"] = "incomplete"
        message["content"][0]["text"] = '{"decisions":['
    grant = SavedEventReviewGrant(
        operation_id=uuid4(),
        owner_user_id=prior.owner_user_id,
        report_id="report-1234567890ab",
        original_sha256=hashlib.sha256(sample.sample.value.to_bytes()).hexdigest(),
        source_request_id=prior.attempt_id,
        prior_binding_sha256=prior.sha256,
        draft_response_id=archived["id"],
        draft_request_sha256=archived["metadata"]["gml_request_sha256"],
        expected_request_sha256=raw["metadata"]["gml_request_sha256"],
        review_manifest_sha256=original.roles[1].input_sha256,
        review_text_sha256=hashlib.sha256(
            sample.transport.requests[1]["input"].encode()
        ).hexdigest(),
        candidate_count=20,
    )
    ledger = ReviewAdmission(grant)
    calls: list[str] = []

    class Transport:
        @property
        def responses(self) -> Transport:
            return self

        def create(self, **params: Any) -> dict[str, Any]:
            assert (
                not calls
                and ledger.request is not None
                and params["max_output_tokens"] == 16_384
            )
            calls.append("create")
            raw["metadata"] = params["metadata"]
            return raw

    sdk = cast(OpenAIClient, Transport())
    operation = ResearchCostOperation(
        grant.operation_id,
        prior.owner_user_id,
        prior.cost,
        execution=Recorder(),
        product=ProductExecutionContext(
            prior.owner_user_id, grant.operation_id, grant.review_manifest_sha256
        ),
    )

    def run(
        retrieved: tuple[ModelRequestBinding, dict[str, Any]] | None = None,
    ) -> NewsEventArtifact:
        client = SavedEventReviewClient(
            sdk,
            ledger,
            operation,
            prior,
            grant,
            check=lambda: None,
            deadline=time.monotonic() + 250,
            retrieved=retrieved,
        )
        return review_news_draft(
            original.records,
            original.draft,
            owner_user_id=original.owner_user_id,
            product_request_id=original.product_request_id,
            synthetic=True,
            analysis_id=grant.operation_id,
            client=client,
            model=prior.cost.model,
            clock=lambda: original.generated_at,
            check=lambda: None,
            review_limit=prior.cost.request_bytes,
            subjects=prior.subjects,
            researcher=original.roles[0],
            expected_manifest_sha256=grant.review_manifest_sha256,
        )

    if case_name == "reviewed":
        result = run()
        assert result.review == original.review and len(result.review.decisions) == 20
        assert ledger.request is not None and run((ledger.request, raw)) == result
        assert ledger.settlements[raw["id"]][2] == fingerprint(
            result.review.model_dump(mode="json")
        )
    else:
        with pytest.raises(
            (ProviderExecutionError, ValueError, ResearchCostUnavailable)
        ):
            run()
    assert ledger.request is not None
    receipt, fee, _ = ledger.settlements[raw["id"]]
    assert (
        receipt.response_id == raw["id"]
        and receipt.binding.operation_id != prior.operation_id
    )
    assert fee == prior.cost.usage_cost("synthesis", raw) and fee > 0
    with pytest.raises((ProviderExecutionError, ValueError, ResearchCostUnavailable)):
        run()
    assert calls == ["create"] and len(ledger.settlements) == 1
