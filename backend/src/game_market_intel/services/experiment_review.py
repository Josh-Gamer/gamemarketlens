"""Prepare anonymous synchronous review and reconcile one attributed reply.

This module cannot send, poll or retry. A prepared envelope is not permission
to dispatch. Only the executor can bind each operation to a live occupied slot.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Literal
from uuid import UUID

from game_market_intel.research_reports.automatic_model_recovery import (
    ResponseLookupInvalid,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import MODEL, encoded, wire
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    _BLIND_OUTPUT,
    charges,
)
from game_market_intel.research_reports.quality_pair.experiment_blind import Response
from game_market_intel.research_reports.quality_pair.experiment_freeze import Freeze
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
    LinkedResponse,
    validate,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    DispatchPanel,
    Receipt,
    Request,
    require_dispatch,
)
from game_market_intel.research_reports.strategy_agents import _prompt
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.paired_report_study import answer_text

PROMPT_SHA256 = "eefbf8424e7b4462e5e88a83d5d77d9c240d2314739cf4d45791d4242a23a706"
RELATIONS_SHA256 = "ca9712f10b294d5ab9297acbefd4c6083b9dec820c1dfe531c5861925c0b1e20"


def _payload(body: str, *, linked: bool = False) -> Row:
    prompt = _prompt("experiment_review")
    if sha256(prompt.encode()).hexdigest() != PROMPT_SHA256:
        raise ValueError("Review instructions changed.")
    if linked:
        extra = _prompt("experiment_relations")
        if sha256(extra.encode()).hexdigest() != RELATIONS_SHA256:
            raise ValueError("Relationship instructions changed.")
        prompt += "\n" + extra
    schema = LinkedResponse if linked else Response
    value = wire(prompt, body, schema, _BLIND_OUTPUT).wire
    return {**value, "background": False, "store": False}


def protocol(*, linked: bool = False) -> Hash:
    """Freeze schema, instructions, inference settings and price before execution."""
    if linked:
        return digest(
            ["private-relations-v2", _payload("", linked=True), charges()[-1]]
        )
    return digest(["private-review-v1", _payload(""), charges()[-1]])


def matches_protocol(value: Hash) -> bool:
    """Rebuild only the requested, pinned generation of the review envelope."""
    return value == protocol(linked=value == PROTOCOL)


@dataclass(frozen=True, repr=False)
class ReviewResult:
    remote: ModelExecutionObservation
    state: Literal["unknown", "invalid", "answered"]
    actual: int | None = None
    bill: str | None = None
    response: Response | None = None

    @property
    def key(self) -> Hash:
        return digest(
            [
                self.remote.model_dump(mode="json"),
                self.state,
                self.actual,
                self.bill,
                self.response.model_dump(mode="json") if self.response else None,
            ]
        )


@dataclass(frozen=True, repr=False)
class ReviewCall:
    ask: Request
    plan: Freeze
    binding: ModelRequestBinding
    cost: ResearchCostPolicy
    reserved: int
    expected: Hash

    def envelope(self) -> Row:
        packet = self.ask.packet
        value = _payload(packet.body, linked=self.ask.linked)
        b = self.binding
        if (
            self.ask.key != self.expected
            or self.plan.key != packet.assignment.display.freeze
            or self.plan.rules.review_protocol != protocol(linked=self.ask.linked)
            or b.stage != "synthesis"
            or b.request_sha256 != digest(value)
            or b.model != MODEL
            or self.cost.model != MODEL
            or self.cost.reserve("synthesis") != self.reserved
            or self.reserved != charges()[-1]
        ):
            raise ValueError("Changed review operation, protocol or risk.")
        value["metadata"] = {
            "gml_operation_id": str(b.operation_id),
            "gml_stage": b.stage,
            "gml_request_sha256": b.request_sha256,
        }
        self.cost.check_blind_request(value)
        return value

    def observe(self, raw: object) -> ReviewResult:
        """A malformed answer can still cost money. Never release an unknown."""
        self.envelope()
        obs = bound_observation(self.binding, raw)
        if obs is None or not isinstance(raw, dict):
            raise ValueError("Unattributed response. Keep the reservation.")
        actual = self.cost.usage_cost("synthesis", raw)
        if not obs.terminal or actual is None or actual > self.reserved:
            return ReviewResult(obs, "unknown")
        bill = encoded({k: raw[k] for k in ("model", "service_tier", "usage")})
        try:
            if (
                raw.get("store") is not False
                or raw.get("background") is not False
                or raw.get("previous_response_id") is not None
                or raw.get("conversation") is not None
                or raw.get("tools") != []
                or raw.get("tool_choice") != "none"
            ):
                raise ValueError("Review isolation unconfirmed.")
            schema = LinkedResponse if self.ask.linked else Response
            reply = schema.model_validate_json(encoded(answer_text(raw)))
            validate(self.ask.packet, reply, linked=self.ask.linked)
            self.ask.packet.seal(
                self.plan,
                reply,
                expected=self.ask.packet.key,
                context=self.context(obs),
            )
        except (
            ResponseLookupInvalid,
            ValueError,
            KeyError,
            TypeError,
            RecursionError,
            OverflowError,
        ):
            return ReviewResult(obs, "invalid", actual, bill)
        return ReviewResult(obs, "answered", actual, bill, reply)

    def context(self, obs: ModelExecutionObservation) -> Hash:
        # Do not include our own operation UUID. A repeated provider identifier
        # must collide even if two local dispatches have distinct bindings.
        return digest(["private-context-v1", obs.response_id])

    def receipt(
        self, raw: object, *, settled_result: Hash, accounting: Hash
    ) -> Receipt:
        """Reconstruct only after a matching, independently settled journal entry."""
        result = self.observe(raw)
        if (
            result.key != settled_result
            or result.state != "answered"
            or result.response is None
        ):
            raise ValueError("Cannot count a vote without a matching settlement.")
        return self.ask.record(
            self.plan,
            result.response,
            context=self.context(result.remote),
            accounting=accounting,
            expected=self.expected,
        )


def prepare(
    panel: DispatchPanel,
    history: tuple[Receipt, ...],
    *,
    at: datetime,
    pinned: Hash,
    request: Hash,
    nonce: Hash,
    operation: UUID,
    reserved: int,
    policy: ResearchCostPolicy,
) -> ReviewCall:
    """Rebuild from a pinned history, never from caller-provided message text."""
    progress = panel.advance(history, expected=pinned, at=at, nonce=nonce)
    ask = progress.next_vote
    if (
        ask is None
        or ask.key != request
        or not operation.int
        or type(reserved) is not int
    ):
        raise ValueError("No matching review slot.")
    return _checked_call(panel, ask, operation, reserved, policy)


def _checked_call(
    panel: DispatchPanel,
    ask: Request,
    operation: UUID,
    reserved: int,
    policy: ResearchCostPolicy,
) -> ReviewCall:
    """Only use after the panel's independent request reconstruction."""
    require_dispatch(panel, synthetic=policy.synthetic)
    request = ask.key
    if not operation.int or type(reserved) is not int:
        raise ValueError("Invalid review operation.")
    plan = next(
        case.plan for case in panel.cases if case.inputs.spec.sample == ask.sample
    )
    policy.check_execution()
    cost = ResearchCostPolicy.model_validate(
        {**policy.model_dump(), "synthesis_output": _BLIND_OUTPUT}
    )
    binding = ModelRequestBinding(
        operation_id=operation,
        stage="synthesis",
        model=MODEL,
        request_sha256=digest(_payload(ask.packet.body, linked=ask.linked)),
    )
    call = ReviewCall(ask, plan, binding, cost, reserved, request)
    call.envelope()
    return call
