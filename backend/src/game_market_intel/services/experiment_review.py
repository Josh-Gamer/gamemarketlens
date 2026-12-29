"""Prepare anonymous synchronous review and reconcile one attributed reply.

This module cannot send, poll or retry. A prepared envelope is not permission
to dispatch. Only the executor can bind each operation to a live occupied slot.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from json import JSONDecodeError
from typing import Literal
from uuid import UUID

from pydantic import ValidationError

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
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_blocks,
    experiment_panel_choice,
    experiment_panel_citation,
    experiment_panel_ordered,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import MODEL, encoded, wire
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    _BLIND_OUTPUT,
    charges,
)
from game_market_intel.research_reports.quality_pair.experiment_blind import Response
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    Failure,
    PanelRejection,
    PanelRule,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import Freeze
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
    COMBINED,
    ORDERED,
    CombinedResponse,
    expand,
    project,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
    LinkedResponse,
    validate,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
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


def combined_template() -> Row:
    """Bind the complete wire contract independently of the per-vote input."""
    prompt = _prompt("experiment_combined")
    value = wire(prompt, "", CombinedResponse, _BLIND_OUTPUT).wire
    value.update(background=False, store=False)
    if digest(["private-combined-v3", value, charges()[-1]]) != COMBINED:
        raise ValueError("Changed combined ballot contract.")
    return value


def matches_protocol(value: Hash, *, synthetic: bool = False) -> bool:
    """Verify the wire only. The signed roster and deployment gate execution."""
    if type(synthetic) is not bool:
        return False
    if value == CHOICE:
        return bool(experiment_panel_choice.template())
    if value == CITATION:
        return bool(experiment_panel_citation.template())
    if value == ORDERED:
        return bool(experiment_panel_ordered.template())
    if value == COMBINED:
        return bool(combined_template())
    return value == protocol(linked=value == PROTOCOL)


def _request_payload(ask: Request) -> Row:
    if ask.review_protocol == CHOICE:
        if ask.blocks:
            return experiment_panel_blocks.payload(ask.packet.body)
        return experiment_panel_choice.payload(ask.packet.body, inline=ask.inline)
    if ask.review_protocol == CITATION:
        return experiment_panel_citation.payload(ask.packet.body)
    if ask.review_protocol == ORDERED:
        return experiment_panel_ordered.payload(ask.packet.body)
    if ask.review_protocol == COMBINED:
        return {**combined_template(), "input": project(ask.packet.body)}
    return _payload(ask.packet.body, linked=ask.linked)


@dataclass(frozen=True, repr=False)
class ReviewResult:
    remote: ModelExecutionObservation
    state: Literal["unknown", "invalid", "answered"]
    actual: int | None = None
    bill: str | None = None
    response: Response | None = None
    failure: Failure | None = None
    seal_key: Hash | None = None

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
        value = _request_payload(self.ask)
        b = self.binding
        if (
            self.ask.key != self.expected
            or self.plan.key != packet.assignment.display.freeze
            or self.plan.rules.review_protocol != self.ask.review_protocol
            or not matches_protocol(
                self.ask.review_protocol, synthetic=self.cost.synthetic
            )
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
        if obs.status != "completed":
            return ReviewResult(
                obs, "invalid", actual, bill, failure=Failure(code="provider_terminal")
            )
        rule: PanelRule = "panel_isolation"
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
            rule = "panel_message"
            answer = answer_text(raw)
            rule = "panel_schema"
            reply: Response
            if self.ask.review_protocol == CHOICE:
                codec = (
                    experiment_panel_blocks
                    if self.ask.blocks
                    else experiment_panel_choice
                )
                reply = codec.decode(self.ask.packet.body, answer)
            elif self.ask.review_protocol == CITATION:
                reply = experiment_panel_citation.decode(self.ask.packet.body, answer)
            elif self.ask.review_protocol == ORDERED:
                reply = experiment_panel_ordered.decode(self.ask.packet.body, answer)
            elif self.ask.review_protocol == COMBINED:
                reply = expand(self.ask.packet.body, answer)
            else:
                schema = LinkedResponse if self.ask.linked else Response
                reply = schema.model_validate_json(encoded(answer))
            rule = "panel_binding"
            if self.ask.review_protocol == CHOICE:
                validate(self.ask.packet, reply, linked=True, detailed=True)
            else:
                validate(self.ask.packet, reply, linked=self.ask.linked)
            rule = "panel_seal"
            seal_key = self.ask.packet.seal(
                self.plan,
                reply,
                expected=self.ask.packet.key,
                context=self.context(obs),
            ).key
        except PanelRejection as exc:
            rule = exc.rule
        except (JSONDecodeError, ResponseLookupInvalid):
            rule = "panel_json" if rule == "panel_message" else "panel_exception"
        except ValidationError:
            # A typed response model rejected the supplied structure.
            pass
        except (
            LookupError,
            AttributeError,
            TypeError,
            OverflowError,
            RuntimeError,
            ValueError,
        ) as failure:
            if isinstance(failure, ValueError) and (
                self.ask.review_protocol != CHOICE
                or rule in ("panel_isolation", "panel_message")
            ):
                pass
            elif self.ask.review_protocol not in (ORDERED, CITATION, CHOICE):
                rule = "panel_exception"
            elif rule == "panel_schema":
                rule = "panel_decode_exception"
            elif rule == "panel_binding":
                rule = "panel_validate_exception"
            elif rule == "panel_seal":
                rule = "panel_seal_exception"
            else:
                rule = "panel_exception"
        else:
            return ReviewResult(obs, "answered", actual, bill, reply, seal_key=seal_key)
        return ReviewResult(obs, "invalid", actual, bill, failure=Failure(code=rule))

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
    call, _ = _checked_envelope(panel, ask, operation, reserved, policy)
    return call


def _checked_envelope(
    panel: DispatchPanel,
    ask: Request,
    operation: UUID,
    reserved: int,
    policy: ResearchCostPolicy,
) -> tuple[ReviewCall, Row]:
    """Return the exact envelope checked against the independent blueprint."""
    require_dispatch(panel, synthetic=policy.synthetic)
    call = _blueprint(panel, ask, operation, reserved, policy)
    return call, call.envelope()


def _blueprint(
    panel: DispatchPanel,
    ask: Request,
    operation: UUID,
    reserved: int,
    policy: ResearchCostPolicy,
) -> ReviewCall:
    """Pure construction shared with read-only sizing, never a dispatch permit."""
    request = ask.key
    if ask.inline is not (
        isinstance(panel, CitedPanel) and panel.inline
    ) or ask.blocks is not (isinstance(panel, CitedPanel) and panel.blocks):
        raise ValueError("Different ballot representation.")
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
        request_sha256=digest(_request_payload(ask)),
    )
    return ReviewCall(ask, plan, binding, cost, reserved, request)
