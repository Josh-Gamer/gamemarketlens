"""Protected study adapter. The ordinary product never calls this service."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from contextvars import Context, ContextVar, copy_context
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from uuid import UUID

from openai import OpenAI
from sqlalchemy import Engine

from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.api.bff_research_observation import (
    BffResearchObservation,
    PanelReplyLost,
    ReplyInterrupted,
    StudyReplyLost,
)
from game_market_intel.api.bff_study_collection import (
    AdvanceConnection,
    ComparisonNotReady,
    ComparisonRequest,
    Pickup,
    Recovery,
    wake,
)
from game_market_intel.api.bff_study_config import Deployment
from game_market_intel.api.bff_study_release import Reconciliation
from game_market_intel.authentication.password_revalidation_scope import (
    execution_budget,
    protected_session,
)
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
    SettledComparison,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
    COMBINED,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
)
from game_market_intel.services import experiment_request_trace as trace
from game_market_intel.services.experiment_bridge import Factory
from game_market_intel.services.experiment_cited_sources import (
    CitedSources,
    comparisons,
)
from game_market_intel.services.experiment_control import (
    Command,
    Control,
    View,
    comparison_queue,
)
from game_market_intel.services.experiment_deployment import (
    CitedPlan,
    Enrollment,
    Identity,
    Manifest,
    Runtime,
    Study,
)
from game_market_intel.services.experiment_linked_supervisor import (
    Channel,
    FirstLane,
)
from game_market_intel.services.experiment_linked_worker import Inventory
from game_market_intel.services.experiment_native import REQUIRED as NATIVE
from game_market_intel.services.experiment_panel_runtime import PanelRuntime
from game_market_intel.services.experiment_permissions import REQUIRED
from game_market_intel.services.experiment_prefix_decision import SourceReview
from game_market_intel.services.experiment_reference_gate import Gate
from game_market_intel.services.experiment_reference_inventory import OperatorInventory
from game_market_intel.services.experiment_reference_reader import MissingPrefix, Reader
from game_market_intel.services.experiment_repair import (
    Association,
    InventoryRepair,
    ThirdRepair,
)
from game_market_intel.services.experiment_successor import Successor
from game_market_intel.services.experiment_supervisor import Client
from game_market_intel.services.experiment_transmission import Responses
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)

PROFILE = "gml-security-v127-source-checkpoints"
LOOKUP_PROFILE = "gml-security-v128-application-lookup"
PROVIDER_PROFILE = "gml-security-v129-provider-turns"
SEARCH_PROFILE = "gml-security-v130-search-observation"
PRODUCT_PROFILE = "gml-security-v131-product-observation"
STANDING_PROFILE = "gml-security-v132-provider-intervals"
DISPOSITION_PROFILE = "gml-security-v133-provider-disposition"
INTAKE_PROFILE = "gml-security-v134-provider-intake"
CONTINUATION_PROFILE = "gml-security-v135-study-continuation"
CITED_PROFILE = "gml-security-v136-cited-custody"
REVIEWED_PROFILE = "gml-security-v137-source-review"
TRANSFER_PROFILE = "gml-security-v138-study-transfer"
ACQUISITION_PROFILE = "gml-security-v139-acquisition-lease"
DRAFT_PROFILE = "gml-security-v140-retained-draft"
RECHECK_PROFILE = "gml-security-v141-draft-recheck"
RESUME_PROFILE = "gml-security-v142-review-resume"
REVISIT_PROFILE = "gml-security-v143-review-revisit"
INVENTORY_PROFILE = "gml-security-v144-inventory-transfer"
REVIEW_TRANSFER_PROFILE = "gml-security-v145-review-transfer"
KEY_ORDER_PROFILE = "gml-security-v146-key-order"
SCOPED_REVIEW_PROFILE = "gml-security-v147-scoped-review"
CLIENT_DELIVERY_PROFILE = "gml-security-v148-client-delivery"
SEALED_PAIR_PROFILE = "gml-security-v149-sealed-pair"
LOOKUP_RETRY_PROFILE = "gml-security-v150-lookup-retry"
SOURCE_LEASE_PROFILE = "gml-security-v151-source-lease"
OBSERVER_RETRY_PROFILE = "gml-security-v152-observer-retry"
COMPARISON_RESUME_PROFILE = "gml-security-v153-comparison-resume"
CITATION_RECOVERY_PROFILE = "gml-security-v154-citation-recovery"
DISPATCH_RECOVERY_PROFILE = "gml-security-v155-dispatch-recovery"
REGISTERED_RECOVERY_PROFILE = "gml-security-v156-registered-recovery"
STANDING_EXTENSION_PROFILE = "gml-security-v157-standing-extension"
OPERATOR_RECOVERY_PROFILE = "gml-security-v158-operator-recovery"
SEAL_RECOVERY_PROFILE = "gml-security-v159-seal-recovery"
THIRD_RECOVERY_PROFILE = "gml-security-v160-third-recovery"
FROZEN_SEGMENTS_PROFILE = "gml-security-v161-frozen-segments"
PANEL_PROFILE = "gml-security-v162-independent-panel"
COMBINED_PROFILE = "gml-security-v163-combined-panel"
ORDERED_PROFILE = "gml-security-v164-ordered-panel"
CITATION_PROFILE = "gml-security-v165-citation-panel"
REPLACEMENT_PROFILE = "gml-security-v166-replacement-panel"
CHOICE_PROFILE = "gml-security-v167-choice-panel"
EXECUTION_PROFILE = "gml-security-v168-panel-execution"
RECOVERY_PROFILE = "gml-security-v169-panel-recovery"
INLINE_PROFILE = "gml-security-v170-panel-inline"
BLOCKS_PROFILE = "gml-security-v171-panel-blocks"
RENEWED_PROFILE = "gml-security-v172-panel-renewal"
_DURABLE_PROFILES = (
    {RECOVERY_PROFILE},
    {INLINE_PROFILE},
    {BLOCKS_PROFILE},
    {RENEWED_PROFILE},
)
_EXECUTION_PROFILES = ({EXECUTION_PROFILE}, *_DURABLE_PROFILES)
_PANEL_PROFILES = (
    {PANEL_PROFILE},
    {COMBINED_PROFILE},
    {ORDERED_PROFILE},
    {CITATION_PROFILE},
    {REPLACEMENT_PROFILE},
    {CHOICE_PROFILE},
    *_EXECUTION_PROFILES,
)
_REGISTERED_PROFILES = (
    *_PANEL_PROFILES,
    {REGISTERED_RECOVERY_PROFILE},
    {STANDING_EXTENSION_PROFILE},
    {OPERATOR_RECOVERY_PROFILE},
    {SEAL_RECOVERY_PROFILE},
    {THIRD_RECOVERY_PROFILE},
    {FROZEN_SEGMENTS_PROFILE},
)
_OBSERVER_PROFILES = (
    {OBSERVER_RETRY_PROFILE},
    {COMPARISON_RESUME_PROFILE},
    {CITATION_RECOVERY_PROFILE},
    {DISPATCH_RECOVERY_PROFILE},
    *_REGISTERED_PROFILES,
)
_LOOKUP_PROFILES = (
    {LOOKUP_RETRY_PROFILE},
    {SOURCE_LEASE_PROFILE},
    *_OBSERVER_PROFILES,
)
_SEALED_PROFILES = ({SEALED_PAIR_PROFILE}, *_LOOKUP_PROFILES)
_SCOPED_PROFILES = (
    {SCOPED_REVIEW_PROFILE},
    {CLIENT_DELIVERY_PROFILE},
    *_SEALED_PROFILES,
)
_CITED_PROFILES = (
    {REVIEWED_PROFILE},
    {TRANSFER_PROFILE},
    {ACQUISITION_PROFILE},
    {DRAFT_PROFILE},
    {RECHECK_PROFILE},
    {RESUME_PROFILE},
    {REVISIT_PROFILE},
    {INVENTORY_PROFILE},
    {REVIEW_TRANSFER_PROFILE},
    {KEY_ORDER_PROFILE},
    *_SCOPED_PROFILES,
)
_DRAFT_PROFILES = (
    {DRAFT_PROFILE},
    {RECHECK_PROFILE},
    {RESUME_PROFILE},
    {REVISIT_PROFILE},
    {INVENTORY_PROFILE},
    {REVIEW_TRANSFER_PROFILE},
    {KEY_ORDER_PROFILE},
    *_SCOPED_PROFILES,
)
_CONTINUATION_PROFILES = ({CITED_PROFILE}, *_CITED_PROFILES)
_CHECKS: ContextVar[ThreadPoolExecutor | None] = ContextVar(
    "study_password_checks", default=None
)


def _study_checks(action: str) -> ExitStack:
    """Preserve immutable source exceptions while joining the password worker."""
    stack = ExitStack()
    if action in {"advance", "resume", "inventory"}:
        pool = stack.enter_context(
            ThreadPoolExecutor(max_workers=1, thread_name_prefix="study-check")
        )
        stack.callback(_CHECKS.reset, _CHECKS.set(pool))
    return stack


def study_revalidation(check: Callable[[UUID], None]) -> Callable[[UUID], None]:
    """Join each synchronous password check before the supervisor can proceed."""

    def validate(owner: UUID) -> None:
        pool = _CHECKS.get()
        if pool is None:
            return check(owner)
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return check(owner)
        # The gateway owns a separate Runner. Preserve this call's exact session
        # and deadline, without propagating the executor into its own worker.
        context = copy_context()
        context.run(_CHECKS.set, None)
        pool.submit(context.run, check, owner).result()

    return validate


@dataclass(frozen=True, repr=False)
class Channels:
    """Independent, server-side custody after the paired claim is confirmed."""

    gate: Gate
    custody: Channel
    inventory: Inventory


@dataclass(frozen=True, repr=False)
class Continuation:
    review: Callable[[Registration], SourceReview]
    # None denotes an independently verified absence. Read failures must raise.
    channels: Callable[[Study], Channels | Successor | None]
    enrollment: Enrollment | None = None


def _cited(entry: Enrollment, data: CitedPlan) -> Continuation:
    """Resolve the current claim anew for each command, without opening originals."""

    def channels(study: Study) -> Channels | Successor | None:
        b = study.bridge
        b.current()
        packet = b.registration
        sources = entry.review(packet)
        if study.panel is not None:
            if data.following is None or any(
                x.remaining() for x in sources.order.lanes
            ):
                raise PermissionError("Missing sealed panel custody.")
            return Successor(study, data, data.following, sources)
        route = data.route(packet, sources)
        snapshot = b.snapshot()
        if not snapshot.slices:
            return None
        if data.following is not None and snapshot.slices[0].ticket.stopped is not None:
            return Successor(study, data, data.following, sources)
        if len(snapshot.slices) != 1:
            raise PermissionError("Different study lane.")
        ticket = snapshot.slices[0].ticket
        if (
            ticket.ticket != route.ticket
            or ticket.lane != 1
            or ticket.stopped is not None
        ):
            raise PermissionError("Different active research ticket.")
        reader = Reader(b, data.archive, data.archive.key, sources)
        try:
            gate = reader.gate()
        except MissingPrefix:
            first = snapshot.slices[0]
            if (
                first.head != ticket.binding
                or first.entries
                or first.records
                or snapshot.events
                or snapshot.ordinary
            ):
                raise
            # Enrollment rereads the ticket and only permits blocked readback.
            return None
        materials = comparisons(data, route)
        custody = CitedSources(reader, gate.expected, materials)
        return Channels(gate, custody, OperatorInventory(b, ticket, gate.expected))

    return Continuation(entry.review, channels, entry)


def study_resources(
    keys: JointKeySource, continuation: Continuation | Enrollment | None
) -> JointCollectorResources:
    """Do not probe online identity credentials for a cited study."""
    streams = NATIVE if continuation is not None else REQUIRED
    return JointCollectorResources(
        tuple(stream for stream in streams if keys.configured(stream)),
        igdb_credentials=None if continuation is not None else keys.igdb,
        itad_key=keys.itad,
    )


def _native(resources: JointCollectorResources) -> bool:
    return (
        resources.itad_key is not None
        and resources.igdb_credentials is None
        and resources.configured_streams == NATIVE
        and resources.reviewed_igdb is None
        and resources.critic_key is None
    )


@dataclass(frozen=True, repr=False)
class Host:
    """Execute only the transport selected by the protected server."""

    config: Deployment
    trial: UUID
    factory: Factory
    clock: Callable[[], datetime]
    resources: JointCollectorResources
    client: Callable[[], OpenAIClient]
    continuation: Continuation | Enrollment | None = None
    review_client: Client | None = None
    panel: PanelRuntime | None = None
    control: Control = field(init=False, default_factory=Control)
    _comparisons: ThreadPoolExecutor = field(
        init=False,
        default_factory=lambda: ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="comparison"
        ),
    )

    _pickup: Pickup = field(init=False, default_factory=Pickup)
    _preview: Lock = field(default_factory=Lock, init=False)

    def activate(
        self, engine: Engine, revalidate: Callable[[UUID], None] | None = None
    ) -> None:
        """Only a committed pickup may outlive the authenticated request."""
        if self.panel is not None:
            if self.panel.grant.preview is True:
                return
            if self.review_client is None:
                raise PermissionError("No approved panel transport.")
            observer = BffResearchObservation()
            self.panel.activate(
                self._comparisons,
                engine,
                self._panel_lane,
                self.review_client,
                revalidate,
                observer.study_failure,
                observer.study_timing,
                _study_checks,
                observe=observer.study_worker,
            )
            return
        if not isinstance(self.continuation, Continuation) or self.config.repair:
            return
        packet = Registration.model_validate_json(self.config.registration)
        if not comparison_queue(packet):
            return
        if packet.trial != self.trial or packet.deployment != self.config.release:
            raise PermissionError("Different comparison deployment.")
        owner = packet.order.owner
        study = packet.order.rules.study
        self._pickup.revalidate = revalidate
        self._pickup.poll = lambda: wake(
            engine, owner, study, packet.seal, self.config.release
        )
        self._schedule_pickup()

    def _schedule_pickup(self) -> None:
        if self._pickup.poll is not None and not self._pickup.stop.is_set():
            self._comparisons.submit(
                Context().run,
                self._pickup.listen,
                self.control.collecting,
                self._recover,
            )

    def _recover(self, item: Recovery) -> None:
        packet = Registration.model_validate_json(self.config.registration)

        def cancelled() -> bool:
            return self._pickup.stop.is_set() or self.clock() >= item.trigger_before

        def authorize() -> None:
            if (
                cancelled()
                or not comparison_queue(packet)
                or packet.order.owner != item.proof.owner
                or packet.deployment != self.config.release
                or packet.trial != self.trial
                or self.clock() >= item.proof.admission_deadline
            ):
                raise PermissionError("Inactive comparison pickup.")

        authorize()
        if item.verification_required:
            if self._pickup.revalidate is None:
                raise PermissionError("Session verification required.")
            proof = item.proof
            expires = min(item.trigger_before, proof.admission_deadline)
            remaining = expires - self.clock()
            with (
                execution_budget(remaining.total_seconds()),
                protected_session(proof.owner, proof.session, proof.credential_digest),
            ):
                self._pickup.revalidate(proof.owner)
            authorize()
        self.handle(
            Command(
                experiment="controlled-pair-v1",
                action="resume",
                registration=packet.seal,
                ticket=item.ticket,
                expected=item.cursor,
            ),
            item.proof.owner,
            item.proof.session,
            authorize,
            cancelled,
            pickup_until=item.trigger_before,
        )

    def _panel_lane(
        self,
        owner: UUID,
        session: UUID,
        authorize: Callable[[], None],
        cancelled: Callable[[], bool],
    ) -> Successor:
        if self.panel is None or not isinstance(self.continuation, Continuation):
            raise PermissionError("No separate panel consumer.")
        study = self.bind(owner, session, authorize, cancelled)
        if study.panel != self.panel.grant:
            raise PermissionError("Changed panel authority.")
        lane = self.continuation.channels(study)
        if not isinstance(lane, Successor) or lane.study is not study:
            raise PermissionError("Different panel session.")
        return lane

    def close(self) -> None:
        """Drain admitted work before closing its session and database."""
        if self.panel is not None:
            self.panel.close()
        self._pickup.stop.set()
        self._comparisons.shutdown(wait=True)

    @contextmanager
    def _open(self) -> Iterator[Responses]:
        client = self.client()
        try:
            if not isinstance(client, OpenAI) or client.max_retries != 0:
                raise PermissionError("Unapproved model transport.")
            yield Responses(client)
        finally:
            close = getattr(client, "close", None)
            if not callable(close):
                raise RuntimeError("Cannot close model transport.")
            close()

    def bind(
        self,
        owner: UUID,
        session: UUID,
        authorize: Callable[[], None],
        cancelled: Callable[[], bool],
    ) -> Study:
        config = self.config
        if (
            not owner.int
            or not session.int
            or not self.trial.int
            or cancelled()
            or self.resources.synthetic
            or self.resources.transport_factory is not None
        ):
            raise PermissionError("No protected study.")

        def identity() -> Identity:
            authorize()
            return Identity(owner, session, self.trial, config.release)

        runtime = Runtime(
            identity,
            lambda: None if cancelled() else config.pin,
            None,
            self.factory,
            calibrated_cost_policy(),
            self.clock,
            False,
            repair=config.repair,
        )
        link = self.continuation
        if link is not None and not _native(self.resources):
            raise PermissionError("Unrelated study resources.")
        return runtime.bind(
            config.manifest,
            config.registration,
            review=link.review if link else None,
        )

    def locate(
        self,
        owner: UUID,
        session: UUID,
        authorize: Callable[[], None],
        cancelled: Callable[[], bool],
    ) -> dict[str, object]:
        """An authenticated read, never an instruction to claim or collect."""
        absent: dict[str, object] = {"found": False}
        if not isinstance(self.continuation, Continuation):
            return absent
        with trace.step("binding"):
            study = self.bind(owner, session, authorize, cancelled)
            packet = study.bridge.registration
        if self.panel is not None:
            if self.panel.grant.preview is True:
                return absent
            progress = self.panel.progress(study.bridge, locate=True)
            trace.final_authorization(authorize)
            if cancelled():
                raise ReplyInterrupted("Disconnected panel lookup.")
            if progress is None or progress.get("lane") != 0:
                return absent
            if self.panel.durable_launch:
                return {"found": True, "registration": packet.seal, "panel": True}
            return {"found": True, "registration": packet.seal}
        if not comparison_queue(packet):
            return absent
        with trace.step("query"):
            status = study.bridge.apply("comparison_progress", None, None)
        trace.final_authorization(authorize)
        if cancelled():
            raise ReplyInterrupted("Disconnected comparison lookup.")
        if status in ("absent", "sealed"):
            return absent
        if type(status) is not str or status not in {
            "running",
            "observing",
            "resumable",
            "proposed",
            "approved",
            "unknown",
        }:
            raise PermissionError("Unconfirmed comparison lookup.")
        return {"found": True, "registration": packet.seal}

    def handle(
        self,
        command: Command,
        owner: UUID,
        session: UUID,
        authorize: Callable[[], None],
        cancelled: Callable[[], bool],
        *,
        pickup_until: datetime | None = None,
    ) -> dict[str, object]:
        if (command.action == "resume") != (pickup_until is not None):
            raise PermissionError("No independent comparison pickup.")
        if command.action == "release":
            raise PermissionError("No reconciliation during study execution.")
        if self.config.repair is not None and (
            command.action in {"stage", "register"}
            or (command.action == "enter" and command.lane == "1")
            or (
                isinstance(self.config.repair, ThirdRepair)
                and command.action == "enter"
                and command.lane != "0"
            )
        ):
            raise PermissionError("Repair cannot issue an enrollment.")
        if self.panel is not None and (
            command.registration != self.panel.grant.seal
            or command.action not in ("stage", "register", "read", "enter", "advance")
            or (command.action == "enter" and command.lane != "0")
        ):
            with trace.step("binding"):
                raise PermissionError("Wrong panel operation.")
        if self.panel is not None and self.panel.grant.preview is True:
            from game_market_intel.services.experiment_panel_admission import (
                PanelPreviewError,
                preview,
            )

            if command.action != "read" or not self._preview.acquire(blocking=False):
                raise PermissionError("Only an explicit sizing check is permitted.")
            try:
                started = self.clock()
                with trace.step("binding"):
                    preview_lane = self._panel_lane(
                        owner, session, authorize, cancelled
                    )
                report, until = preview(preview_lane, self.panel.grant, started=started)
                with trace.step("final_authorization"):
                    authorize()
                    if cancelled():
                        raise ReplyInterrupted("Disconnected preflight.")
                    finished = self.clock()
                    trace.preview_remaining(finished)
                    if not started <= finished < until:
                        raise PanelPreviewError("deadline") from TimeoutError()
                emit = BffResearchObservation().panel_preview
                if report.summary is None:
                    emit(report.candidates, report.largest, report.limit)
                else:
                    emit(
                        report.candidates, report.largest, report.limit, report.summary
                    )
                return {"status": "previewed"}
            finally:
                self._preview.release()
        launch_until = None
        if (
            self.panel is not None
            and self.panel.durable_launch
            and command.action == "advance"
        ):
            from game_market_intel.authentication.business_session import (
                current_authorization,
            )

            original = current_authorization()
            if original is None or (original.owner, original.session) != (
                owner,
                session,
            ):
                raise PermissionError("No launch session.")
            launch_until = original.admission_deadline
        transfer = None
        if (
            self.panel is None
            and command.action in ("advance", "resume")
            and isinstance(self.continuation, Continuation)
        ):
            transfer = ComparisonRequest(
                owner,
                session,
                self.clock,
                self._comparisons,
                _study_checks,
                (authorize, cancelled),
                self._schedule_pickup if command.action == "advance" else None,
            )
        with trace.step("binding"):
            study = self.bind(
                owner,
                session,
                transfer.authorize if transfer else authorize,
                transfer.cancelled if transfer else cancelled,
            )
        if self.panel is not None and command.action == "read":
            pending = self.panel.progress(study.bridge)
            if pending is not None:
                trace.final_authorization(authorize)
                if cancelled():
                    raise ReplyInterrupted("Disconnected panel query.")
                return pending
        if command.action in ("progress", "resume"):
            if (
                not isinstance(self.continuation, Continuation)
                or command.registration != study.bridge.registration.seal
                or command.ticket is None
                or command.expected is None
            ):
                raise PermissionError("Wrong comparison task.")
            status = self.control.progress(study, command.ticket, command.expected)
            trace.final_authorization(authorize)
            if cancelled():
                raise ReplyInterrupted("Request disconnected.")
            if command.action == "progress":
                return dict(
                    status=status, ticket=str(command.ticket), cursor=command.expected
                )
            if transfer is None or status != "resumable":
                raise ComparisonNotReady("No recoverable accepted comparison.")
            # This task predates the current HTTP request. Its original queue
            # identity has been verified before any new lease can be acquired.
            transfer.resume(command.ticket, command.expected)
        # Only an existing, verified continuation can use a repair.
        result: View | str
        with _study_checks(command.action):
            if isinstance(self.continuation, Enrollment):
                # Startup data supports registration only. It says nothing
                # about a current claim, lease or independent worker review.
                result = self.control.enroll(study, command)
            elif (
                self.continuation is not None
                and self.continuation.enrollment is not None
                and (
                    command.action in {"stage", "register"}
                    or (command.action == "enter" and command.lane == "1")
                )
            ):
                result = self.control.enroll(study, command)
            elif self.continuation is None:
                result = self.control.execute(
                    study, command, resources=self.resources, client=self._open
                )
            else:
                link = study.bridge.registration.continuation
                if (
                    link is None
                    or command.registration != study.bridge.registration.seal
                ):
                    raise PermissionError("Wrong continuation command.")
                bound = self.continuation.channels(study)
                if self.panel is not None and not isinstance(bound, Successor):
                    raise PermissionError("No paired panel.")
                if bound is None:
                    result = self.control.enroll(study, command)
                elif isinstance(bound, Successor):
                    recovered = isinstance(
                        study.bridge.registration.dispatch_retry, str
                    )
                    if recovered and bound.study is not study:
                        raise PermissionError("Different recovery session.")
                    result = self.control.follow(
                        bound,
                        command,
                        self.resources,
                        self._open,
                        review_client=self.review_client,
                        panel=self.panel,
                        launch_until=launch_until,
                        handoff=transfer.handoff
                        if transfer and not recovered
                        else None,
                        pickup_until=pickup_until,
                        accepted=cancelled.accept
                        if recovered and isinstance(cancelled, AdvanceConnection)
                        else None,
                    )
                else:
                    lane = FirstLane(
                        study,
                        bound.gate,
                        bound.custody,
                        bound.inventory,
                        InlineResearchReportExecutor(),
                        self.resources,
                        self._open,
                    )
                    result = self.control.linked(lane, command)
        if command.action == "resume" and result == "accepted" and transfer:
            # The database fenced the claim before the pickup deadline.
            # Its worker now runs under the original queue authorization.
            trace.final_authorization(transfer.authorize)
        else:
            trace.final_authorization(authorize)
            if cancelled():
                # AdvanceConnection only returns true on an observed HTTP drop.
                if (
                    result == "recovering"
                    and self.panel is not None
                    and self.panel.durable_launch
                    and isinstance(cancelled, AdvanceConnection)
                ):
                    raise PanelReplyLost("Launch response unavailable.")
                raise ReplyInterrupted("Request disconnected.")
            if isinstance(cancelled, AdvanceConnection) and cancelled.disconnected():
                # Never release private output or report this as a denied step.
                # The next client must read the journal, not replay the command.
                raise StudyReplyLost("Study response unavailable.")
        if isinstance(result, View):
            progress: dict[str, object] = dict(
                status=result.phase,
                lane=result.lane,
                ticket=str(result.ticket) if result.ticket else None,
                cursor=result.cursor,
                head=result.head,
                contacts=result.contacts,
            )
            if result.phase == "enter" and result.planned is not None:
                progress["planned"] = str(result.planned)
            if result.phase == "inventory" and result.review is not None:
                progress["review"] = result.review
                # _fresh_view verified the references against the registration.
                # Contacts count only this window, excluding all inherited work.
                if result.lane == 2 and study.bridge.registration.comparison:
                    progress["inherited"] = len(study.bridge.registration.second_prefix)
            if result.collection is not None:
                progress["collection"] = result.collection
            if result.panel is not None:
                progress["panel"] = result.panel
            if result.phase == "complete":
                progress["subjects"] = len(study.bridge.registration.targets)
            return progress
        if result in ("accepted", "recovering"):
            return dict(
                status=result, ticket=str(command.ticket), cursor=command.expected
            )
        return {"status": result}


def _timing_supported(packet: Registration, profiles: set[str]) -> bool:
    link = packet.continuation
    recovered = isinstance(packet.dispatch_retry, str)
    registered = isinstance(packet.registered_retry, str)
    operator = isinstance(packet.operator_retry, str)
    seal = isinstance(packet.seal_retry, str)
    third = isinstance(packet.third, SettledComparison)
    if seal and packet.third is not None and not third:
        return False
    frozen = packet.frozen is not None
    protocol = packet.order.rules.review_protocol
    if (protocol == PROTOCOL) != (profiles == {PANEL_PROFILE}):
        return False
    if (protocol == COMBINED) != (profiles == {COMBINED_PROFILE}):
        return False
    if (protocol == CHOICE) != (profiles in ({CHOICE_PROFILE}, *_EXECUTION_PROFILES)):
        return False
    if (protocol == CITATION) != (
        profiles in ({CITATION_PROFILE}, {REPLACEMENT_PROFILE})
    ):
        return False
    if (protocol == ORDERED) != (profiles == {ORDERED_PROFILE}):
        return False
    if frozen != (profiles in ({FROZEN_SEGMENTS_PROFILE}, *_PANEL_PROFILES)):
        return False
    if third != (profiles == {THIRD_RECOVERY_PROFILE} or frozen):
        return False
    if seal != (profiles == {SEAL_RECOVERY_PROFILE} or third):
        return False
    if operator != (profiles == {OPERATOR_RECOVERY_PROFILE} or seal):
        return False
    if registered != (profiles in _REGISTERED_PROFILES):
        return False
    if registered and not recovered:
        return False
    if recovered != (profiles == {DISPATCH_RECOVERY_PROFILE} or registered):
        return False
    if recovered and (
        link is None
        or link.lookup_retry is None
        or link.lookup_retry.citation_retry is None
    ):
        return False
    if link is not None and link.lookup_retry is not None:
        retry = link.lookup_retry
        if profiles not in _LOOKUP_PROFILES or link.sealed is None:
            return False
        if retry.observer is not None and profiles not in _OBSERVER_PROFILES:
            return False
        if retry.citation_retry is not None and retry.comparison is None:
            return False
        if retry.comparison is not None:
            allowed = (
                _REGISTERED_PROFILES
                if registered
                else ({DISPATCH_RECOVERY_PROFILE},)
                if recovered
                else ({CITATION_RECOVERY_PROFILE},)
                if retry.citation_retry is not None
                else ({COMPARISON_RESUME_PROFILE},)
            )
            if retry.observer is None or profiles not in allowed:
                return False
    if link is not None and link.sealed is not None:
        if profiles not in _SEALED_PROFILES or link.recheck is None:
            return False
    if link is not None and link.recheck is not None:
        if profiles not in _SCOPED_PROFILES or link.recovery is None:
            return False
    recovery_profiles = ({KEY_ORDER_PROFILE}, *_SCOPED_PROFILES)
    if link is not None and link.recovery is not None:
        if profiles not in recovery_profiles or link.review is None:
            return False
    if link is not None and link.review is not None:
        return (
            profiles in ({REVIEW_TRANSFER_PROFILE}, *recovery_profiles)
            and link.draft is not None
            and link.acquisition_seconds == 180
        )
    if link is not None and link.draft is not None:
        return profiles in _DRAFT_PROFILES and link.acquisition_seconds is not None
    return (
        link is None
        or link.acquisition_seconds is None
        or profiles in ({ACQUISITION_PROFILE}, *_DRAFT_PROFILES)
    )


def _repair_profile(repair: Association) -> str:
    if isinstance(repair, ThirdRepair):
        return THIRD_RECOVERY_PROFILE
    return KEY_ORDER_PROFILE if isinstance(repair, InventoryRepair) else REVISIT_PROFILE


def configured_host(
    config: Deployment,
    *,
    profiles: set[str],
    trial: UUID,
    factory: Factory,
    clock: Callable[[], datetime],
    keys: JointKeySource,
    client: Callable[[], OpenAIClient],
    continuation: Continuation | None,
    review_client: Client | None = None,
) -> Host | Reconciliation | None:
    """Select the pinned source route before discovering any credentials."""
    if config.clearance is not None:
        if (
            profiles != {REVISIT_PROFILE}
            or continuation is not None
            or config.manifest
            or config.registration
            or config.repair is not None
        ):
            return None
        try:
            config.clearance.require(config.pin, config.release, trial, clock())
        except (ValueError, PermissionError):
            return None
        return Reconciliation(
            config.clearance, config.pin, config.release, trial, factory, clock
        )
    try:
        manifest = Manifest.read(
            config.manifest, expected=config.manifest_pin, repair=config.repair
        )
        mandate = manifest.mandate
        issuer = config.repair.issuer if config.repair else config.release
        packet = Registration.restore(
            config.registration,
            seal=mandate.seal,
            owner=mandate.owner,
            trial=trial,
            deployment=issuer,
            scope=mandate.scope,
        )
        if config.repair is not None:
            if (
                profiles != {_repair_profile(config.repair)}
                or manifest.cited is None
                or continuation is not None
            ):
                return None
            config.repair.current(packet, config.release, clock())
            if isinstance(config.repair, ThirdRepair):
                manifest.verify_third_repair(packet, config.repair)
        manifest.verify_frozen(packet)
        selected = continuation or manifest.enrollment
        if (
            trial != mandate.trial
            or issuer != mandate.deployment
            or not _timing_supported(packet, profiles)
            or (packet.continuation is None) != (selected is None)
        ):
            return None
        if selected is not None:
            if profiles not in _CONTINUATION_PROFILES or manifest.recovery is not None:
                return None
            if manifest.enrollment is not None:
                sources = manifest.enrollment.review(packet)
        if manifest.cited is not None:
            data = manifest.cited
            if (
                profiles not in _CITED_PROFILES
                or continuation is not None
                or manifest.enrollment is None
                or data.use.synthetic
                or any(t.synthetic for t in data.terms)
            ):
                return None
            if manifest.panel is None:
                data.route(packet, sources)
            selected = _cited(manifest.enrollment, data)
    except (ValueError, PermissionError):
        return None
    return host_if_adopted(
        config,
        profiles=profiles,
        trial=trial,
        factory=factory,
        clock=clock,
        resources=study_resources(keys, selected),
        client=client,
        continuation=selected,
        review_client=review_client,
    )


def host_if_adopted(
    config: Deployment | None,
    *,
    profiles: set[str],
    trial: UUID,
    factory: Factory,
    clock: Callable[[], datetime],
    resources: JointCollectorResources,
    client: Callable[[], OpenAIClient],
    continuation: Continuation | Enrollment | None = None,
    review_client: Client | None = None,
) -> Host | None:
    if config is None:
        return None
    try:
        packet = Registration.model_validate_json(config.registration)
    except ValueError:
        return None
    if not _timing_supported(packet, profiles) or (packet.continuation is None) != (
        continuation is None
    ):
        return None
    if config.repair is not None and (
        profiles != {_repair_profile(config.repair)}
        or not isinstance(continuation, Continuation)
    ):
        return None
    runner = None
    if profiles in _PANEL_PROFILES:
        if (
            config.clearance is not None
            or config.repair is not None
            or review_client is None
            or not isinstance(continuation, Continuation)
            or packet.trial != trial
        ):
            return None
        try:
            approved = Manifest.read(config.manifest, expected=config.pin)
            approved.verify_frozen(packet)
            grant = approved.panel
            if (
                grant is None
                or grant.inline != (profiles == {INLINE_PROFILE})
                or grant.blocks != (profiles in ({BLOCKS_PROFILE}, {RENEWED_PROFILE}))
                or grant.renewed != (profiles == {RENEWED_PROFILE})
                or not grant.accepts_profile(
                    replacement=profiles == {REPLACEMENT_PROFILE},
                    choice=profiles == {CHOICE_PROFILE},
                    execution=profiles in _EXECUTION_PROFILES,
                )
                or approved.cited is None
                or approved.cited.following is None
                or approved.enrollment is None
                or approved.enrollment != continuation.enrollment
            ):
                return None
            if profiles in _EXECUTION_PROFILES:
                from .bff_study_panel import check_panel_transport

                check_panel_transport()
            runner = PanelRuntime(
                grant,
                packet,
                grant.queue(packet, config.release),
                clock,
                durable_launch=profiles in _DURABLE_PROFILES,
            )
            continuation = _cited(approved.enrollment, approved.cited)
        except (ValueError, PermissionError):
            return None
    if isinstance(continuation, Enrollment) or isinstance(config.repair, ThirdRepair):
        try:
            manifest = Manifest.read(
                config.manifest, expected=config.manifest_pin, repair=config.repair
            )
            manifest.verify_frozen(packet)
            if manifest.recovery is not None:
                return None
            if isinstance(config.repair, ThirdRepair):
                if (
                    not isinstance(continuation, Continuation)
                    or manifest.enrollment is None
                    or manifest.enrollment != continuation.enrollment
                    or manifest.cited is None
                    or packet.trial != trial
                ):
                    return None
                config.repair.current(packet, config.release, clock())
                manifest.verify_third_repair(packet, config.repair)
                continuation = _cited(manifest.enrollment, manifest.cited)
            elif manifest.enrollment != continuation:
                return None
        except (ValueError, PermissionError):
            return None
    if continuation is not None:
        if (
            profiles not in _CONTINUATION_PROFILES
            or not trial.int
            or resources.synthetic
            or resources.transport_factory is not None
            or not _native(resources)
        ):
            return None
        return Host(
            config,
            trial,
            factory,
            clock,
            resources,
            client,
            continuation,
            review_client,
            runner,
        )
    if (
        profiles
        not in (
            {PROFILE},
            {LOOKUP_PROFILE},
            {PROVIDER_PROFILE},
            {SEARCH_PROFILE},
            {PRODUCT_PROFILE},
            {STANDING_PROFILE},
            {DISPOSITION_PROFILE},
            {INTAKE_PROFILE},
            {CONTINUATION_PROFILE},
            *_CONTINUATION_PROFILES,
        )
        or not trial.int
        or resources.synthetic
        or resources.transport_factory is not None
        or resources.configured_streams != REQUIRED
        or resources.igdb_credentials is None
        or resources.itad_key is None
    ):
        return None
    return Host(config, trial, factory, clock, resources, client)
