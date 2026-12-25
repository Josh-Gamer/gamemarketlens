"""Byte-bound, result-free registration for a serial study.

The trusted caller reads the expected seal, identity and deployed build from
independent sources. The packet is restricted custody data, never a permit.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import TYPE_CHECKING, Literal, Self
from uuid import UUID, uuid5

from pydantic import Field, model_validator

from game_market_intel.daily_product_usage import require_utc

from ..joint_contract import ACQUISITION_SECONDS
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_batch import Order
from .experiment_budget import Budget
from .experiment_freeze import Commit
from .experiment_frozen_prefix import FrozenTransfer
from .experiment_key_order import Recovery
from .experiment_native_steps import Route, alternatives, route
from .experiment_target import Target

if TYPE_CHECKING:
    from .experiment_fresh import Collection

MAX_BYTES = 262144
TRANSFER_ACQUISITION_SECONDS = 180
# Only the end of a newly endorsed SC159 retained comparison moves.
# The original material, proposal, readback and lease clocks do not.
RETAINED_SEAL_SECONDS = 240


class SettledDraft(Frozen):
    """Pins for a sealed strategy and its settled third position.

    No response, provider identifier or credential. The new destination
    still requires an independent decision and a fresh lease.
    """

    version: Literal["settled-draft-v1"]
    previous: UUID
    seal: Hash
    head: Hash
    operation: UUID
    ledger: Hash
    response_hash: Hash
    root: Hash
    strategy_proof: Hash
    trace: Hash
    completed: datetime
    consumed: int = Field(strict=True, ge=0)

    @model_validator(mode="after")
    def exact(self) -> Self:
        require_utc(self.completed)
        pins = {
            self.seal,
            self.head,
            self.ledger,
            self.response_hash,
            self.root,
            self.strategy_proof,
            self.trace,
        }
        if (
            len(pins) != 7
            or "0" * 64 in pins
            or not self.previous.int
            or not self.operation.int
            or self.operation != uuid5(self.previous, "control-v1/3")
        ):
            raise ValueError("Incomplete settled draft.")
        return self

    def binds(self, strategy: Hash) -> bool:
        return self.strategy_proof == digest(["cited-strategy-v1", self.root, strategy])


class ReviewTransfer(Frozen):
    """One closed predecessor. The failed review contributes cost only."""

    ticket: UUID
    seal: Hash
    head: Hash
    protocol: Hash
    ledger: Hash
    operations: tuple[UUID, ...] = Field(min_length=8, max_length=8)
    failed: UUID
    consumed: int = Field(strict=True, gt=0)

    @model_validator(mode="after")
    def prefix(self) -> Self:
        from .experiment_field_review import PROTOCOL

        pins = {self.seal, self.head, self.protocol, self.ledger}
        ids = {self.ticket, self.failed, *self.operations}
        if (
            self.protocol != PROTOCOL
            or "0" * 64 in pins
            or len(pins) != 4
            or len(ids) != 10
            or any(not key.int for key in ids)
            or self.operations[:4]
            != tuple(uuid5(self.ticket, f"control-v1/{i}") for i in range(4, 8))
        ):
            raise ValueError("Invalid historical review prefix.")
        return self


class RecheckTransfer(Frozen):
    """Closed SC146 positions 13–18 plus a paid, unusable position 19."""

    ticket: UUID
    seal: Hash
    head: Hash
    protocol: Hash
    ledger: Hash
    operations: tuple[UUID, ...] = Field(min_length=6, max_length=6)
    failed: UUID
    consumed: int = Field(strict=True, gt=0)

    @model_validator(mode="after")
    def prefix(self) -> Self:
        from .experiment_field_review import SCOPED_REVIEW

        pins = {self.seal, self.head, self.protocol, self.ledger}
        ids = {self.ticket, self.failed, *self.operations}
        if (
            self.protocol != SCOPED_REVIEW
            or "0" * 64 in pins
            or len(pins) != 4
            or len(ids) != 8
            or any(not key.int for key in ids)
        ):
            raise ValueError("Invalid historical recheck prefix.")
        return self


class SealedTransfer(Frozen):
    """One completed SC147 lane. The five final settlements have no new addresses."""

    ticket: UUID
    seal: Hash
    head: Hash
    ledger: Hash
    operations: tuple[UUID, ...] = Field(min_length=5, max_length=5)
    consumed: int = Field(strict=True, gt=0)
    case: Hash
    receipt: Hash
    withdrawn: datetime
    usage: Hash

    @model_validator(mode="after")
    def exact(self) -> Self:
        require_utc(self.withdrawn)
        pins = {self.seal, self.head, self.ledger, self.case, self.usage, self.receipt}
        ids = {self.ticket, *self.operations}
        if (
            len(pins) != 6
            or "0" * 64 in pins
            or len(ids) != 6
            or any(not i.int for i in ids)
        ):
            raise ValueError("Invalid sealed research result.")
        return self

    def binding(self, seal: Hash) -> Hash:
        """New ticket is never an execution ticket, only a reference."""
        return sha256(
            f"sealed-pair-v1:{seal}:{self.head}:{self.usage}".encode()
        ).hexdigest()


class ProjectionCitation(Frozen):
    """Independently verified original fingerprints and a finite new use."""

    version: Literal["closed-projection-v1"]
    scope: Hash
    receipt: Hash
    review: Hash
    proof: Hash
    inventory: Hash
    prior: Hash
    check: Hash
    checksums: tuple[Hash, Hash, Hash]
    checked: datetime
    cutoff: datetime
    until: datetime

    @model_validator(mode="after")
    def exact(self) -> Self:
        for stamp in (self.cutoff, self.checked, self.until):
            require_utc(stamp)
        pins = {
            self.scope,
            self.receipt,
            self.review,
            self.proof,
            self.inventory,
            self.prior,
            self.check,
            *self.checksums,
        }
        if (
            not self.cutoff <= self.checked < self.until
            or len(pins) != 10
            or "0" * 64 in pins
        ):
            raise ValueError("Incomplete closed projection evidence.")
        return self


class ObserverRetry(Frozen):
    """No old lease or approval. Only an explicit citation avoids replacement."""

    prior_seal: Hash
    ticket: UUID
    sample: UUID
    authority: Hash
    proposal: Hash
    history: Hash
    citation: ProjectionCitation | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    @property
    def pins(self) -> frozenset[Hash]:
        return frozenset((self.prior_seal, self.authority, self.proposal, self.history))

    @model_validator(mode="after")
    def exact(self) -> Self:
        if (
            not self.ticket.int
            or not self.sample.int
            or self.ticket == self.sample
            or (self.citation is not None and self.citation.proof != self.proposal)
            or len(self.pins) != 4
            or "0" * 64 in self.pins
        ):
            raise ValueError("Incomplete unsigned collection decision.")
        return self


class ComparisonPrefix(Frozen):
    """Only two settled controls and two independently verified evidence groups."""

    version: Literal["comparison-prefix-v1"]
    prior_seal: Hash
    ticket: UUID
    sample: UUID
    authority: Hash
    history: Hash
    operations: tuple[UUID, UUID]
    permits: tuple[UUID, UUID]
    checksums: tuple[Hash, Hash]
    head: Hash
    ledger: Hash
    collection: Hash
    inputs: tuple[Hash, Hash]
    outputs: tuple[Hash, Hash]
    receipt: Hash
    check: Hash
    completed: datetime
    consumed: int = Field(strict=True, gt=0)
    until: datetime

    @property
    def identities(self) -> frozenset[UUID]:
        return frozenset((self.ticket, self.sample, *self.permits, *self.operations))

    @property
    def pins(self) -> frozenset[Hash]:
        return frozenset(
            (
                self.prior_seal,
                self.authority,
                self.history,
                *self.checksums,
                self.head,
                self.ledger,
                self.collection,
                *self.inputs,
                *self.outputs,
                self.receipt,
                self.check,
            )
        )

    @model_validator(mode="after")
    def exact(self) -> Self:
        require_utc(self.completed)
        require_utc(self.until)
        if (
            self.completed >= self.until
            or self.operations
            != (uuid5(self.ticket, "control-v1/1"), uuid5(self.ticket, "control-v1/2"))
            or len(self.identities) != 6
            or any(not k.int for k in self.identities)
            or len(self.pins) != 14
            or "0" * 64 in self.pins
        ):
            raise ValueError("Unbound comparison evidence or control operations.")
        return self


class SettledComparison(Frozen):
    """The third paid answer belongs to a different closed second-lane ticket."""

    version: Literal["settled-comparison-v1"]
    prior_seal: Hash
    ticket: UUID
    sample: UUID
    operation: UUID
    head: Hash
    root: Hash
    root_head: Hash
    strategy_proof: Hash
    scope: Hash
    review: Hash
    receipt: Hash
    inventory: Hash
    checked: datetime
    approved: datetime
    request: Hash
    response: Hash
    response_hash: Hash
    completed: datetime
    consumed: int = Field(strict=True, gt=0)
    ledger: Hash
    authority: Hash

    @property
    def identities(self) -> frozenset[UUID]:
        return frozenset((self.ticket, self.sample, self.operation))

    @property
    def pins(self) -> frozenset[Hash]:
        return frozenset(
            (
                self.prior_seal,
                self.head,
                self.root,
                self.root_head,
                self.strategy_proof,
                self.scope,
                self.review,
                self.receipt,
                self.inventory,
                self.request,
                self.response,
                self.response_hash,
                self.ledger,
                self.authority,
            )
        )

    @model_validator(mode="after")
    def exact(self) -> Self:
        for stamp in (self.checked, self.approved, self.completed):
            require_utc(stamp)
        if (
            not self.checked <= self.approved < self.completed
            or self.operation != uuid5(self.ticket, "control-v1/3")
            or len(self.identities) != 3
            or any(not key.int for key in self.identities)
            or len(self.pins) != 14
            or "0" * 64 in self.pins
        ):
            raise ValueError("Unbound third comparison answer.")
        return self


class LookupRetry(Frozen):
    """Retain the unresolved lookup and bind each independently closed ticket."""

    prior_seal: Hash
    ticket: UUID
    sample: UUID
    permit: UUID
    authority: Hash
    history: Hash
    observer: ObserverRetry | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    comparison: ComparisonPrefix | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    # Bind each closed attempt separately. Keep dispatch_retry as the
    # original signed page source even after a later registration closes.
    dispatch_retry: Hash | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    registered_retry: Hash | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    operator_retry: Hash | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    seal_retry: Hash | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    citation_retry: Hash | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    third: SettledComparison | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    @property
    def identities(self) -> frozenset[UUID]:
        keys = frozenset((self.ticket, self.sample, self.permit))
        if self.observer:
            keys = keys.union((self.observer.ticket, self.observer.sample))
        if self.comparison:
            keys = keys.union(self.comparison.identities)
        return keys.union(self.third.identities) if self.third else keys

    @property
    def pins(self) -> frozenset[Hash]:
        keys = frozenset((self.prior_seal, self.authority, self.history))
        if self.observer:
            keys = keys.union(self.observer.pins)
        keys = keys.union(pin for pin in self.attempts if pin is not None)
        if self.comparison:
            keys = keys.union(self.comparison.pins)
        return keys.union(self.third.pins) if self.third else keys

    @property
    def attempts(self) -> tuple[Hash | None, ...]:
        return (
            self.citation_retry,
            self.dispatch_retry,
            self.registered_retry,
            self.operator_retry,
            self.seal_retry,
        )

    @model_validator(mode="after")
    def exact(self) -> Self:
        count = sum(pin is not None for pin in self.attempts)
        expected = 21 if self.comparison else 7 if self.observer else 3
        identities = 11 if self.comparison else 5 if self.observer else 3
        if self.third:
            earlier = self.model_copy(update={"third": None})
            if (
                not self.seal_retry
                or not self.comparison
                or not self.observer
                or self.third.root != self.observer.proposal
                or self.third.checked <= self.comparison.completed
                or self.third.identities & earlier.identities
                or (self.third.pins & earlier.pins)
                - {self.third.root, self.third.scope}
                or len(earlier.pins) != expected + count
            ):
                raise ValueError("Mismatched paid comparison predecessor.")
            expected += len(self.third.pins - earlier.pins)
            identities += 3
        if (
            (self.comparison and not (self.observer and self.observer.citation))
            or (count and not self.comparison)
            or None in self.attempts[:count]
            or len(self.pins) != expected + count
            or "0" * 64 in self.pins
            or len(self.identities) != identities
            or any(not key.int for key in self.identities)
        ):
            raise ValueError("Incomplete lookup risk decision.")
        return self


class Continuation(Frozen):
    """Bind the paid prefix before the first worker can claim it.

    The packet cannot contain its own seal. The separate decision checks
    the derived cost carry and the finite rights against that seal.
    """

    origin: UUID
    original_seal: Hash
    operations: tuple[UUID, UUID]
    ticket: UUID
    allocation: Hash
    paths: tuple[Route, ...] = Field(min_length=1, max_length=64)
    terms: Hash
    until: datetime

    # Omit on all predecessor packets. Only a separately approved transfer
    # can activate this new interval at the database fence.
    acquisition_seconds: Literal[180] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    draft: SettledDraft | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    review: ReviewTransfer | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    recovery: Recovery | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    recheck: RecheckTransfer | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    sealed: SealedTransfer | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    lookup_retry: LookupRetry | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    @model_validator(mode="after")
    def lookup_scope(self) -> Self:
        if self.lookup_retry is not None and (
            self.sealed is None
            or self.acquisition_seconds != TRANSFER_ACQUISITION_SECONDS
            or self.paths
            != (
                route(completed=True, mapped=False, references=1),
                route(completed=False, mapped=False, references=1),
            )
        ):
            raise ValueError("Different lookup continuation.")
        return self

    @property
    def execution_positions(self) -> tuple[UUID, ...]:
        if self.review is None:
            return self.positions
        positions = (*self.positions, *self.review.operations)
        if not self.recovery:
            return positions
        recovered = (*positions, self.recovery.operation)
        if not self.recheck:
            return recovered
        prefix = (*recovered, *self.recheck.operations)
        return (*prefix, *self.sealed.operations) if self.sealed else prefix

    @property
    def positions(self) -> tuple[UUID, ...]:
        """Only the common answers precede inventory approval."""
        if self.draft is None:
            return self.operations
        return (*self.operations, self.draft.operation)


class Registration(Frozen):
    version: Literal["paired-registration-v1", "paired-continuation-v1"]
    continuation: Continuation | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    frozen: FrozenTransfer | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    budget: Budget
    trial: UUID
    deployment: Commit
    order: Order = Field(repr=False)
    targets: tuple[Target, ...] = Field(min_length=1, max_length=64, repr=False)
    # Scope contains the validated order hash, including use and screening
    # receipts. The outer digest also covers the resolved deployment and trial.
    scope: Hash

    @property
    def citation(self) -> ProjectionCitation | None:
        link = self.continuation
        if link and link.lookup_retry and link.lookup_retry.observer:
            return link.lookup_retry.observer.citation
        return None

    @property
    def comparison(self) -> ComparisonPrefix | None:
        link = self.continuation
        return link.lookup_retry.comparison if link and link.lookup_retry else None

    @property
    def dispatch_retry(self) -> Hash | None:
        link = self.continuation
        return link.lookup_retry.dispatch_retry if link and link.lookup_retry else None

    @property
    def registered_retry(self) -> Hash | None:
        link = self.continuation
        return (
            link.lookup_retry.registered_retry if link and link.lookup_retry else None
        )

    @property
    def operator_retry(self) -> Hash | None:
        link = self.continuation
        return link.lookup_retry.operator_retry if link and link.lookup_retry else None

    @property
    def seal_retry(self) -> Hash | None:
        link = self.continuation
        return link.lookup_retry.seal_retry if link and link.lookup_retry else None

    @property
    def third(self) -> SettledComparison | None:
        link = self.continuation
        return link.lookup_retry.third if link and link.lookup_retry else None

    @property
    def second_prefix(self) -> tuple[UUID, ...]:
        paid = self.comparison
        if not paid:
            return ()
        return (
            (*paid.operations, self.third.operation) if self.third else paid.operations
        )

    @property
    def second_execution(self) -> tuple[UUID, ...]:
        """Credit controls only after the frozen checkpoint is verified."""
        carried = self.frozen.operations if self.frozen else ()
        return (*self.second_prefix, *carried)

    @property
    def comparison_debit(self) -> int:
        return (
            (self.comparison.consumed if self.comparison else 0)
            + (self.third.consumed if self.third else 0)
            + (sum(self.frozen.amounts) if self.frozen else 0)
        )

    @property
    def comparison_seal_seconds(self) -> int:
        if self.seal_retry:
            return RETAINED_SEAL_SECONDS
        return self.acquisition_seconds

    def effective_path(self, lane: int) -> Route:
        """Only new calls consume the successor's acquisition budget."""
        link = self.continuation
        if link is None or type(lane) is not int or not 1 <= lane <= len(link.paths):
            raise ValueError("Missing source lane.")
        if lane == 2 and self.dispatch_retry is not None:
            return ()
        if lane == 2 and self.citation is not None:
            remaining = route(completed=True, mapped=False, references=1)
            return remaining[2:] if self.comparison else remaining
        return link.paths[lane - 1]

    @property
    def acquisition_seconds(self) -> int:
        link = self.continuation
        if link is not None and link.acquisition_seconds is not None:
            return TRANSFER_ACQUISITION_SECONDS
        return ACQUISITION_SECONDS

    @model_validator(mode="after")
    def exact(self) -> Self:
        order = self.order.validate_caps()
        self.budget.bind(order, expected=self.budget.key)
        prior = self.continuation
        if self.frozen and not (prior and prior.sealed and self.third):
            raise ValueError("Missing predecessor to the frozen comparison.")
        if (prior is None) != (self.version == "paired-registration-v1"):
            raise ValueError("Wrong registration protocol.")
        if prior is not None:
            require_utc(prior.until)
            ids = {prior.origin, prior.ticket, *prior.operations}
            pins = {prior.original_seal, prior.allocation, prior.terms}
            if (draft := prior.draft) is not None:
                reserved = {
                    self.trial,
                    order.rules.study,
                    order.owner,
                    *self.budget.samples,
                }
                if (
                    prior.acquisition_seconds != TRANSFER_ACQUISITION_SECONDS
                    or draft.seal in pins
                    or draft.completed >= order.opens
                    or draft.consumed > self.budget.items[2]
                    or {draft.previous, draft.operation} & (ids | reserved)
                ):
                    raise ValueError("Unbound settled answer or duplicate identity.")
            if review := prior.review:
                if not draft or len(self.targets) != 2:
                    raise ValueError("Missing paired review predecessor.")
                prior_ids = reserved | ids | {draft.previous, draft.operation}
                prior_pins = pins | {draft.seal, draft.ledger, draft.head}
                review_ids = {review.ticket, review.failed, *review.operations}
                review_pins = {review.seal, review.ledger, review.head}
                if (
                    review_ids & prior_ids
                    or review_pins & prior_pins
                    or review.consumed > sum(self.budget.items[3:12])
                ):
                    raise ValueError("Overlapping or unbound review transfer.")
                if (recovery := prior.recovery) and (
                    {recovery.ticket, recovery.operation} & (prior_ids | review_ids)
                    or {recovery.seal, recovery.head} & (prior_pins | review_pins)
                    or recovery.response == draft.response_hash
                    or recovery.consumed > self.budget.items[11]
                ):
                    raise ValueError("Overlapping or unbound recovered review.")
                if recheck := prior.recheck:
                    if not recovery:
                        raise ValueError("Recheck requires the recovered review.")
                    used = (
                        prior_ids | review_ids | {recovery.ticket, recovery.operation}
                    )
                    known = prior_pins | review_pins | {recovery.seal, recovery.head}
                    if (
                        {recheck.ticket, recheck.failed, *recheck.operations} & used
                        or {recheck.seal, recheck.ledger, recheck.head} & known
                        or recheck.consumed > sum(self.budget.items[12:19])
                    ):
                        raise ValueError("Overlapping or unbound recheck transfer.")
            elif prior.recovery or prior.recheck:
                raise ValueError("Recovery requires the prior review transfer.")
            if final := prior.sealed:
                if not (
                    prior.draft and prior.review and prior.recovery and prior.recheck
                ):
                    raise ValueError("Missing predecessor to the sealed result.")
                seen = {
                    *prior.execution_positions,
                    prior.origin,
                    prior.ticket,
                    prior.draft.previous,
                    prior.review.ticket,
                    prior.review.failed,
                    prior.recovery.ticket,
                    prior.recheck.ticket,
                    prior.recheck.failed,
                    final.ticket,
                }
                if (
                    len(seen) != 32
                    or seen
                    & {self.trial, order.rules.study, order.owner, *self.budget.samples}
                    or final.withdrawn > order.opens
                    or final.consumed > sum(self.budget.items[18:23])
                    or {final.seal, final.ledger, final.head, final.case, final.usage}
                    & {
                        prior.original_seal,
                        prior.review.seal,
                        prior.recovery.seal,
                        prior.recheck.seal,
                        prior.draft.seal,
                        self.scope,
                        order.approval,
                    }
                ):
                    raise ValueError("Foreign, duplicated or late closed lane.")
                if retry := prior.lookup_retry:
                    if (item := self.citation) is not None and (
                        item.checked >= order.opens
                        or item.until != order.closes
                        or item.check in retry.pins
                    ):
                        raise ValueError("Wrong closed projection interval.")
                    if (paid := retry.comparison) is not None and (
                        self.citation is None
                        or paid.until != order.closes
                        or not self.citation.checked < paid.completed < order.opens
                        or paid.consumed > sum(self.budget.items[:2])
                        or paid.pins
                        & {
                            self.citation.scope,
                            self.citation.review,
                            self.citation.receipt,
                            self.citation.inventory,
                            self.citation.prior,
                            *self.citation.checksums,
                        }
                    ):
                        raise ValueError("Wrong paid comparison interval or binding.")
                    if third := retry.third:
                        if (
                            not prior.draft
                            or not prior.recovery
                            or not paid
                            or third.completed >= order.opens
                            or third.consumed > self.budget.items[2]
                            or third.consumed + paid.consumed > self.budget.phases[0]
                            or third.response_hash
                            in (prior.draft.response_hash, prior.recovery.response)
                        ):
                            raise ValueError("Invalid third settlement or term.")
                    historical = reserved | seen
                    if frozen := self.frozen:
                        if (
                            not third
                            or len(self.targets) != 2
                            or frozen.identities & (retry.identities | historical)
                            or frozen.pins & (retry.pins | pins)
                            or not third.completed < frozen.completed
                            or frozen.withdrawn > order.opens
                            or any(
                                paid_amount > limit
                                for paid_amount, limit in zip(
                                    frozen.amounts, self.budget.items[3:8], strict=True
                                )
                            )
                            or sum(frozen.amounts[:4]) > self.budget.phases[1]
                            or frozen.amounts[4] >= self.budget.phases[2]
                        ):
                            raise ValueError("Wrong frozen comparison or debit.")
                    if retry.identities & historical or retry.pins & {
                        *pins,
                        self.scope,
                        order.approval,
                        prior.review.seal,
                        prior.recovery.seal,
                        prior.recheck.seal,
                        prior.draft.seal,
                        final.seal,
                        final.ledger,
                        final.head,
                        final.case,
                        final.receipt,
                        final.usage,
                    }:
                        raise ValueError("Reused interrupted lookup identity.")
            if (
                len(ids) != 4
                or any(not item.int for item in ids)
                or ids
                & {self.trial, order.rules.study, order.owner, *self.budget.samples}
                or len(pins) != 3
                or pins & {"0" * 64, self.scope, order.approval}
                or prior.until != order.closes
                or len(prior.paths) != len(self.targets)
                or any(
                    path not in alternatives(i == 0, order.rules.maximum_comparisons)
                    for i, path in enumerate(prior.paths)
                )
            ):
                raise ValueError("Invalid completed positions or authority period.")
        if (
            not self.trial.int
            or self.trial
            in {order.rules.study, order.owner, *(t.sample for t in self.targets)}
            or self.scope != order.key
            or len(order.selections) != len(self.targets)
        ):
            raise ValueError("Wrong registration scope.")
        for target, pending in zip(self.targets, order.selections, strict=True):
            checked = Target.parse(target.model_dump_json().encode())
            checked.check_notice(
                order.owner,
                order.rules.study,
                order.approval,
                order.opens,
                order.closes,
            )
            if (checked.sample, checked.key, checked.steam) != (
                pending.sample,
                pending.target,
                pending.steam,
            ):
                raise ValueError("Mismatched registration target.")
        return self

    def pack(self) -> bytes:
        data = self.model_dump_json().encode()
        if (
            not 0 < len(data) <= MAX_BYTES
            or type(self).model_validate_json(data) != self
        ):
            raise ValueError("Invalid registration packet.")
        return data

    @property
    def seal(self) -> str:
        return sha256(self.pack()).hexdigest()

    @classmethod
    def restore(
        cls,
        raw: bytes,
        *,
        seal: str,
        owner: UUID,
        trial: UUID,
        deployment: str,
        scope: str,
    ) -> Self:
        """Also supports readback after closure. Never grants execution rights."""
        if (
            type(raw) is not bytes
            or not 0 < len(raw) <= MAX_BYTES
            or sha256(raw).hexdigest() != seal
        ):
            raise ValueError("Unverified registration.")
        try:
            value = cls.model_validate_json(raw)
            if (
                value.pack() == raw
                and value.order.owner == owner
                and value.trial == trial
                and value.scope == scope
                and value.deployment == deployment
            ):
                return value
        except ValueError:
            pass
        raise ValueError("Unverified registration.")

    def require_current(
        self,
        *,
        at: datetime,
        expected: str,
        review: str,
        control_config: str,
        candidate_config: str,
        control: str,
        candidate: str,
    ) -> None:
        """Demand independent arm and protocol receipts before opening a lane."""
        require_utc(at)
        rules = self.order.rules
        if (
            self.seal != expected
            or not self.order.opens <= at < self.order.closes
            or (
                rules.review_protocol,
                rules.control_config,
                rules.candidate_config,
                rules.control,
                rules.candidate,
            )
            != (review, control_config, candidate_config, control, candidate)
        ):
            raise ValueError("Unapproved or expired registration scope.")


