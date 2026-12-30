"""Position-zero review quotes and synthetic replay against the ballot ceiling.

No transport, writes or execution permits. Even a hypothetical over-limit
trace is auditable. A quote never creates a reservation or an event.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid5

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import (
    LEGACY_REVIEW_V_BYTES,
    MAX_REVIEW_V_BYTES,
    ResearchCostPolicy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    TOTAL_LIMIT,
    UNIT,
)
from game_market_intel.research_reports.quality_pair.experiment_review_budget import (
    ReviewBudget,
    ReviewHistory,
    _scopes,
)
from game_market_intel.research_reports.quality_pair.experiment_review_wire import _read
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_review_audit import ReviewRun, witness_scope

_VERSION = "synthetic-review-checks-v1"
_FORMAT = {
    "D0": "SourceDiscoveryExample",
    "D1": "ScopedCheckExample",
    "V": "IssueReviewExample",
}


class Check(Frozen):
    unit: int = Field(strict=True, ge=1, le=11)
    role: Literal["D0", "D1", "V"]
    purpose: Literal["separate", "zh.first", "zh.second"]
    context: Hash
    body: Hash

    def operation(self, ticket: Ticket) -> UUID:
        return self._operation(ticket.ticket)

    def _operation(self, namespace: UUID) -> UUID:
        return uuid5(namespace, f"{_VERSION}/{self.unit}/{self.role}")

    def scopes(self) -> tuple[str, ...]:
        # A unit identifies the game, language and round, never a ballot slot.
        keys = tuple(k for k in _scopes(self.unit * 3 + 1) if k != "zh.first")
        if self.purpose == "separate":
            return keys
        if self.unit != 1:
            raise ValueError("Wrong same-purpose unit.")
        return (*keys, self.purpose)


class CheckLimits(Frozen):
    """Explicit SDK plan. Unversioned v3 records retain their original bytes."""

    version: Literal["v3", "v4"] = Field(
        default="v3", exclude_if=lambda value: value == "v3"
    )

    d0: int = Field(default=262_144, strict=True, gt=0, le=262_144)
    d1: int = Field(default=262_144, strict=True, gt=0, le=262_144)
    v: int = Field(default=MAX_REVIEW_V_BYTES, strict=True, gt=0, le=MAX_REVIEW_V_BYTES)

    def limit(self, check: Check) -> int:
        if check.role == "D0":
            return self.d0
        if check.role == "D1":
            return self.d1
        if self.version == "v3" and check.purpose != "separate":
            return min(self.v, 262_144)
        return self.v


@dataclass(frozen=True, slots=True)
class ReviewQuote:
    sdk_bytes: int
    maximum_nano: int
    scopes: tuple[str, ...]


def quote_projection(
    *,
    namespace: UUID,
    check: Check,
    wire: bytes,
    policy: ResearchCostPolicy,
    sdk_limits: CheckLimits,
) -> ReviewQuote:
    """Price one already inspected v4 projection, including its purpose.

    The meter owns the frozen source/role mapping. The namespace is derived
    for measurement only. Alternative purposes are mutually exclusive.
    """
    if (
        type(namespace) is not UUID
        or namespace.version != 5
        or type(check) is not Check
        or type(sdk_limits) is not CheckLimits
        or type(policy) is not ResearchCostPolicy
        or type(wire) is not bytes
    ):
        raise ValueError("Invalid review projection.")
    check = Check.model_validate_json(check.model_dump_json())
    limits = CheckLimits.model_validate_json(sdk_limits.model_dump_json())
    expected = calibrated_cost_policy().model_copy(update={"synthesis_output": 32_768})
    if (
        limits.version != "v4"
        or policy != expected
        or not 0 < len(wire) <= limits.limit(check)
        or sha256(wire).hexdigest() != check.body
        or check.context
        != digest(["size-11586", str(namespace), check.unit, check.role])
    ):
        raise ValueError("Changed review projection.")
    scopes = check.scopes()
    # As in _wire, only a pinned V projection may exceed the base policy.
    if check.role == "V" and limits.v > expected.request_bytes:
        expected = ResearchCostPolicy.model_validate(
            {**expected.model_dump(), "request_bytes": limits.v}
        )
    payload = _read(wire.decode("utf-8"))
    maximum = expected.quote_review_projection(payload, wire)
    packet = _read(payload["input"])
    fields = {"language", "subject", "focal", "sources"}
    if check.role != "D0":
        fields.update(("rubric", "reports", "tasks", "check", "alternative"))
    if (
        maximum != UNIT
        or payload["metadata"]["gml_operation_id"] != str(check._operation(namespace))
        or payload["text"]["format"]["name"] != _FORMAT[check.role]
        or packet.keys() != fields
        or packet["language"] != tuple(LOCALE)[check.unit % 3]
        or packet["focal"] != digest([check.context, "subject", "subject-0"])[:8]
    ):
        raise ValueError("Wrong review projection binding.")
    return ReviewQuote(len(wire), maximum, scopes)


class Event(Frozen):
    operation: UUID
    kind: Literal["reserve", "dispatch", "settle"]
    at: datetime
    body: Hash
    posting: Posting | None = None
    response: Hash | None = None
    bill: Row | None = None

    def advance(self, previous: Hash) -> Hash:
        return digest([_VERSION, previous, self.model_dump(mode="json")])


def plan_pin(
    ticket: Ticket,
    history: Hash,
    registration: Hash,
    checks: tuple[Check, ...],
    *,
    v_limit: int | None = None,
    sdk_limits: CheckLimits | None = None,
) -> Hash:
    # Preserve existing registrations and operation IDs for reconciliation.
    original = digest(
        [
            _VERSION,
            blind_wire.SDK_VERSION,
            ticket.model_dump(mode="json", exclude={"stopped"}),
            history,
            registration,
            [check.model_dump(mode="json") for check in checks],
        ]
    )
    if sdk_limits is not None:
        if v_limit is not None or type(sdk_limits) is not CheckLimits:
            raise ValueError("Invalid SDK limits.")
        limits = CheckLimits.model_validate_json(sdk_limits.model_dump_json())
        domain = f"synthetic-check-sdk-{limits.version}"
        return digest([domain, original, limits.model_dump(mode="json")])
    if v_limit is None:
        return original
    if (
        type(v_limit) is not int
        or not 0 < v_limit <= LEGACY_REVIEW_V_BYTES
        or not any(c.role == "V" and c.purpose == "separate" for c in checks)
    ):
        raise ValueError("Invalid V byte limit.")
    return digest(["synthetic-v-sdk-v2", original, v_limit])


@dataclass(frozen=True, slots=True)
class Projection:
    # Prefix exposure is included in the full quote, not added to it.
    worst: dict[str, tuple[int, int]]
    over: tuple[str, ...]
    seconds: int
    settled: int
    spent_nano: int
    held_nano: int
    state: Literal["pending", "reserved", "unknown", "complete", "reconciled"]


class LateReceipt(Frozen):
    """Separate custody pin over the dispatch prefix and verified synthetic bill."""

    reason: Literal["stopped", "revoked", "expired"]
    received: datetime
    pin: Hash

    def verify(
        self, ticket: Ticket, head: Hash, event: Event, dispatched: datetime
    ) -> None:
        require_utc(self.received)
        end = min(ticket.deadline, ticket.stopped or ticket.deadline)
        # The bill may predate closure even when the posting follows a restart.
        if (
            (self.reason == "expired") != (end == ticket.deadline)
            or not dispatched < end <= event.at
            or not dispatched <= self.received <= event.at
            or self.pin
            != digest(
                [
                    "late-check-bill-v1",
                    ticket.model_dump(mode="json"),
                    head,
                    self.reason,
                    self.received.isoformat(),
                    str(event.operation),
                    event.body,
                    event.response,
                    event.bill,
                ]
            )
        ):
            raise ValueError("Unverified late check bill.")


def _wire(
    ticket: Ticket,
    check: Check,
    wire: bytes,
    policy: ResearchCostPolicy,
    *,
    v_limit: int | None = None,
    sdk_limits: CheckLimits | None = None,
) -> None:
    review_v = False
    if sdk_limits is not None:
        limit = sdk_limits.limit(check)
        if len(wire) > limit:
            raise ValueError("Changed check request.")
        # Apply the pinned V ceiling to the calibrated size check only.
        # Purpose still determines fee scopes, including both zh rows.
        if check.role == "V" and policy.request_bytes == 262_144 and limit > 262_144:
            policy = ResearchCostPolicy.model_validate(
                {**policy.model_dump(), "request_bytes": limit}
            )
    elif v_limit is not None and check.role == "V" and check.purpose == "separate":
        review_v = True
        # Only audit_checks constructs this calibrated policy. The new plan
        # explicitly pins its own ceiling, including any tighter local cap.
        if policy.request_bytes != 262_144 or not 0 < v_limit <= LEGACY_REVIEW_V_BYTES:
            raise ValueError("Invalid V byte limit.")
        if len(wire) > v_limit:
            raise ValueError("Changed check request.")
        policy = ResearchCostPolicy.model_validate(
            {**policy.model_dump(), "request_bytes": LEGACY_REVIEW_V_BYTES}
        )
    if (
        not 0 < len(wire) <= policy.request_bytes
        or sha256(wire).hexdigest() != check.body
    ):
        raise ValueError("Changed check request.")
    payload = _read(wire.decode("utf-8"))
    policy.check_blind_request(
        payload, review_v=review_v, review_sdk=sdk_limits is not None
    )
    blind_wire.require_body(blind_wire.request_body(payload), wire)
    if (
        payload["metadata"]["gml_operation_id"] != str(check.operation(ticket))
        or payload["text"]["format"]["name"] != _FORMAT[check.role]
        or _read(payload["input"]).get("language") != tuple(LOCALE)[check.unit % 3]
    ):
        raise ValueError("Wrong check binding.")


def audit_checks(
    *,
    synthetic: bool = False,
    v_limit: int | None = None,
    sdk_limits: CheckLimits | None = None,
    ticket: Ticket,
    history: ReviewHistory,
    registration: Hash,
    checks: tuple[Check, ...],
    wires: tuple[bytes, ...],
    expected: Hash,
    events: tuple[Event, ...],
    witness: Hash,
    late: LateReceipt | None = None,
) -> Projection:
    """Require independently frozen purposes, context, full requests and latest head."""
    if synthetic is not True:
        raise PermissionError("Synthetic checks only.")
    require_utc(ticket.opens)
    require_utc(ticket.deadline)
    if ticket.stopped is not None:
        require_utc(ticket.stopped)
    checks = tuple(Check.model_validate_json(c.model_dump_json()) for c in checks)
    if (
        ticket.lane != 0
        or not ticket.ticket.int
        or ticket.ticket in history.operations
        or not ticket.opens < ticket.deadline
        or (ticket.deadline - ticket.opens).total_seconds() > 10_800
        or (ticket.stopped is not None and ticket.stopped < ticket.opens)
        or len(checks) > 33
        or len(wires) != len(checks)
        or len({v.context for v in checks}) != len(checks)
        or any(v.context == "0" * 64 for v in checks)
        or len({v.body for v in checks}) != len(checks)
        or plan_pin(
            ticket,
            history.commitment,
            registration,
            checks,
            v_limit=v_limit,
            sdk_limits=sdk_limits,
        )
        != expected
    ):
        raise ValueError("Unregistered check plan.")
    base = ReviewBudget.worst_case(history=history, expected_history=history.commitment)
    worst = base.totals
    policy = ResearchCostPolicy.model_validate(
        {
            **calibrated_cost_policy(synthetic=True).model_dump(),
            "synthesis_output": 32768,
        }
    )
    policy.check_execution()
    if base.over or policy.synthetic is not True or policy.reserve("synthesis") != UNIT:
        raise ValueError("Changed check pricing.")
    seen = set(history.operations)
    ballots = {uuid5(ticket.ticket, f"blind-v1/{p}") for p in range(1, 37)}
    if not ballots.isdisjoint(seen):
        raise ValueError("Reused historical operation.")
    seen.update(ballots)
    roles: set[tuple[int, str]] = set()
    for check, wire in zip(checks, wires, strict=True):
        unit, role = check.unit, check.role
        op = check.operation(ticket)
        if (
            op in seen
            or (role == "V" and (unit, "D1") not in roles)
            or (role == "D0" and (unit, "D1") in roles)
        ):
            raise ValueError("Invalid check order or reuse.")
        _wire(ticket, check, wire, policy, v_limit=v_limit, sdk_limits=sdk_limits)
        roles.add((unit, role))
        seen.add(op)
        for scope in check.scopes():
            count, amount = worst[scope]
            worst[scope] = count + 1, amount + UNIT

    # The existing worst case exhausts EVERY scope, including the same-purpose rows.
    over = [
        k for k, (n, v) in base.totals.items() if worst[k][0] > n or worst[k][1] > v
    ]
    if worst["batch"][1] > TOTAL_LIMIT:
        over.append("hard")
    seconds = 7045 + 180 * len(checks)
    if seconds > (ticket.deadline - ticket.opens).total_seconds():
        over.append("time")
    if late is not None:
        if not events or type(late) is not LateReceipt:
            raise ValueError("Missing late check settlement.")
        late = LateReceipt.model_validate_json(late.model_dump_json())
    settled, spent, held, phase = _replay(
        ticket, checks, events, expected, witness, policy, late
    )
    state: Literal["pending", "reserved", "unknown", "complete", "reconciled"]
    if late is not None:
        state = "reconciled"
    elif settled == len(checks):
        state = "complete"
    elif phase == 0:
        state = "pending"
    elif phase == 1:
        state = "reserved"
    else:
        state = "unknown"
    return Projection(worst, tuple(over), seconds, settled, spent, held, state)


def _replay(
    ticket: Ticket,
    checks: tuple[Check, ...],
    events: tuple[Event, ...],
    head: Hash,
    witness: Hash,
    policy: ResearchCostPolicy,
    late: LateReceipt | None,
) -> tuple[int, int, int, int]:
    responses: set[str] = set()
    stamp = ticket.opens
    end = min(ticket.deadline, ticket.stopped or ticket.deadline)
    day = stamp.date()
    index = phase = held = spent = 0
    for n, raw in enumerate(events, 1):
        event = Event.model_validate_json(raw.model_dump_json())
        require_utc(event.at)
        # Only the final, already dispatched operation can reconcile after closure.
        tail = late is not None and n == len(events)
        if (
            index >= len(checks)
            or event.kind != ("reserve", "dispatch", "settle")[phase]
            or event.at < stamp
            or (event.at >= end) != tail
            or (tail and phase != 2)
        ):
            raise ValueError("Unexpected check transition.")
        if late is not None and tail:
            late.verify(ticket, head, event, dispatched=stamp)
        check = checks[index]
        if event.operation != check.operation(ticket) or event.body != check.body:
            raise ValueError("Different check operation.")
        if phase != 2 and (event.response is not None or event.bill is not None):
            raise ValueError("Premature check receipt.")
        if phase == 1:
            if event.posting is not None or event.at.date() != day:
                raise ValueError("Invalid check dispatch.")
        elif event.posting is None:
            raise ValueError("Missing check posting.")
        elif phase == 0:
            day = event.at.date()
            event.posting.check(day, "reserve", UNIT, 0)
            held = UNIT
        else:
            fee = policy.usage_cost("synthesis", event.bill)
            if (
                not event.response
                or event.response == "0" * 64
                or event.response in responses
                or event.bill is None
                or event.bill.keys() != {"model", "service_tier", "usage"}
                or fee is None
                or not 0 <= fee <= UNIT
            ):
                raise ValueError("Unconfirmed check settlement.")
            event.posting.check(day, "settle", -UNIT, fee)
            responses.add(event.response)
            spent += fee
            held = 0
            index += 1
        head = event.advance(head)
        stamp, phase = event.at, (phase + 1) % 3
    if head != witness:
        raise ValueError("Different check prefix.")
    return index, spent, held, phase


def audit_run(
    run: ReviewRun,
    *,
    registration: Hash,
    checks: tuple[Check, ...],
    wires: tuple[bytes, ...],
    expected: Hash,
    events: tuple[Event, ...],
    witness: Hash,
    late: LateReceipt | None = None,
    synthetic: bool = False,
    v_limit: int | None = None,
    sdk_limits: CheckLimits | None = None,
) -> Projection:
    """Pair the separate cost projection with the original synthetic journal."""
    if synthetic is not True:
        raise PermissionError("Synthetic checks only.")
    run._load(calibrated_cost_policy(synthetic=True), registration)
    identities = set(run.registration.contexts) | run.inherited.identities
    if (
        run.registration.witness != witness_scope(run.ticket)
        or run.ticket.binding != run.panel.key
        or len(run.registration.contexts) != 33
        or len(run.inherited.identities) != 9
        or len(identities) != 42
        or "0" * 64 in identities
        or identities.intersection(c.context for c in checks)
    ):
        raise ValueError("Missing witness or shared context.")
    responses = {r.response for r in run.records if r.response}
    if any(
        row.operation != uuid5(run.ticket.ticket, f"blind-v1/{n}")
        for n, row in enumerate(run.records, 1)
    ) or any(e.response in responses for e in events if e.response):
        raise ValueError("Different ballot or reused response.")
    return audit_checks(
        synthetic=True,
        v_limit=v_limit,
        sdk_limits=sdk_limits,
        ticket=run.ticket,
        history=run.history,
        registration=registration,
        checks=checks,
        wires=wires,
        expected=expected,
        events=events,
        witness=witness,
        late=late,
    )
