"""Bind one observed response to a committed journal dispatch.

The transport owns the raw object only for the duration of this call.
No send, poll, retry, accounting mutation or public projection occurs here.
A verified response ID may be bound even when no charge can be settled.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from json import JSONDecodeError
from typing import Literal

from pydantic import ValidationError

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.automatic_model_recovery import (
    ResponseLookupInvalid,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    bound_observation,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import Packet
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    Candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    Failure,
    ReviewRejection,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Reply,
    Request,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Proposal,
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
        history, nonce = _recover(journal, panel)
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
            # The blind adapter deliberately does not return individual issues.
            panel_failure = Failure(
                code="panel_unclassified"
                if remote.status == "completed"
                else "provider_terminal"
            )
            return Observation(
                action,
                remote,
                "invalid",
                actual,
                Reply(remote=remote, bill=bill, value=None, failure=panel_failure),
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
    value, failure = _validate(p, raw)
    return Observation(
        action,
        remote,
        "invalid" if failure else "answered",
        actual,
        Reply(remote=remote, bill=bill, value=value, failure=failure),
    )


def _validate(p: Proposal, raw: Row) -> tuple[Row | None, Failure | None]:
    """Same parser on first receipt and recheck. Never persist an exception."""
    parser = p.parser
    if parser is None or isinstance(parser, Candidate) != (p.slot >= 8):
        raise ValueError("Missing stage-specific parser.")
    packet = parser if isinstance(parser, Packet) else parser.packet
    if Request.research(packet, p.operation, p.slot) != p.request:
        raise ValueError("Parser does not match the original request.")
    if raw["status"] != "completed":
        return None, Failure(code="provider_terminal")
    try:
        value = answer_text(raw)
    except (JSONDecodeError, ResponseLookupInvalid):
        return None, Failure(code="strict_json")
    except ValueError:
        return None, Failure(code="structured_message")
    except (TypeError, KeyError, RecursionError, OverflowError):
        return None, Failure(code="reader_exception")
    try:
        if isinstance(parser, Candidate):
            parser.decode(value)
        else:
            parser.validate(value)
    except ReviewRejection as rejected:
        return None, Failure(code=rejected.rule)
    except ValidationError:
        return None, Failure(code="schema")
    except (ResponseLookupInvalid, ValueError):
        return None, Failure(code="unclassified")
    except (TypeError, KeyError, RecursionError, OverflowError):
        return None, Failure(code="parser_exception")
    return value, None


@dataclass(frozen=True)
class Recheck:
    """Append-only evidence about an invalid research settlement, never a vote."""

    key: str
    original: Failure | None
    current: Failure | None
    result: Literal["rejected", "parsed_unapplied"]
    spent: int


def recheck_key(
    journal: Journal, original_build: str, review_build: str, until: datetime
) -> str:
    """Pin an independent readback, both versions and the permitted interval."""
    require_utc(until)
    if not journal.steps or not journal.ticket.lane:
        raise ValueError("No research settlement.")
    for version in (original_build, review_build):
        if len(version) != 40 or not set(version) <= set("0123456789abcdef"):
            raise ValueError("Missing build.")
    return digest(
        [
            "research-recheck-v1",
            original_build,
            review_build,
            until.isoformat(),
            journal.ticket.model_dump(mode="json"),
            journal.head,
            journal.position,
            [str(op) for op in journal.prefix],
            journal.review_protocol,
            journal.steps[-1].ledger.model_dump(mode="json"),
        ]
    )


def recheck(
    journal: Journal,
    proposal: Proposal,
    raw: object,
    policy: ResearchCostPolicy,
    *,
    original_build: str,
    review_build: str,
    until: datetime,
    current: Callable[[], tuple[str, datetime]],
) -> Recheck:
    """Reinspect one authorized, in-memory response after independent readback.

    The custodian supplies the verified journal and reconstructed proposal.
    Its independent guard must check account, rights, expiry, custody, builds
    and revocation before acquisition and return the current scope pin and UTC
    time here. No retrieval, retry, ledger operation or reusable text is given.
    """
    key = recheck_key(journal, original_build, review_build, until)

    def validate() -> datetime:
        pin, at = current()
        require_utc(at)
        if key != pin or at >= until:
            raise PermissionError("Recheck unavailable.")
        return at

    start = validate()
    step = journal.steps[-1]
    record, req, reply = step.ledger, step.request, step.reply
    if (
        not 1 <= proposal.slot <= 23
        or proposal.position != journal.position
        or record.state != "invalid"
        or record.consumed is None
        or req is None
        or reply is None
        or reply.value is not None
        or step.completed is None
        or step.completed > start
        or step.sent is None
        or not isinstance(raw, dict)
        or compare(journal, proposal, policy)
        != Action("failed", journal.head, proposal)
    ):
        raise ValueError("No settled research rejection.")
    binding = req.binding(record.operation, record.slot)
    reply.check(record, binding)
    remote = bound_observation(binding, raw, response_id=reply.remote.response_id)
    cost = req.cost(policy, record.operation, record.slot)
    if (
        remote != reply.remote
        or req.model_dump_json().encode() != step.prepared.content
        or sha256(reply.model_dump_json().encode()).hexdigest() != record.evidence
        or record.reconcile(policy) != (0, record.consumed)
        or cost.usage_cost(binding.stage, raw) != record.consumed
    ):
        raise ValueError("Unmatched response or settlement.")
    _, failure = _validate(proposal, raw)
    if validate() < start:
        raise PermissionError("Untrusted recheck time.")
    return Recheck(
        key,
        reply.failure,
        failure,
        "rejected" if failure else "parsed_unapplied",
        record.consumed,
    )
