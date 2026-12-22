"""Enforce the trusted deployment's decision separately from worker progress.

The host authenticates the current session, loads authority from restricted
custody, and supplies a separately approved digest for every immutable review.
No entry point here admits a study, creates an approval, or dispatches a call.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Literal, Protocol, Self
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    Root,
    Strategic,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Lookup
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_custody import Attestation, Custodian
from game_market_intel.services.experiment_evidence import Material, Review
from game_market_intel.services.experiment_permissions import (
    License,
    Permissions,
    Terms,
)
from game_market_intel.services.experiment_reference_inventory import Schedule
from game_market_intel.services.experiment_sequence import State, Statement
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_statement import independent


class Receipt(Frozen):
    version: Literal["paired-reviewed-inventory-v2"]
    registration: Hash
    ticket: UUID
    root: Hash
    review: Review = Field(repr=False)
    approval: Hash
    frozen: datetime
    proof: Hash
    checksum: Hash
    inherited_from: Hash | None = Field(default=None, exclude_if=lambda v: v is None)
    schedule: Schedule | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    @classmethod
    def prepare(
        cls,
        registration: Hash,
        scope: Attestation,
        material: Material,
        review: Review,
        *,
        expected: Hash,
        at: datetime,
        deadline: datetime,
    ) -> Self:
        """A proposal for independent confirmation. No database write or permission."""
        require_utc(at)
        approved = material.approve(
            scope, review, expected=expected, at=at, deadline=deadline
        )
        mark = inv.inventory(
            Need("inventory", material.head, material.data),
            material.root,
            material.strategy,
            approved,
            expected=approved.key,
            batch=scope.lookup.order,
            at=at,
            deadline=deadline,
        )
        return cls(
            version="paired-reviewed-inventory-v2",
            registration=registration,
            ticket=material.root.collection.run,
            root=material.root.key,
            review=review,
            approval=approved.key,
            frozen=at,
            proof=mark.proof,
            checksum=sha256(mark.payload).hexdigest(),
        )

    @classmethod
    def read(cls, raw: bytes, expected: Hash) -> Self:
        if (
            type(raw) is not bytes
            or not 0 < len(raw) <= 524288
            or sha256(raw).hexdigest() != expected
        ):
            raise ValueError("Missing or different review.")
        value = cls.model_validate_json(raw)
        require_utc(value.frozen)
        if value.model_dump_json().encode() != raw:
            raise ValueError("Noncanonical review.")
        return value


class Authority(Protocol):
    def active(self, registration: Hash, ticket: Ticket) -> None:
        """Reject changed terms, scope, prior use, inactive or withdrawn grants."""
        ...

    def receipt(
        self, registration: Hash, ticket: UUID, binding: Hash, head: Hash
    ) -> tuple[bytes, Hash]:
        """Fetch approved bytes and an independently authenticated digest."""
        ...


@dataclass(frozen=True, repr=False)
class Roster:
    registration: Hash
    permissions: tuple[Permissions, ...]
    synthetic: bool

    @classmethod
    def bind(
        cls,
        bridge: Bridge,
        terms: Terms,
        licenses: tuple[License, ...],
        *,
        synthetic: bool,
    ) -> Self:
        bridge.current()
        reg = bridge.registration
        permissions = tuple(
            terms.bind(
                license,
                target,
                reg.order,
                trial=reg.trial,
                expected_order=bridge.approval.order,
                synthetic=synthetic,
            )
            for target, license in zip(reg.targets, licenses, strict=True)
        )
        ids = [grant for p in permissions for grant in p.license.references]
        if len(permissions) != len(reg.order.selections) or len(ids) != len(set(ids)):
            raise ValueError("Missing or reused sample authorization.")
        return cls(reg.seal, permissions, synthetic)

    def scope(self, bridge: Bridge, lookup: Lookup) -> Attestation:
        reg = bridge.registration
        if (
            self.registration != bridge.approval.scope.seal
            or self.registration != reg.seal
            or lookup.order != reg.scope
        ):
            raise ValueError("Unrelated authorization roster.")
        for target, rights in zip(reg.targets, self.permissions, strict=True):
            if target.key == lookup.target:
                result = Attestation(target, lookup, rights)
                result.check()
                return result
        raise ValueError("Unapproved target.")


@dataclass(frozen=True, repr=False)
class Witness:
    bridge: Bridge
    roster: Roster
    ticket: Ticket
    authority: Authority

    def matches(self, bridge: Bridge, isolated: bool) -> bool:
        return (
            bridge is self.bridge
            and self.roster.synthetic is isolated
            and self.roster.registration == bridge.approval.scope.seal
        )

    def current(self) -> None:
        self.bridge.current()
        reg = self.bridge.registration
        self.ticket.schedule(reg.order)
        if (
            self.roster.registration != reg.seal
            or self.ticket.stopped is not None
            or not self.ticket.opens <= self.bridge.clock() < self.ticket.deadline
        ):
            raise ValueError("Different or inactive ticket.")
        self.authority.active(reg.seal, self.ticket)

    def authorize(self, state: State) -> None:
        self.current()
        if (
            state.registration != self.bridge.registration
            or not state.journals
            or state.journals[-1].ticket != self.ticket
        ):
            raise ValueError("Different study or stale ticket.")

    def statement(self, snapshot: Snapshot) -> Statement:
        return independent(self.bridge, snapshot)

    def sources(self, state: State) -> Custodian:
        self.authorize(state)
        lane = self.ticket.lane
        reg = state.registration
        if not lane or len(state.selections) != lane - 1:
            raise ValueError("Only the current research lane can collect sources.")
        lookup = Lookup.start(
            reg.order,
            reg.targets[lane - 1],
            state.selections,
            expected=reg.scope,
            owner=reg.order.owner,
            at=self.ticket.opens,
        )
        if lookup.key != self.ticket.binding or lookup.closes != self.ticket.deadline:
            raise ValueError("Different research window.")
        scope = self.roster.scope(self.bridge, lookup)

        def active() -> Attestation:
            self.current()
            return scope

        return Custodian(scope, self.bridge.clock, active)

    def _receipt(self, root: Root, head: Hash) -> Receipt:
        self.bridge.current()
        scope = self.roster.scope(self.bridge, root.intake.lookup)
        scope.restore(root)
        seal = self.roster.registration
        ticket = root.collection.run
        receipt = Receipt.read(
            *self.authority.receipt(seal, ticket, root.intake.lookup.key, head)
        )
        review = receipt.review
        if (
            receipt.registration != seal
            or receipt.schedule is not None
            or receipt.root != root.key
            or receipt.ticket != ticket
            or review.head != head
            or review.batch != scope.lookup.order
            or review.sample != scope.target.key
            or review.policy != inv.POLICY
        ):
            raise ValueError("Different review scope.")
        return receipt

    def approved(self, root: Root, head: Hash) -> Hash:
        return self._receipt(root, head).approval

    def inventory(
        self, root: Root, strategy: Strategic, data: Prepared, head: Hash
    ) -> Checkpoint:
        self.current()
        if (
            not self.ticket.lane
            or root.collection.run != self.ticket.ticket
            or root.intake.lookup.key != self.ticket.binding
        ):
            raise ValueError("No matching research ticket.")
        proof = self._receipt(root, head)
        scope = self.roster.scope(self.bridge, root.intake.lookup)
        verified = Material(root, strategy, data, head).approve(
            scope,
            proof.review,
            expected=proof.review.key,
            at=self.bridge.clock(),
            deadline=self.bridge.registration.order.closes,
        )
        if verified.key != proof.approval or self._receipt(root, head) != proof:
            raise ValueError("Different pre-arm denominator or rights.")
        if (
            not self.ticket.opens
            <= proof.frozen
            <= self.bridge.clock()
            < self.ticket.deadline
        ):
            raise ValueError("Invalid review time.")
        mark = inv.inventory(
            Need("inventory", head, data),
            root,
            strategy,
            verified,
            expected=proof.approval,
            batch=self.bridge.registration.scope,
            at=proof.frozen,
            deadline=self.bridge.registration.order.closes,
        )
        if (
            mark.proof != proof.proof
            or sha256(mark.payload).hexdigest() != proof.checksum
        ):
            raise ValueError("Different frozen inventory.")
        return mark
