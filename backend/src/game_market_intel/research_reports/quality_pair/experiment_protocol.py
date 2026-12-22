"""Fixed-input experiment declarations and replay of authoritative receipts.

The declarations are data. They carry no grants, model names, SQL, prompts,
source locations, prices or selectable operations. A snapshot can validate
lineage but cannot reserve, dispatch, charge, issue a lease or publish.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal, Self
from uuid import UUID, uuid5

from pydantic import Field, model_validator

from game_market_intel.daily_product_usage import require_utc

from ..model_recovery import canonical_sha256 as digest
from ..quality_review_manifest import POSTREVIEW_POLICY
from ..report_language import ReportLanguage
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .editions import LOCALE
from .graph import Node


class Spec(Frozen):
    protocol: Literal["fixed-input-v1"]
    workflow: Literal["claim-editions-v1"]
    executor: Literal["restricted-replay-v1", "restricted-execution-v1"]
    study: UUID
    sample: UUID
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    original_sha256: Hash
    evidence_sha256: Hash
    graph_sha256: Hash
    # Extraction, report synthesis, strategic reasoning. Reused, never repurchased.
    upstream: tuple[Hash, Hash, Hash]
    # English, simplified and traditional Chinese, in LOCALE order.
    baseline: tuple[Hash, Hash, Hash]

    @model_validator(mode="after")
    def distinct(self) -> Self:
        pins = (
            self.original_sha256,
            self.evidence_sha256,
            self.graph_sha256,
            *self.upstream,
            *self.baseline,
        )
        if (
            not self.study.int
            or not self.sample.int
            or self.study == self.sample
            or len(set(pins)) != len(pins)
        ):
            raise ValueError("Experiment needs distinct artifact identities.")
        return self

    @property
    def root(self) -> str:
        return digest(self.model_dump(mode="json"))


type Purpose = Literal[
    "content_review",
    "content_revision",
    "content_recheck",
    "language",
    "final_review",
    "adjudication",
    "language_revision",
    "language_recheck",
]
type Decision = Literal[
    "usable",
    "returned",
    "disputed",
    "invalid",
    "skipped",
    "repair-0",
    "repair-1",
    "repair-2",
    "repair-3",
    "repair-4",
    "repair-5",
    "repair-6",
    "repair-7",
]
# Bits follow LOCALE. Only an independent adjudication can issue this decision.
REPAIRS: tuple[Decision, ...] = (
    "repair-0",
    "repair-1",
    "repair-2",
    "repair-3",
    "repair-4",
    "repair-5",
    "repair-6",
    "repair-7",
)
type State = Literal["reserved", "unknown", "bound", "settled", "released"]


class Slot(Frozen):
    ordinal: int = Field(ge=1, le=16)
    purpose: Purpose
    language: ReportLanguage | None
    arm: Literal["candidate"] = "candidate"

    @property
    def node(self) -> Node:
        role = {
            "content_recheck": "content_review",
            "adjudication": "content_review",
            "language_recheck": "final_review",
        }.get(self.purpose, self.purpose)
        return Node(self.ordinal, self.arm, role, self.language, None, None)


def schedule() -> tuple[Slot, ...]:
    slots: list[Slot] = []

    def add(role: Purpose, lang: ReportLanguage | None = None) -> None:
        slots.append(Slot(ordinal=len(slots) + 1, purpose=role, language=lang))

    add("content_review")
    add("content_revision")
    add("content_recheck")
    for lang in LOCALE:
        add("language", lang)
        add("final_review", lang)
    add("adjudication")
    for lang in LOCALE:
        add("language_revision", lang)
        add("language_recheck", lang)
    return tuple(slots)


SLOTS = schedule()
MAXIMUM = sum(s.node.reserve for s in SLOTS)
PLAN = digest(
    [[s.model_dump(mode="json"), s.node.output_cap, s.node.reserve] for s in SLOTS]
)


class Grant(Frozen):
    """Read from protected custody by the adapter, never from the declaration."""

    grant_id: UUID
    owner: UUID
    spec_sha256: Hash
    plan_sha256: Hash
    policy_revision: Literal[39]
    pricing_sha256: Hash
    budget: int = Field(gt=0)
    opened: datetime
    deadline: datetime
    revoked: datetime | None
    closed: datetime | None

    @model_validator(mode="after")
    def rules(self) -> Self:
        for stamp in (self.opened, self.deadline, self.revoked, self.closed):
            if stamp is not None:
                require_utc(stamp)
                if stamp < self.opened:
                    raise ValueError("Invalid experiment window.")
        if (
            not self.owner.int
            or not self.grant_id.int
            or self.plan_sha256 != PLAN
            or self.pricing_sha256 != POSTREVIEW_POLICY
            or self.budget != MAXIMUM
            or not timedelta(0) < self.deadline - self.opened <= timedelta(hours=3)
        ):
            raise ValueError("An admitted plan must cover its exact worst case.")
        return self

    @property
    def binding(self) -> str:
        return digest(self.model_dump(mode="json", exclude={"revoked", "closed"}))

    def require_active(self, at: datetime) -> None:
        require_utc(at)
        if (
            not self.opened <= at < self.deadline
            or self.revoked is not None
            or self.closed is not None
        ):
            raise ValueError("Study is not active.")


class Lease(Frozen):
    owner: UUID
    grant_id: UUID
    worker: UUID
    fence: int = Field(gt=0)
    until: datetime

    def check(self, grant: Grant, at: datetime) -> None:
        grant.require_active(at)
        require_utc(self.until)
        if (
            self.owner != grant.owner
            or self.grant_id != grant.grant_id
            or not self.worker.int
            or not at < self.until <= grant.deadline
        ):
            raise ValueError("Worker lacks this active lease.")


class Operation(Frozen):
    operation_id: UUID
    grant_sha256: Hash
    slot: Slot
    parent_sha256: Hash
    input_sha256: Hash

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))


class Receipt(Frozen):
    """A projection of ledger evidence. Unknown holds can never look settled."""

    operation: Operation
    worker: UUID
    fence: int = Field(gt=0)
    at: datetime
    day: date
    state: State
    held: int = Field(ge=0)
    actual: int | None = Field(ge=0)
    observation_sha256: Hash | None
    output_sha256: Hash | None
    decision: Decision | None
    # A logical projection at the new inputs seal, never a new settlement.
    inherited: Hash | None = Field(default=None, exclude_if=lambda v: v is None)
    recovery: Hash | None = Field(default=None, exclude_if=lambda v: v is None)
    recheck: Hash | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def shape(self) -> Self:
        require_utc(self.at)
        due = self.operation.slot.node.reserve
        settled = self.state == "settled"
        skipped = self.decision == "skipped"
        if (
            not self.worker.int
            or self.at.date() != self.day
            or self.held
            != (due if self.state in {"reserved", "unknown", "bound"} else 0)
            or (self.actual is not None) != settled
            or (self.decision is not None) != settled
            or (self.output_sha256 is not None) != settled
            or (self.observation_sha256 is not None)
            != (self.state == "bound" or (settled and not skipped))
            or (self.actual or 0) > due
            or (skipped and self.actual != 0)
            or (
                self.inherited is not None
                and (
                    not settled
                    or self.actual != 0
                    or self.operation.slot.ordinal
                    > (11 if self.recheck else 5 if self.recovery else 4)
                    or self.inherited == "0" * 64
                )
            )
            or (
                self.recovery is not None
                and (
                    self.inherited is None
                    or self.recovery == "0" * 64
                    or self.operation.slot != SLOTS[4]
                    or self.decision not in ("usable", "returned", "disputed")
                )
            )
            or (
                self.recheck is not None
                and (
                    self.inherited is None
                    or self.recheck == "0" * 64
                    or self.recovery is not None
                    or not 6 <= self.operation.slot.ordinal <= 11
                    or (self.operation.slot.ordinal == 10) != skipped
                )
            )
        ):
            raise ValueError("Unreconciled study receipt.")
        return self

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))


def _operation(grant: Grant, s: Slot, parent: str, input_sha256: str) -> Operation:
    return Operation(
        operation_id=uuid5(grant.grant_id, f"{grant.binding}/{s.ordinal}"),
        grant_sha256=grant.binding,
        slot=s,
        parent_sha256=parent,
        input_sha256=input_sha256,
    )


def _required(history: tuple[Receipt, ...]) -> bool:
    i = len(history)
    if i in (1, 2):
        return history[0].decision == "returned"
    if i == 9:
        return any(history[n].decision == "disputed" for n in (4, 6, 8))
    if i >= 10:
        lang = (i - 10) // 2
        decision = history[9].decision
        if decision in REPAIRS:
            return bool(REPAIRS.index(decision) & (1 << lang))
        verdict = history[4 + 2 * lang].decision
        if verdict == "disputed":
            return history[9].decision == "usable"
        return verdict == "returned"
    return True


def skip_input(head: str, slot: Slot) -> str:
    return digest([head, "not-required", slot.ordinal])


def _verify_step(
    history: tuple[Receipt, ...], row: Receipt, parent: str, slot: Slot
) -> None:
    skip = skip_input(parent, slot)
    if row.recheck and (
        not history[4].recovery or any(r.recheck != row.recheck for r in history[5:])
    ):
        raise ValueError("Mixed inherited recheck prefix.")
    if (row.recovery or row.recheck) and any(
        not r.inherited or (r.worker, r.fence, r.at) != (row.worker, row.fence, row.at)
        for r in history
    ):
        raise ValueError("Unrelated recovered review prefix.")
    if row.decision in REPAIRS:
        if slot.purpose != "adjudication" or any(
            REPAIRS.index(row.decision) & (1 << i)
            and history[4 + 2 * i].decision not in ("returned", "disputed")
            for i in range(3)
        ):
            raise ValueError("Invalid language repair scope.")
    if _required(history) is False:
        if (
            row.decision != "skipped"
            or row.operation.input_sha256 != skip
            or row.output_sha256 != digest([skip, "no-call"])
        ):
            raise ValueError("Conditional slot must have a bound no-call receipt.")
    elif (
        row.operation.input_sha256 == skip
        or row.decision == "skipped"
        or (row.decision == "disputed" and slot.purpose != "final_review")
        or (
            row.decision == "returned"
            and slot.purpose
            not in (
                "content_review",
                "content_recheck",
                "final_review",
                "language_recheck",
                "adjudication",
            )
        )
    ):
        raise ValueError("Illegal experiment transition.")


class Run(Frozen):
    """Bounded read model. Always reacquire authority and current lease in SQL."""

    spec: Spec
    grant: Grant
    history: tuple[Receipt, ...] = Field(max_length=len(SLOTS))

    @property
    def head(self) -> str:
        return self.history[-1].key if self.history else self.spec.root

    @property
    def pending(self) -> bool:
        return bool(self.history and self.history[-1].state != "settled")

    @property
    def terminal(self) -> bool:
        return bool(
            self.history
            and (
                self.history[-1].decision == "invalid"
                or self.history[-1].state == "released"
                or (len(self.history) == len(SLOTS) and not self.pending)
            )
        )

    @model_validator(mode="after")
    def chain(self) -> Self:
        if self.spec.root != self.grant.spec_sha256:
            raise ValueError("Unadmitted specimen.")
        parent = self.spec.root
        last = self.grant.opened
        previous: Receipt | None = None
        observations: set[str] = set()
        for slot, row in zip(SLOTS, self.history, strict=False):
            if previous and (
                previous.decision in (None, "invalid")
                or previous.fence > row.fence
                or ((previous.worker == row.worker) != (previous.fence == row.fence))
            ):
                raise ValueError("Unresolved, terminal or stale predecessor.")
            _verify_step(self.history[: slot.ordinal - 1], row, parent, slot)
            op = row.operation
            end = min(
                t
                for t in (self.grant.deadline, self.grant.revoked, self.grant.closed)
                if t is not None
            )
            if (
                not last <= row.at < end
                or op != _operation(self.grant, slot, parent, op.input_sha256)
                or (row.observation_sha256 and row.observation_sha256 in observations)
            ):
                raise ValueError("Experiment lineage differs.")
            if row.observation_sha256:
                observations.add(row.observation_sha256)
            parent, last, previous = row.key, row.at, row
        return self

    def required(self) -> bool:
        """Only these bounded repair slots may carry a zero-call skip."""
        if self.pending or self.terminal:
            raise ValueError("No continuation after a hold or terminal receipt.")
        return _required(self.history)

    def next_operation(
        self, lease: Lease, at: datetime, packet_sha256: str
    ) -> Operation:
        lease.check(self.grant, at)
        required = self.required()
        slot = SLOTS[len(self.history)]
        if self.history:
            last = self.history[-1]
            if (
                last.at > at
                or last.fence > lease.fence
                or ((last.worker == lease.worker) != (last.fence == lease.fence))
            ):
                raise ValueError("Stale worker.")
        expected = skip_input(self.head, slot)
        if required == (packet_sha256 == expected):
            raise ValueError("Conditional operation differs from reviewed result.")
        return _operation(self.grant, slot, self.head, packet_sha256)


class ReadingEdition(Frozen):
    language: ReportLanguage
    arm: Literal["baseline", "candidate"]
    version: Literal["first", "followup"]
    digest: Hash


class Closure(Frozen):
    status: Literal[
        "completed", "partial", "failed", "cancelled", "expired", "unresolved"
    ]
    head: Hash
    readings: tuple[ReadingEdition, ...] = Field(max_length=6)

    def verify(
        self,
        run: Run,
        expected: tuple[ReadingEdition, ...],
        *,
        disposition: Literal[
            "completed", "partial", "failed", "cancelled", "expired", "unresolved"
        ],
    ) -> None:
        if self.status != disposition:
            raise ValueError("Closure differs from the saved result.")
        if run.head != self.head or not run.grant.closed:
            raise ValueError("Closure needs the exact stopped history.")
        if self.status == "unresolved":
            if self.readings or not run.pending or run.history[-1].state == "released":
                raise ValueError("Missing unknown exposure.")
            return
        if run.pending and run.history[-1].state != "released":
            raise ValueError("Pending risk cannot be cleared.")
        if self.status not in ("completed", "partial"):
            if self.readings or expected:
                raise ValueError("No edition for unsuccessful runs.")
            return
        if (
            not run.terminal
            or len(run.history) != len(SLOTS)
            or run.history[-1].decision in (None, "invalid")
            or self.readings != expected
            or len(expected) != 6
            or [(r.arm, r.language, r.version) for r in expected]
            != [
                (arm, lang, "first")
                for arm in ("baseline", "candidate")
                for lang in LOCALE
            ]
            or tuple(r.digest for r in expected[:3]) != run.spec.baseline
            or len({r.digest for r in expected}) != 6
        ):
            raise ValueError("Incomplete or substituted paired publication.")
