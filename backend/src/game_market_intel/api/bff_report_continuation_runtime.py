"""Seven-family continuations over the exact direct/history/auth resource graph."""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from threading import Lock
from typing import cast
from uuid import UUID

from game_market_intel.api.bff_direct_research_models import (
    DirectFamily,
    JointInsufficientData,
    ResearchWarning,
    WarningCode,
    validate_capture_budgets,
    validate_direct_result,
)
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    PreparedDirectReport,
)
from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_report_history_models import report_summary
from game_market_intel.api.igdb_steam_player_feedback_report import (
    player_feedback_current_response_warnings,
)
from game_market_intel.api.igdb_steam_player_feedback_user_page import (
    player_feedback_browser_report_run_data,
)
from game_market_intel.api.igdb_steam_store_user_page import (
    steam_browser_report_run_data,
)
from game_market_intel.api.report_history import automatic_report_history_save_request
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
)
from game_market_intel.research_reports.joint_access import (
    JointSteamAccessRequired,
    SteamAccessDecision,
)
from game_market_intel.research_reports.joint_contract import JointDescriptor, JointStop
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.published_results import (
    OPERATION_REPORT_FAMILY,
    AutomaticReportHistoryLineageRequest,
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AUTOMATIC_REPORT_REGENERATION_DESCRIPTOR_ADAPTER,
    AutomaticReportRegenerationDescriptor,
    IgdbGameProfileRegenerationDescriptor,
    IgdbItadPriceSnapshotDescriptor,
    IgdbOpenCriticDescriptor,
    regeneration_scope_sha256,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.services.owned_report_continuations import (
    ContinuationUnavailable,
    OwnedContinuationFlow,
    OwnedReportContinuationRegistry,
)
from game_market_intel.services.report_regeneration_descriptors import (
    build_igdb_steam_player_feedback_browser_descriptor,
    build_igdb_steam_store_browser_descriptor,
)
from game_market_intel.services.report_regeneration_intents import (
    RegenerationIntentBinding,
    execution_kind_for_operation,
)
from game_market_intel.services.report_regeneration_requests import (
    request_from_regeneration_descriptor,
)
from game_market_intel.services.selected_igdb_steam_browser_research_report import (
    SelectedIgdbSteamBrowserResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_browser_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportService,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserResearchComposite,
    SteamBrowserSubmission,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceNotFoundError,
    PersistenceValidationError,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportRegenerationUnavailableError,
    OwnedAutomaticReportSummary,
)

_DIRECT_FAMILIES: dict[str, DirectFamily] = {
    "research_report_igdb_game_profile_run": "igdb",
    "research_report_wikidata_game_profile_run": "wikidata",
    "research_report_igdb_wikidata_game_profile_run": "combined",
    "research_report_igdb_steam_store_profile_run": "steam",
    "research_report_igdb_steam_store_player_feedback_run": "feedback",
    "research_report_igdb_itad_price_snapshot_run": "igdb_itad_price_snapshot",
    "research_report_igdb_opencritic_critic_evidence_run": (
        "igdb_opencritic_critic_evidence"
    ),
    "research_report_joint_game_evidence_run": "joint_game_evidence",
}


@dataclass(frozen=True, slots=True, init=False, repr=False)
class BffReportContinuationRuntime:
    direct: BffDirectResearchRuntime
    registry: OwnedReportContinuationRegistry
    _utc_clock: Callable[[], datetime]
    _saved_parent_lock: Lock
    _saved_parent_consumed: bool
    _closed: bool

    def __init__(self) -> None:
        raise ValueError("Use the explicit continuation runtime builder.")

    def __repr__(self) -> str:
        return "BffReportContinuationRuntime()"

    def require_available(self) -> None:
        if self._closed or self.direct.continuations is not self.registry:
            raise RuntimeError("Continuation runtime is unavailable.")
        self.direct.require_available()

    async def aclose(self) -> None:
        if not self._closed:
            self.registry.close()
            object.__setattr__(self.direct, "continuations", None)
            object.__setattr__(self, "_closed", True)

    def read_parent(
        self,
        owner: UUID,
        parent_id: str,
    ) -> tuple[RegenerationIntentBinding, OwnedAutomaticReportSummary]:
        try:
            context = self.direct.history.reports.read_regeneration_context(
                owner, parent_id
            )
            summary = context.report
            report_summary(summary, owner)
            descriptor = AUTOMATIC_REPORT_REGENERATION_DESCRIPTOR_ADAPTER.validate_json(
                context.regeneration_descriptor_json, strict=True
            )
            if (
                summary.owner_user_id != owner
                or summary.report_id != parent_id
                or context.operation != summary.operation
                or context.report_family != summary.report_family
                or descriptor.operation != context.operation
                or descriptor.report_family != context.report_family
                or OPERATION_REPORT_FAMILY[descriptor.operation]
                != descriptor.report_family
                or regeneration_scope_sha256(descriptor) != context.scope_sha256
            ):
                raise ContinuationUnavailable()
            selected_request = request_from_regeneration_descriptor(descriptor)
            gate = self._parent_gate(owner, descriptor)
            if gate is not None:
                from game_market_intel.research_reports.cost_policy import (
                    ResearchCostUnavailable,
                )

                config = gate.config
                joint = isinstance(descriptor, JointDescriptor)
                if isinstance(descriptor, JointDescriptor):
                    now = self._utc_clock()
                    if (
                        config.mode != "joint_selected"
                        or config.joint is None
                        or config.joint.one_root is not None
                        or descriptor.scope != config.joint.scope
                        or context.lineage_version != 2
                        or type(now) is not datetime
                        or now.tzinfo is not UTC
                        or not summary.generated_at <= summary.saved_at <= now
                    ):
                        raise ContinuationUnavailable()
                try:
                    families: dict[str, str] = {
                        **_DIRECT_FAMILIES,
                        "research_report_igdb_steam_store_browser_page_run": (
                            "steam_browser"
                        ),
                        "research_report_igdb_steam_store_player_feedback_browser_page_run": (  # noqa: E501
                            "feedback_browser"
                        ),
                    }
                    family = families[descriptor.operation]
                    gate.select(owner, family, selected_request)
                except (ResearchCostUnavailable, KeyError):
                    raise ContinuationUnavailable() from None
                if (
                    (
                        config.mode == "igdb_only"
                        and type(descriptor)
                        is not IgdbGameProfileRegenerationDescriptor
                    )
                    or owner != config.owner
                    or (
                        not joint
                        and (
                            summary.parent_report_id is not None
                            or summary.root_report_id != summary.report_id
                            or summary.generation_number != 0
                        )
                    )
                    or config.starts_at is None
                    or config.ends_at is None
                ):
                    raise ContinuationUnavailable()
                saved = config.saved_parent
                if saved is not None and saved.report_id == parent_id:
                    now = self._utc_clock()
                    if (
                        config.mode != "itad_price_selected"
                        or type(descriptor) is not IgdbItadPriceSnapshotDescriptor
                        or descriptor.binding.igdb_id != config.igdb_id
                        or descriptor.binding.steam_app_id != config.steam_app_id
                        or descriptor.binding.selection_revision != config.itad_revision
                        or context.lineage_version != 2
                        or context.refinement_kind != "initial"
                        or context.scope_sha256 != saved.scope_sha256
                        or context.json_sha256 != saved.json_sha256
                        or context.markdown_sha256 != saved.markdown_sha256
                        or type(now) is not datetime
                        or now.tzinfo is not UTC
                        or not summary.generated_at <= summary.saved_at <= now
                    ):
                        raise ContinuationUnavailable()
                elif not joint and (
                    not config.starts_at <= summary.generated_at < config.ends_at
                    or not config.starts_at <= summary.saved_at < config.ends_at
                ):
                    raise ContinuationUnavailable()
            kind, capability = execution_kind_for_operation(descriptor.operation)
            return RegenerationIntentBinding(
                parent_id,
                summary.research_object_id,
                summary.research_object_title,
                descriptor.operation,
                descriptor.report_family,
                descriptor,
                context.scope_sha256,
                kind,
                capability,
            ), summary
        except (
            PersistenceNotFoundError,
            AutomaticReportRegenerationUnavailableError,
            PersistenceValidationError,
            ValueError,
            KeyError,
        ):
            raise ContinuationUnavailable() from None

    def check_parent(
        self,
        owner: UUID,
        binding: RegenerationIntentBinding,
    ) -> OwnedAutomaticReportSummary:
        current, summary = self.read_parent(owner, binding.parent_report_id)
        if current != binding:
            raise ContinuationUnavailable()
        return summary

    def _uses_saved_parent(self, binding: RegenerationIntentBinding) -> bool:
        gate = self.direct.controlled_research
        saved = None if gate is None else gate.config.saved_parent
        return (
            gate is not None
            and gate.config.mode == "itad_price_selected"
            and saved is not None
            and saved.report_id == binding.parent_report_id
        )

    def _parent_gate(
        self, owner: UUID, descriptor: AutomaticReportRegenerationDescriptor
    ) -> ControlledResearchAdmission | None:
        trial = self.direct._trial
        if trial is None:
            return self.direct.controlled_research
        if not isinstance(descriptor, JointDescriptor):
            raise ContinuationUnavailable()
        request = selection_for_scope(descriptor.scope)
        try:
            gate = trial.controlled_for_selection(owner, request)
        except JointStop:
            raise ContinuationUnavailable() from None
        if gate.config.joint is None or descriptor.scope != gate.config.joint.scope:
            raise ContinuationUnavailable()
        return gate

    def check_parent_access(
        self, owner: UUID, session: UUID, binding: RegenerationIntentBinding
    ) -> None:
        """Called after validated parent reading; never creates a root receipt."""
        gate = self._parent_gate(owner, binding.regeneration_descriptor)
        if gate is None:
            return
        gate.check_window(owner, paid=True)
        if gate.config.mode == "joint_selected":
            descriptor = binding.regeneration_descriptor
            if (
                gate.config.joint is None
                or gate.config.joint.one_root is not None
                or not isinstance(descriptor, JointDescriptor)
                or descriptor.steam_supplement is not None
                or descriptor.scope != gate.config.joint.scope
            ):
                raise ContinuationUnavailable()
            # The freshly read owner-scoped PG parent is durable authority.
            # Run admission rechecks the current manifest, grants and R5 proof.
            return
        if self._uses_saved_parent(binding):
            with self._saved_parent_lock:
                if self._saved_parent_consumed:
                    raise ContinuationUnavailable()
        else:
            gate.check_parent(
                owner, session, binding.parent_report_id, binding.scope_sha256
            )

    async def generate_direct(
        self,
        flow: OwnedContinuationFlow,
        *,
        steam_access_decision: SteamAccessDecision | None = None,
    ) -> PreparedDirectReport | JointInsufficientData | JointSteamAccessRequired:
        self.require_available()
        binding = flow.binding
        if (
            binding is None
            or flow.state != "claimed"
            or binding.execution_kind != "direct"
        ):
            raise ContinuationUnavailable()
        request = request_from_regeneration_descriptor(binding.regeneration_descriptor)
        gate = self.direct.controlled_research
        if gate is not None:
            if flow.owner is None or flow.session is None:
                raise ContinuationUnavailable()
            self.registry.require_claimed(flow)
            await await_worker(
                partial(self.check_parent_access, flow.owner, flow.session, binding)
            )
            if self._uses_saved_parent(binding):
                # Fresh, owner-scoped validation closes its read transaction first.
                await await_worker(partial(self.check_parent, flow.owner, binding))
                await await_worker(
                    partial(self.direct.history.reports.require_capacity, flow.owner)
                )
                # One execution attempt for this resource graph, across all intents
                # and sessions. No IO under this lock and no refund after failure.
                with self._saved_parent_lock:
                    gate.check_window(flow.owner, paid=True)
                    self.registry.require_claimed(flow)
                    if self._saved_parent_consumed:
                        raise ContinuationUnavailable()
                    object.__setattr__(self, "_saved_parent_consumed", True)
        if isinstance(request, SteamBrowserResearchComposite):
            raise ContinuationUnavailable()

        descriptor = binding.regeneration_descriptor
        if steam_access_decision is not None and not isinstance(
            descriptor, JointDescriptor
        ):
            raise ContinuationUnavailable()
        prepared = await self.direct.generate(
            _DIRECT_FAMILIES[binding.generation_operation],
            request,
            owner=flow.owner,
            expected_itad_binding=(
                descriptor.binding
                if type(descriptor) is IgdbItadPriceSnapshotDescriptor
                else None
            ),
            expected_opencritic_binding=(
                descriptor.binding
                if type(descriptor) is IgdbOpenCriticDescriptor
                else None
            ),
            steam_access_decision=steam_access_decision,
            report_language=(
                descriptor.report_language
                if isinstance(descriptor, JointDescriptor)
                else None
            ),
        )
        if isinstance(prepared, (JointInsufficientData, JointSteamAccessRequired)):
            return prepared
        return self.prepare_child(prepared, binding)

    @staticmethod
    def prepare_child(
        prepared: PreparedDirectReport,
        binding: RegenerationIntentBinding,
    ) -> PreparedDirectReport:
        if (
            prepared.save_request.regeneration_descriptor
            != binding.regeneration_descriptor
            or prepared.result.operation != binding.generation_operation
            or prepared.save_request.operation_metadata.report_family
            != binding.report_family
        ):
            raise ContinuationUnavailable()
        lineage = AutomaticReportHistoryLineageRequest(
            refinement_kind="rerun_same_scope",
            parent_report_id=binding.parent_report_id,
            refinement_note=None,
        )
        if isinstance(binding.regeneration_descriptor, JointDescriptor):
            request = AutomaticReportHistorySaveRequest.model_validate_json(
                prepared.save_request.model_copy(
                    update={"lineage": lineage},
                ).model_dump_json(),
                strict=True,
            )
        else:
            request = automatic_report_history_save_request(
                prepared.result.model_dump(mode="json"),
                binding.regeneration_descriptor,
                lineage=lineage,
            )
        publication = prepare_automatic_report_publication(request)
        if publication.scope_sha256 != binding.scope_sha256:
            raise ContinuationUnavailable()
        return PreparedDirectReport(prepared.result, request, prepared.warnings)

    async def generate_browser(
        self,
        flow: OwnedContinuationFlow,
        submission: SteamBrowserSubmission,
        page_html: str,
    ) -> PreparedDirectReport:
        self.require_available()
        gate = self.direct.controlled_research
        execution = None
        family = {
            "steam_store_profile": "steam_browser",
            "player_feedback": "feedback_browser",
        }.get(flow.capability or "")
        if gate is not None:
            self.registry.require_claimed(flow)
            if (
                flow.owner is None
                or flow.session is None
                or family is None
                or flow.composite != submission.composite
                or flow.handoff is None
                or not self.registry.owns_handoff(flow.handoff)
            ):
                raise ContinuationUnavailable()
            if flow.binding is not None:
                gate.check_parent(
                    flow.owner,
                    flow.session,
                    flow.binding.parent_report_id,
                    flow.binding.scope_sha256,
                )
            execution = gate.select(flow.owner, family, submission.composite)
        async with self.direct.paid(flow.owner, execution) as bounded:
            if gate is not None:
                assert family is not None
                gate.check_selection(execution, family, submission.composite)
            return await self._generate_browser(bounded, flow, submission, page_html)

    async def _generate_browser(
        self,
        direct: BffDirectResearchRuntime,
        flow: OwnedContinuationFlow,
        submission: SteamBrowserSubmission,
        page_html: str,
    ) -> PreparedDirectReport:
        self.require_available()
        coordinator = flow.handoff
        if (
            flow.state != "claimed"
            or coordinator is None
            or flow.composite != submission.composite
            or flow.capability not in ("steam_store_profile", "player_feedback")
        ):
            raise ContinuationUnavailable()
        # The execution-scoped facade carries the durable model permit owner.
        settings = copy.deepcopy(direct._settings)
        warnings: tuple[ResearchWarning, ...] = ()
        descriptor: AutomaticReportRegenerationDescriptor
        if flow.capability == "steam_store_profile":
            base = SelectedIgdbSteamResearchReportService(
                direct._igdb,
                direct._steam,
                settings,
                openai_client=direct._client,
                provider_factory=direct._steam_providers,
                executor=direct._executor,
                handoff_coordinator=coordinator,
            )
            service = SelectedIgdbSteamBrowserResearchReportService(
                direct._igdb,
                coordinator,
                base.preflight_providers,
                Lock(),
                utc_clock=self._utc_clock,
                executor=direct._executor,
            )
            result = await service.run(submission, page_html)
            data = steam_browser_report_run_data(submission, result)
            descriptor = build_igdb_steam_store_browser_descriptor(submission.composite)
            public = validate_direct_result(data, "steam_browser")
        else:
            feedback = SelectedIgdbSteamPlayerFeedbackResearchReportService(
                direct._igdb,
                direct._steam,
                direct._reviews,
                settings,
                openai_client=direct._client,
                provider_factory=direct._feedback_providers,
                executor=direct._executor,
                handoff_coordinator=coordinator,
            )
            browser = SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService(
                direct._igdb,
                coordinator,
                feedback,
                Lock(),
                utc_clock=self._utc_clock,
            )
            feedback_result = await browser.run(submission, page_html)
            data = player_feedback_browser_report_run_data(submission, feedback_result)
            descriptor = build_igdb_steam_player_feedback_browser_descriptor(
                submission.composite
            )
            public = validate_direct_result(data, "feedback_browser")
            warnings = tuple(
                ResearchWarning(code=cast(WarningCode, code), message=message)
                for code, message in player_feedback_current_response_warnings(
                    feedback_result
                )
            )
        request = automatic_report_history_save_request(data, descriptor)
        prepare_automatic_report_publication(request)
        validate_capture_budgets(public, warnings)
        prepared = PreparedDirectReport(public, request, warnings)
        if flow.purpose == "regeneration":
            if flow.binding is None:
                raise ContinuationUnavailable()
            return self.prepare_child(prepared, flow.binding)
        return prepared


def build_report_continuation_runtime(
    direct: BffDirectResearchRuntime,
    *,
    monotonic_clock: Callable[[], float],
    utc_clock: Callable[[], datetime],
) -> BffReportContinuationRuntime:
    if type(direct) is not BffDirectResearchRuntime or direct.continuations is not None:
        raise ValueError("Continuation resource ownership is invalid.")
    direct.require_available()
    registry = OwnedReportContinuationRegistry(
        monotonic_clock=monotonic_clock, utc_clock=utc_clock
    )
    runtime = object.__new__(BffReportContinuationRuntime)
    object.__setattr__(runtime, "direct", direct)
    object.__setattr__(runtime, "registry", registry)
    object.__setattr__(runtime, "_utc_clock", utc_clock)
    object.__setattr__(runtime, "_saved_parent_lock", Lock())
    object.__setattr__(runtime, "_saved_parent_consumed", False)
    object.__setattr__(runtime, "_closed", False)
    object.__setattr__(direct, "continuations", registry)
    runtime.require_available()
    return runtime
