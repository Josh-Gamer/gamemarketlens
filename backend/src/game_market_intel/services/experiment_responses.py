"""Responses API envelopes and receipts for the closed candidate.

This module has no client, retry loop, route, grant issuer or commit authority.
Only a server holding the independent dispatch receipt may submit a packet.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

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
from game_market_intel.research_reports.quality_pair.core import MODEL, encoded
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    Candidate,
    candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    Lease,
    Operation,
    Run,
)
from game_market_intel.research_reports.quality_pair.experiment_stream import Stream
from game_market_intel.services.paired_report_study import answer_text


@dataclass(frozen=True, repr=False)
class Observation:
    remote: ModelExecutionObservation
    state: Literal["pending", "usage_unknown", "invalid", "answered"]
    actual: int | None = None
    bill_json: str | None = None
    body: str | None = None

    def key(self, op: Operation) -> str:
        if self.remote.binding.operation_id != op.operation_id:
            raise ValueError("Unrelated operation.")
        return digest(
            [
                op.key,
                self.remote.model_dump(mode="json"),
                self.state,
                self.actual,
                self.bill_json,
                self.body,
            ]
        )


@dataclass(frozen=True, repr=False)
class Invocation:
    op: Operation
    task: Candidate
    binding: ModelRequestBinding
    cost: ResearchCostPolicy

    def envelope(self) -> Row:
        if self.task.packet.fingerprint != self.binding.request_sha256:
            raise ValueError("Modified request.")
        meta = dict(
            gml_operation_id=str(self.binding.operation_id),
            gml_stage=self.binding.stage,
            gml_request_sha256=self.binding.request_sha256,
        )
        value = {**self.task.packet.wire, "metadata": meta}
        self.cost.check_request("synthesis", value)
        return value

    def observe(
        self, raw: object, *, previous: Observation | None = None
    ) -> Observation:
        """Attribute money even when output is unusable. Unknown stays held."""
        self.envelope()
        if previous and (
            previous.remote.binding != self.binding or previous.state != "pending"
        ):
            raise ValueError("Cannot replace a terminal or unrelated observation.")
        obs = bound_observation(
            self.binding,
            raw,
            response_id=previous.remote.response_id if previous else None,
        )
        if not obs or not isinstance(raw, dict):
            raise ValueError("Unattributed observation. Keep the hold.")
        if not obs.terminal:
            return Observation(obs, "pending")
        amount = self.cost.usage_cost("synthesis", raw)
        if amount is None or amount > self.op.slot.node.reserve:
            return Observation(obs, "usage_unknown")
        bill = encoded({k: raw[k] for k in ("model", "service_tier", "usage")})
        try:
            body = self.task.decode(answer_text(raw))
        except (
            ResponseLookupInvalid,
            ValueError,
            KeyError,
            TypeError,
            RecursionError,
            OverflowError,
        ):
            # JSON null fails closed even for a language with no editable fields.
            return Observation(obs, "invalid", amount, bill, "null")
        return Observation(obs, "answered", amount, bill, body)


def dispatched(
    stream: Stream, run: Run, lease: Lease, at: datetime, policy: ResearchCostPolicy
) -> Invocation:
    """Consume an independently read dispatch. Never use a request as a grant."""
    lease.check(run.grant, at)
    if run.spec != stream.inputs.spec or not run.pending:
        raise ValueError("No active dispatch.")
    held = run.history[-1]
    if (
        held.state != "unknown"
        or held.worker != lease.worker
        or held.fence != lease.fence
        or held.at > at
        or len(run.history) != len(stream.steps) + 1
    ):
        raise ValueError("Dispatch is not bound to this worker.")
    for receipt, step in zip(run.history[:-1], stream.steps, strict=True):
        if step is None:
            if receipt.decision != "skipped":
                raise ValueError("Unobserved reply.")
        elif (
            receipt.operation.input_sha256,
            receipt.output_sha256,
            receipt.decision,
        ) != (step.input_sha256, step.output_sha256, step.decision):
            raise ValueError("Unexpected observed prefix.")
    task = candidate(stream)
    op = held.operation
    if op.input_sha256 != task.request.pin or op.slot != task.request.slot:
        raise ValueError("Foreign dispatch.")
    cost = ResearchCostPolicy.model_validate(
        {**policy.model_dump(), "synthesis_output": op.slot.node.output_cap}
    )
    cost.check_execution()
    if cost.model != MODEL or cost.reserve("synthesis") != held.held:
        raise ValueError("Cost policy differs.")
    binding = ModelRequestBinding(
        operation_id=op.operation_id,
        stage="synthesis",
        model=MODEL,
        request_sha256=task.packet.fingerprint,
    )
    invocation = Invocation(op, task, binding, cost)
    invocation.envelope()
    return invocation
