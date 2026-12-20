"""Bind one observed response to a committed journal dispatch.

The transport owns the raw object only for the duration of this call.
No send, poll, retry, accounting mutation or public projection occurs here.
A verified response ID may be bound even when no charge can be settled.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

from game_market_intel.research_reports.automatic_model_recovery import (
    ResponseLookupInvalid,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    bound_observation,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import Packet
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    Candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Reply,
    Request,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    compare,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    DispatchPanel,
)
from game_market_intel.services.experiment_panel import _recover
from game_market_intel.services.experiment_review import prepare
from game_market_intel.services.paired_report_study import answer_text


@dataclass(frozen=True, repr=False)
class Observation:
    action: Action
    remote: ModelExecutionObservation
    state: Literal["pending", "unknown", "invalid", "answered"]
    actual: int | None = None
    document: Reply | None = None

    @property
    def binding(self) -> Row:
        return {
            "response_id": self.remote.response_id,
            "request": self.action.proposal.checksum,
        }

    def proof(self, final: str | None = None) -> Row:
        """Only terminal answers already held by the original worker are eligible."""
        p = self.action.proposal
        reply = self.document
        if (
            self.state not in ("invalid", "answered")
            or self.actual is None
            or reply is None
            or reply.remote != self.remote
            or not self.remote.terminal
            or p.operation != self.remote.binding.operation_id
            or p.checksum is None
        ):
            raise ValueError("Missing terminal contact.")
        return {
            "sample": str(p.sample),
            "slot": p.slot,
            "position": p.position,
            "pin": p.proof,
            "request": p.checksum,
            "response": sha256(self.remote.response_id.encode()).hexdigest(),
            "status": self.remote.status,
            "reply": self.remote.response_sha256,
            "settlement": None
            if final is None
            else {
                "head": final,
                "state": self.state,
                "evidence": sha256(reply.model_dump_json().encode()).hexdigest(),
                "amount": self.actual,
            },
        }

    def settlement(self, journal: Journal | Match) -> tuple[Row, bytes]:
        """Require a fresh independent read of the committed response binding."""
        if isinstance(journal, Match):
            journal.verify(self, None)
        else:
            row = journal.steps[-1].ledger
            if (
                self.action.head != journal.head
                or row.operation != self.remote.binding.operation_id
                or row.request != self.action.proposal.checksum
                or row.response != sha256(self.remote.response_id.encode()).hexdigest()
                or journal.steps[-1].state != "bound"
            ):
                raise ValueError("Missing confirmed binding or terminal bill.")
        reply = self.document
        if (
            self.state not in ("invalid", "answered")
            or reply is None
            or self.actual is None
            or reply.remote != self.remote
        ):
            raise ValueError("Missing confirmed binding or terminal bill.")
        content = reply.model_dump_json().encode()
        if len(content) > 4194304:
            raise ValueError("Observation exceeds restricted storage.")
        return (
            {
                **self.binding,
                "state": self.state,
                "bill": reply.bill,
                "evidence": sha256(content).hexdigest(),
            },
            content,
        )


@dataclass(frozen=True, repr=False)
class Match:
    """Exact affirmative receipt from a separate authenticated transaction."""

    head: str
    proof: Row

    def verify(self, observation: Observation, final: str | None) -> None:
        if self.head != observation.action.head or self.proof != observation.proof(
            final
        ):
            raise ValueError("Contact proof differs.")


def inspect(
    journal: Journal,
    action: Action,
    raw: object,
    policy: ResearchCostPolicy,
    *,
    panel: DispatchPanel | None = None,
) -> Observation:
    """The action must come from the exact replay of the submitted request."""
    p = action.proposal
    req = p.request
    if (
        action.kind not in ("unknown", "bound")
        or req is None
        or p.position != journal.position
        or action.head != journal.head
        or (p.slot > 23) != (panel is not None)
        or compare(journal, p, policy) != action
    ):
        raise ValueError("No outstanding committed dispatch.")
    row = journal.steps[-1].ledger
    binding = req.binding(p.operation, p.slot)
    remote = bound_observation(binding, raw)
    if (
        remote is None
        or not isinstance(raw, dict)
        or (
            row.response is not None
            and sha256(remote.response_id.encode()).hexdigest() != row.response
        )
    ):
        raise ValueError("Unattributed observation. Keep the hold.")
    if not remote.terminal:
        return Observation(action, remote, "pending" if panel is None else "unknown")
    cost = req.cost(policy, p.operation, p.slot)
    actual = cost.usage_cost(binding.stage, raw)
    if actual is None or actual > charges()[p.slot - 1]:
        return Observation(action, remote, "unknown")
    bill = {k: raw[k] for k in ("model", "service_tier", "usage")}
    if panel is not None:
        history, nonce = _recover(journal)
        call = prepare(
            panel,
            history,
            at=panel.opened,
            pinned=journal.ticket.binding,
            request=p.proof,
            nonce=nonce,
            operation=p.operation,
            reserved=charges()[p.slot - 1],
            policy=policy,
        )
        if (
            Request(nonce=nonce, envelope=call.envelope()) != req
            or call.ask.sample != p.sample
            or call.ask.ordinal + 23 != p.slot
        ):
            raise ValueError("Different private review.")
        result = call.observe(raw)
        if result.actual != actual or result.remote != remote:
            raise ValueError("Inconsistent reviewer bill.")
        if result.response is None:
            return Observation(
                action,
                remote,
                "invalid",
                actual,
                Reply(remote=remote, bill=bill, value=None),
            )
        seal = call.ask.packet.seal(
            call.plan,
            result.response,
            expected=call.ask.packet.key,
            context=call.context(remote),
        )
        return Observation(
            action,
            remote,
            "answered",
            actual,
            Reply(
                remote=remote,
                bill=bill,
                value=result.response.model_dump(mode="json"),
                review_seal=seal.key,
            ),
        )
    parser = p.parser
    if parser is None or isinstance(parser, Candidate) != (p.slot >= 8):
        raise ValueError("Missing stage-specific parser.")
    packet = parser if isinstance(parser, Packet) else parser.packet
    if Request.research(packet, p.operation, p.slot) != req:
        raise ValueError("Parser does not match the original request.")
    try:
        value = answer_text(raw)
        if isinstance(parser, Candidate):
            parser.decode(value)
        else:
            parser.validate(value)
    except (
        ResponseLookupInvalid,
        ValueError,
        TypeError,
        KeyError,
        RecursionError,
        OverflowError,
    ):
        return Observation(
            action,
            remote,
            "invalid",
            actual,
            Reply(remote=remote, bill=bill, value=None),
        )
    return Observation(
        action, remote, "answered", actual, Reply(remote=remote, bill=bill, value=value)
    )