@dataclass(frozen=True, repr=False)
class Destination:
    """Pure lineage projection for an independently verified continuation.

    The original bytes and timestamps never change. Only the new control
    and candidate get the successor's study and sample. This value cannot
    settle a predecessor, approve a citation or grant a dispatch.
    """

    original: Registration
    successor: Registration
    collection: Hash
    binding: Hash

    def identity(
        self, data: Collection, batch: Hash, deadline: datetime
    ) -> tuple[UUID, UUID]:
        old, new = self.original, self.successor
        ref = new.continuation
        old.pack()
        new.pack()
        if (
            ref is None
            or old.continuation is not None
            or old.seal != ref.original_seal
            or new.seal != self.binding
            or data.key != self.collection
            or old.trial != new.trial
            or new.scope != batch
            or new.order.closes != deadline
            or data.owner != old.order.owner
            or data.owner != new.order.owner
            or data.study != old.order.rules.study
            or data.sample != old.targets[0].sample
            or data.study == new.order.rules.study
            or not set(old.budget.samples).isdisjoint(new.budget.samples)
            or not old.order.opens <= data.generated < old.order.closes
            or data.generated >= new.order.opens
            or tuple((t.title, t.steam) for t in old.targets)
            != tuple((t.title, t.steam) for t in new.targets)
        ):
            raise ValueError("Different reference destination.")
        return new.order.rules.study, new.targets[0].sample
