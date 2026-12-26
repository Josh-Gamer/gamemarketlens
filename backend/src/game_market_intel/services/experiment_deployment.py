"""Server-owned enrollment and recovery for any supported paired study.

The host authenticates a registered session on every call. It obtains the
expected manifest digest and active release independently of the restricted
bytes. No digest, release proof, account identity or session callback comes
from a browser command. No method selects another lane automatically.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Literal, Self
from uuid import UUID

from pydantic import Field

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    PANEL_PROTOCOLS,
)
from game_market_intel.research_reports.quality_pair.experiment_recovery import Recovery
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.services.experiment_bridge import Bridge, Factory
from game_market_intel.services.experiment_capabilities import Plan
from game_market_intel.services.experiment_confirmation import Confirmations
from game_market_intel.services.experiment_enrollment import Mandate
from game_market_intel.services.experiment_fresh_plan import FreshPlan, HistoryRights
from game_market_intel.services.experiment_native_capacity import Allocation
from game_market_intel.services.experiment_native_capacity import (
    Snapshot as SourceSnapshot,
)
from game_market_intel.services.experiment_native_request import Route, Selection
from game_market_intel.services.experiment_native_strategy import Reference
from game_market_intel.services.experiment_panel_runtime import PanelGrant
from game_market_intel.services.experiment_permissions import License, Terms
from game_market_intel.services.experiment_prefix_decision import SourceReview
from game_market_intel.services.experiment_reference_reader import Archive
from game_market_intel.services.experiment_repair import Association, ThirdRepair
from game_market_intel.services.experiment_sealed_restore import SealedUse
from game_market_intel.services.experiment_sequence import Admission, State
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_statement import independent
from game_market_intel.services.experiment_supervisor import (
    Client,
    Supervisor,
    verify_inventories,
)
from game_market_intel.services.experiment_witness import Roster, Witness
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.itad_projection import ItadBinding


class Enrollment(Frozen):
    """Independently sealed routing data. No claim, lease or source authority."""

    version: Literal["native-enrollment-v1"]
    order: Allocation = Field(repr=False)
    plans: tuple[Plan, ...] = Field(min_length=1, max_length=64, repr=False)
    permits: tuple[tuple[UUID, ...], ...] = Field(
        min_length=1, max_length=64, repr=False
    )
    ledger: Hash

    @classmethod
    def freeze(cls, packet: Registration, review: SourceReview) -> Self:
        review.bind(packet)
        entry = cls(
            version="native-enrollment-v1",
            order=review.order,
            plans=tuple(s.plan for s in review.live),
            permits=tuple(tuple(sorted(s.permits)) for s in review.live),
            ledger=review.ledger,
        )
        if entry.review(packet) != review:
            raise PermissionError("Different independent source evidence.")
        return entry

    def review(self, packet: Registration) -> SourceReview:
        observed = []
        for plan, ids, lane in zip(
            self.plans, self.permits, self.order.lanes, strict=True
        ):
            if tuple(sorted(set(ids))) != ids:
                raise PermissionError("Unexpected permit inventory.")
            observed.append(
                SourceSnapshot(
                    plan=plan,
                    prior=lane.prior,
                    completed=lane.completed,
                    mapping=lane.mapping,
                    permits=frozenset(ids),
                    generated=lane.original_cutoff,
                )
            )
        review = SourceReview(self.order, tuple(observed), self.ledger)
        review.bind(packet)
        return review


class ArchivedWindow(Frozen):
    """Use only the original quote already committed by this archive."""

    archive: Hash
    window_end: datetime


class CitedPlan(Frozen):
    """First-lane instructions inside the deployment pin, never command data."""

    version: Literal["cited-source-plan-v1", "cited-archive-plan-v2"]
    archive: Archive = Field(repr=False)
    selection: Selection = Field(repr=False)
    history: HistoryRequest | ArchivedWindow = Field(repr=False)
    use: HistoryUse | HistoryRights = Field(repr=False)
    scopes: tuple[JointScope, ...] = Field(min_length=1, max_length=3, repr=False)
    grants: tuple[Reference, ...] = Field(min_length=1, max_length=3, repr=False)
    terms: tuple[StrategySourceGrant, ...] = Field(min_length=1, repr=False)

    sealed_use: SealedUse | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    following: FreshPlan | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    def route(self, packet: Registration, sources: SourceReview) -> Route:
        sources.bind(packet)
        link = packet.continuation
        old = self.archive
        rights = old.citation.decisions
        cutoff = old.prefix.generated
        request = None
        quote = None
        if self.version == "cited-archive-plan-v2":
            if (
                not isinstance(self.history, ArchivedWindow)
                or self.history.archive != old.key
                or not isinstance(self.use, HistoryRights)
            ):
                raise PermissionError("Missing archive-bound history policy.")
        elif (
            self.version == "cited-source-plan-v1"
            and isinstance(self.history, HistoryRequest)
            and isinstance(self.history.binding, ItadBinding)
            and self.history.binding.steam_app_id == packet.targets[0].steam
            and isinstance(self.use, HistoryUse)
            and self.use.request_sha256 == self.history.sha256
        ):
            request = self.history.sha256
            quote = self.history.binding
        else:
            raise PermissionError("Different cited price history.")
        later = self.following
        if link and link.sealed:
            if later is None or old.sealed_books is None or self.sealed_use is None:
                raise PermissionError("Missing closed study or current use.")
            self.sealed_use.check(packet, old.sealed_books, packet.order.opens)
        elif old.sealed_books is not None or self.sealed_use is not None:
            raise PermissionError("Unrelated closed study.")
        if later is not None:
            if (
                link is None
                or len(packet.targets) != 2
                or later.sample != packet.targets[1].sample
                or later.ticket in (link.ticket, link.origin)
                or not later.ticket.int
                or later.history.synthetic != self.use.synthetic
                or any(t.synthetic != self.use.synthetic for t in later.terms)
                or len(later.scopes) != sources.order.lanes[1].references
                or len(later.grants) != len(later.scopes)
            ):
                raise PermissionError("Wrong later study lane.")
            later.root.check(sources.live[1].plan)
        if (
            link is None
            or not old.request.int
            or old.original.source.registration.seal != link.original_seal
            or old.original.source.registration.trial != packet.trial
            or (old.prefix.ticket, old.prefix.operations)
            != (link.origin, link.operations)
            or (old.prefix.key, old.carry, rights.ticket)
            != (rights.prefix, rights.carry, link.ticket)
            or sources.live[0].completed != old.prefix.key
            or sources.live[0].generated != cutoff
            or self.selection.directory.key != rights.directory
            or self.selection.rules.cutoff != cutoff
            or self.history.window_end != cutoff
            or len(self.scopes) != sources.order.lanes[0].references
            or len(self.grants) != len(self.scopes)
        ):
            raise PermissionError("Different predecessor or continuation scope.")
        return Route(
            sources.order,
            sources.live,
            sources.ledger,
            packet.seal,
            link.ticket,
            self.selection,
            history_request=request,
            quote=quote,
        )


class Manifest(Frozen):
    version: Literal["controlled-deployment-v1"]
    panel: PanelGrant | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    frozen_identity: Hash | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    cited: CitedPlan | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    enrollment: Enrollment | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )
    mandate: Mandate = Field(repr=False)
    licenses: tuple[License, ...] = Field(min_length=1, max_length=64, repr=False)
    recovery: Recovery | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    def check_comparison(self, roster: Roster) -> None:
        """Match the replacement use against current, independently derived terms."""
        following = self.cited.following if self.cited else None
        if (
            following is None
            or len(roster.permissions) != 2
            or roster.permissions[1].history.model_text
            or (
                self.panel is None
                and following.history.model_dump()
                != roster.permissions[1].history.model_dump(exclude={"model_text"})
            )
        ):
            raise PermissionError("Unbound inherited price history rights.")

    def verify_frozen(self, packet: Registration) -> None:
        """Bind the retained report and comparison IDs without a repair permit."""
        from .experiment_paid_identity import identity

        if (packet.order.rules.review_protocol in PANEL_PROTOCOLS) != (
            self.panel is not None
        ):
            raise PermissionError("Mismatched panel enrollment.")
        if self.panel is not None:
            if (
                self.cited is None
                or self.cited.sealed_use is None
                or self.cited.following is None
                or self.enrollment is None
                or self.recovery is not None
                or self.frozen_identity is not None
                or any(lane.remaining() for lane in self.enrollment.order.lanes)
            ):
                raise PermissionError("Incomplete panel custody.")
            # SC161 routing and its sealed_use describe the old registration.
            # Only the new panel grants and current enrollment authorize R2.
            self.panel.queue(packet, self.mandate.deployment)
            return
        if (
            (packet.frozen is None) != (self.frozen_identity is None)
            or packet.frozen
            and self.frozen_identity != identity(packet, self)
        ):
            raise PermissionError("Different frozen recovery identity.")

    def verify_third_repair(self, packet: Registration, repair: ThirdRepair) -> None:
        from .experiment_paid_identity import verify

        verify(packet, self, repair)

    @classmethod
    def read(
        cls, raw: bytes, *, expected: Hash, repair: Association | None = None
    ) -> Self:
        if (
            type(raw) is bytes
            and 0 < len(raw) <= 262144
            and sha256(raw).hexdigest() == expected
        ):
            try:
                result = cls.model_validate_json(raw)
                later = result.cited.following if result.cited else None
                bound = later is not None and later.paid_target_run is not None
                if (
                    bound
                    == (
                        isinstance(repair, ThirdRepair)
                        or result.frozen_identity is not None
                        or result.panel is not None
                    )
                    and (result.frozen_identity is None or repair is None)
                    and (
                        result.panel is None
                        or (repair is None and result.frozen_identity is None)
                    )
                    and result.model_dump_json().encode() == raw
                ):
                    return result
            except ValueError:
                pass
        raise ValueError("Invalid controlled deployment.")


class EnrollmentMismatch(PermissionError):
    """A valid caller does not match the configured enrollment, before use."""


@dataclass(frozen=True, repr=False)
class Identity:
    owner: UUID
    session: UUID
    trial: UUID
    release: str


@dataclass(frozen=True, repr=False)
class Runtime:
    """Bindings supplied by the protected host, never request parameters."""

    identity: Callable[[], Identity]
    approved: Callable[[], Hash | None]
    terms: Callable[[], Terms] | None
    factory: Factory
    cost: ResearchCostPolicy
    clock: Callable[[], datetime]
    isolated: bool
    repair: Association | None = None

    def _permissions(self, caller: Identity) -> Terms:
        if self.terms is not None:
            if self.isolated is not True:
                raise PermissionError("Private terms require database verification.")
            return self.terms()
        with self.factory(caller.owner) as tx:
            return Terms.read(*tx.evaluation.terms(caller.trial))

    def bind(
        self,
        configuration: bytes,
        registration: bytes,
        *,
        review: Callable[[Registration], SourceReview] | None = None,
    ) -> Study:
        caller = self.identity()
        digest = self.approved()
        if (
            type(self.isolated) is not bool
            or not caller.session.int
            or not digest
            or self.cost != calibrated_cost_policy(synthetic=self.cost.synthetic)
            or (self.cost.synthetic and not self.isolated)
        ):
            raise PermissionError("Study deployment unavailable.")
        repair = self.repair
        if repair is not None and (repair.key != digest or self.isolated):
            raise PermissionError("Missing independent production repair.")
        manifest = Manifest.read(
            configuration, expected=repair.manifest if repair else digest, repair=repair
        )
        mandate = manifest.mandate
        issuer = repair.issuer if repair else caller.release
        if (caller.owner, caller.trial, issuer) != (
            mandate.owner,
            mandate.trial,
            mandate.deployment,
        ):
            raise EnrollmentMismatch("Unrelated enrollment.")
        packet = Registration.restore(
            registration,
            seal=mandate.seal,
            owner=caller.owner,
            trial=caller.trial,
            deployment=issuer,
            scope=mandate.scope,
        )
        manifest.verify_frozen(packet)
        if repair is not None:
            if manifest.cited is None or manifest.enrollment is None:
                raise PermissionError("Missing cited deployment.")
            repair.current(packet, caller.release, self.clock())
            if isinstance(repair, ThirdRepair):
                manifest.verify_third_repair(packet, repair)
        # Derive the inner pin only from the independently authenticated
        # configuration. The registration cannot supply either expected digest.
        for target in packet.targets:
            page = target.notice.page if target.notice else None
            if page is not None and page.synthetic != self.isolated:
                raise PermissionError("Wrong official verification environment.")
        inner = sha256(mandate.model_dump_json().encode()).hexdigest()
        proof = mandate.check(packet, expected=inner, at=self.clock(), release=issuer)
        recovery = manifest.recovery
        if review is not None:
            if recovery is not None or packet.continuation is None:
                raise PermissionError("Cannot mix old and new allocations.")
            live = review(packet)
            live.bind(packet)
            entry = manifest.enrollment
            if entry is not None and entry.review(packet) != live:
                raise PermissionError("Different source review.")
        elif manifest.enrollment is not None or packet.continuation is not None:
            raise PermissionError("Independent continuation channel required.")
        elif recovery is not None:
            recovery.require(packet)
        elif any(target.notice for target in packet.targets):
            raise PermissionError("Separate verification allocation required.")
        terms = self._permissions(caller)
        if packet.continuation and packet.continuation.draft:
            if manifest.enrollment is None or manifest.cited is None:
                raise PermissionError("Missing sealed deployment.")
            prior = manifest.enrollment.order.lanes[0].retained
            if prior is None or prior.licenses is None:
                raise PermissionError("No separate comparison licenses.")
            earlier, current = prior.licenses
            if (
                current != manifest.licenses[0]
                or current.key != packet.order.selections[0].evidence_rights
                or earlier.trial != packet.trial
                or earlier.owner != packet.order.owner
                or earlier.study != prior.plan.study
                or earlier.decision != prior.plan.approval
                or earlier.target != prior.plan.target.key
                or earlier.source_terms != terms.key
                or earlier.synthetic is not self.isolated
                or not earlier.valid_from <= prior.plan.opens
                or earlier.valid_until <= prior.plan.closes
            ):
                raise PermissionError("Unbound original or current comparison use.")
        observation_seconds = recovery.read_seconds if recovery else 0
        policy_pin = terms.key

        def authorize() -> None:
            if self.identity() != caller:
                raise PermissionError("Changed study session or deployment.")

        def permit() -> None:
            if self.approved() != digest:
                raise PermissionError("Study withdrawn or terms changed.")
            if self._permissions(caller).key != policy_pin:
                raise PermissionError("Study withdrawn or terms changed.")
            if review is not None:
                refreshed = review(packet)
                refreshed.bind(packet)
                if entry is not None and refreshed != live:
                    raise PermissionError("Source allocation changed.")

        bridge = Bridge(
            self.factory,
            packet,
            proof,
            self.cost,
            lambda: caller.release,
            authorize,
            self.clock,
            permit,
            observation_seconds,
            repair=repair,
        )
        roster = Roster.bind(bridge, terms, manifest.licenses, synthetic=self.isolated)
        if packet.comparison is not None:
            manifest.check_comparison(roster)
        return Study(bridge, roster, mandate, inner, manifest.panel)


@dataclass(frozen=True, repr=False)
class Study:
    bridge: Bridge
    roster: Roster
    mandate: Mandate
    inner: Hash
    panel: PanelGrant | None = None

    def stage(self) -> None:
        self.mandate.stage(self.bridge, expected=self.inner)

    def register(self) -> None:
        self.bridge.register()

    def _witness(self, ticket: Ticket) -> Witness:
        return Witness(self.bridge, self.roster, ticket, Confirmations(self.bridge))

    def read(self) -> tuple[Snapshot, State]:
        b = self.bridge
        if b.registration.continuation is not None:
            raise PermissionError("Independent continuation readback required.")
        snapshot = b.snapshot()
        statement = independent(b, snapshot)
        state = snapshot.reconstruct(
            b.registration,
            statement,
            b.policy,
            b.approval.reviewers,
            withdrawn=False,
            synthetic=self.roster.synthetic,
        )
        if state.journals:
            verify_inventories(state, self._witness(state.journals[-1].ticket))
        b.current()
        return snapshot, state

    def enter(self, *, lane: int, permission: UUID, ticket: UUID) -> Ticket:
        _, state = self.read()
        if type(lane) is not int or state.next_step != Admission(lane):
            raise PermissionError("Not the next separately permitted lane.")
        return self.bridge.enter(state, permission, ticket)

    def resume(
        self,
        *,
        ticket: UUID,
        executor: ResearchReportSyncExecutor,
        resources: JointCollectorResources,
        client: Client,
    ) -> Supervisor:
        if self.bridge.registration.continuation is not None:
            raise PermissionError("Continuation cannot use the original supervisor.")
        _, state = self.read()
        if not state.journals or state.journals[-1].ticket.ticket != ticket:
            raise PermissionError("Different execution ticket.")
        witness = self._witness(state.journals[-1].ticket)
        witness.authorize(state)
        isolated = self.roster.synthetic
        if (
            resources.synthetic is not isolated
            or (resources.transport_factory is not None) != isolated
        ):
            raise PermissionError("Unapproved study environment.")
        return Supervisor(
            self.bridge, executor, resources, witness, client, isolated=isolated
        )
