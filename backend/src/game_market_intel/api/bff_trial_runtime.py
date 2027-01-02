"""Authorized game selection followed by the existing joint generation pipeline."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from functools import partial
from threading import Event
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.api import bff_standing_name as names
from game_market_intel.api.bff_bundle_edition_identity import (
    BundleEditionIdentityAdapter,
)
from game_market_intel.api.bff_bundle_identity import SingleGameBundleAdapter
from game_market_intel.api.bff_http_common import await_owned, await_worker
from game_market_intel.api.bff_identity_session import IdentityDiscoverySession
from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.api.bff_joint_identity import (
    JointIdentityData,
    JointSteamCandidate,
)
from game_market_intel.api.bff_private_identity import selected_wikidata_binding
from game_market_intel.api.bff_provider_search import AuthorizedSearch
from game_market_intel.api.bff_provider_window import Discovery
from game_market_intel.api.bff_report_history_runtime import (
    BffReportHistoryRuntime,
)
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.bff_search_admission import Gate
from game_market_intel.api.bff_selected_product_identity import (
    SelectedProductIdentityAdapter,
)
from game_market_intel.api.bff_standing_connection import StandingConnection
from game_market_intel.api.bff_standing_preparation import Preparation
from game_market_intel.api.bff_standing_wait import WaitBudget
from game_market_intel.api.bff_trial_bindings import discover_bindings
from game_market_intel.api.bff_trial_identity import (
    IGDB_SOURCE_SECONDS,
    TrialIdentityTransport,
)
from game_market_intel.api.bff_trial_models import TrialSearchData
from game_market_intel.api.bff_trial_wikidata import TrialWikidataIdentityClient
from game_market_intel.config import AppSettings
from game_market_intel.identity.discovery_observation import emit_discovery
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.igdb import IgdbIdentityAdapter
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.identity.service import (
    IdentityResolverService,
    IdentityServiceError,
)
from game_market_intel.identity.transport import IdentityTransport
from game_market_intel.identity.wikidata import WikidataIdentityService
from game_market_intel.identity.wikidata_transport import WikidataIdentityClient
from game_market_intel.publication.preparation_visual import PreparedVisualDelivery
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.joint_access import (
    JointSteamAccessRequired,
    SteamAccessDecision,
)
from game_market_intel.research_reports.joint_configuration import (
    FAMILY,
    JointConfiguration,
)
from game_market_intel.research_reports.joint_contract import (
    BindingExclusion,
    JointBinding,
    JointIdentityManifest,
    JointMissing,
    JointStop,
)
from game_market_intel.research_reports.joint_selection import (
    JointSelection,
    NeutralTrialSelection,
    SelectedNeutralResearchRequest,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.steam_catalog_binding import (
    retain_steam_catalog_title,
)
from game_market_intel.research_reports.steam_edition import SteamEdition
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    ResearchTrialWindow,
    TrialSelection,
    TrialSelectionUnsupported,
    trial_scope,
)
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
    PreparedSteamSupplement,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_budgets import SEARCH_SCOPE_SECONDS
from game_market_intel.services.source_scheduler import SourcePurpose
from game_market_intel.storage.postgresql.joint_sources import JointSourceAdmission
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

if TYPE_CHECKING:
    from game_market_intel.api.bff_direct_research_models import JointInsufficientData
    from game_market_intel.api.bff_direct_research_runtime import (
        BffDirectResearchRuntime,
        PreparedDirectReport,
    )
    from game_market_intel.services.release_verification import SavedRelease
    from game_market_intel.storage.postgresql.unit_of_work import (
        PostgresqlAuthenticatedPersistenceUnitOfWork,
    )


def _post_offer_deadline(now: float, offer: float, task_left: float) -> float:
    """Combine the original deadlines once, after the last receiver check."""
    deadline, limit = min(
        (offer, "offer"),
        (now + SEARCH_SCOPE_SECONDS, "shared_source"),
        (now + task_left, "task"),
    )
    left = deadline - now
    if left <= IGDB_SOURCE_SECONDS:
        emit_discovery(
            {
                "search_stage": "post_offer_budget",
                "budget_limit": limit,
                "remaining_us": round(left * 1_000_000),
                "required_seconds": IGDB_SOURCE_SECONDS,
            }
        )
        raise JointStop("identity_admission")
    return deadline


@dataclass(frozen=True)
class BffTrialResearch:
    configuration: ResearchTrialConfiguration
    admission: ResearchTrialAdmission
    history: BffReportHistoryRuntime
    settings: AppSettings
    cost: ResearchCostAdmission
    sources: JointSourceAdmission
    resources: JointCollectorResources
    keys: JointKeySource
    identity_transport: IdentityTransport
    wikidata_identity: WikidataIdentityClient
    client: OpenAIClient
    clock: Callable[[], datetime]
    monotonic: Callable[[], float]
    observation: BffResearchObservation | None
    supplements: JointSteamSupplementRegistry
    artwork: PreparedVisualDelivery | None = None
    discovery_alias_enabled: bool = False
    source_gate: SourceAcquisitionGate = field(default_factory=SourceAcquisitionGate)
    reviewed_search: Discovery | None = None
    serial_search: Gate | StandingConnection | None = None
    saved_release: SavedRelease | None = None

    def require_owner(self, owner: UUID) -> None:
        if (
            self.configuration.version != "private-research-v2"
            and owner != self.configuration.owner_user_id
        ):
            raise JointStop("identity_admission")

    def identity(
        self,
        owner: UUID,
        *,
        adapter: IgdbIdentityAdapter | None = None,
        source_deadline: float | None = None,
        source_purpose: SourcePurpose = "prepare",
    ) -> IdentityDiscoverySession:
        return self._discovery(
            self._transport(owner), adapter, source_deadline, source_purpose
        )

    def _transport(self, owner: UUID) -> TrialIdentityTransport:
        self.require_owner(owner)
        return TrialIdentityTransport(
            self.admission,
            owner,
            self.identity_transport,
            isolate_provider_failures=self.configuration.version
            == "private-research-v2",
            source_gate=self.source_gate,
        )

    def _discovery(
        self,
        transport: TrialIdentityTransport,
        adapter: IgdbIdentityAdapter | None,
        source_deadline: float | None,
        source_purpose: SourcePurpose,
    ) -> IdentityDiscoverySession:
        return IdentityDiscoverySession(
            transport,
            IdentityResolverService(
                transport,
                self.keys.igdb() if self.keys.configured("igdb") else None,
                adapter=adapter,
                projection_error_observer=(
                    self.observation.identity_projection_rejected
                    if self.observation is not None
                    else None
                ),
                clock=self.monotonic,
                utc_clock=lambda: self.clock().timestamp(),
                source_scope=partial(
                    transport.source_scope,
                    "igdb",
                    deadline=source_deadline,
                    purpose=source_purpose,
                ),
            ),
        )

    async def search(
        self, owner: UUID, request: GameIdentityMatchResolveRequest
    ) -> TrialSearchData:
        # Once admitted, a browser disconnect must not abandon token issuance
        # or durable completion. Drain the existing bounded operation; discard
        # its result on cancellation. Provider timeouts and uncertainty still fail.
        waiting = Event()
        operation = partial(self._search_owned, owner, request, waiting)
        return await await_owned(
            operation
            if self.source_gate.scheduled
            else lambda: self.source_gate.identity(operation),
            on_cancel=waiting.set,
        )

    async def _search_owned(
        self,
        owner: UUID,
        request: GameIdentityMatchResolveRequest,
        abandoned: Event | None = None,
    ) -> TrialSearchData:
        self.require_owner(owner)
        scheduled = self.source_gate.scheduled
        before = asyncio.get_running_loop()
        submitted_at = names._now()
        started = before.time()
        source_deadline = started + SEARCH_SCOPE_SECONDS if scheduled else None
        window = await await_worker(partial(self.admission.window, owner, start=True))
        window.require_configuration(self.configuration)
        # Allocate the operation before submission, without admitting a discovery
        # run or binding either provider to the longer pre-admission wait.
        pending_transport = self._transport(owner)
        serial = self.serial_search
        handoff = None
        staged_permissions = None
        if (
            isinstance(serial, StandingConnection)
            and serial.intake
            and serial.covers(owner)
        ):
            if (
                self.reviewed_search is not None
                or not scheduled
                or not window.private_access
                or source_deadline is None
            ):
                raise JointStop("identity_admission")
            cancelled = abandoned if abandoned is not None else Event()
            waiting_for_offer = True

            remaining = WaitBudget(
                lambda: offer_deadline - before.time(),
                lambda: waiting_for_offer and cancelled.is_set(),
            )

            request = request.model_copy(deep=True)
            stage = "permissions"
            try:
                staged_permissions = await await_worker(
                    partial(self.admission.permissions, owner)
                )
                stage = "offer"
                wait_seconds = serial.name_wait_seconds(owner, request)
                extended = wait_seconds is not None
                offer_deadline = (
                    started + wait_seconds
                    if wait_seconds is not None
                    else source_deadline
                )
                handoff = await await_worker(
                    partial(
                        serial.stage,
                        owner,
                        self.configuration.trial_id,
                        pending_transport.operation,
                        request,
                        window,
                        staged_permissions,
                        remaining,
                        submitted_at=submitted_at if extended else None,
                    ),
                    on_cancel=cancelled.set,
                )
                # No browser, scheduler turn or pending database transaction
                # supplies authority. Recheck this login's original rights.
                stage = "permissions_recheck"
                if (
                    await await_worker(partial(self.admission.permissions, owner))
                    != staged_permissions
                ):
                    raise JointStop("identity_admission")
                stage = "source_budget"
                if remaining() <= IGDB_SOURCE_SECONDS:
                    raise JointStop("identity_admission")
                stage = "task_deadline"
                if (
                    names._now() + timedelta(seconds=IGDB_SOURCE_SECONDS)
                    >= handoff.task.job.deadline
                ):
                    raise JointStop("identity_admission")
                stage = "task_inactive"
                if not handoff.task.job.current():
                    raise JointStop("identity_admission")
                stage = "receiver_unavailable"
                if not handoff.receiver_available():
                    raise JointStop("identity_admission")
                stage = "handoff_binding"
                serial = replace(serial, pending=handoff)
            except asyncio.CancelledError:
                emit_discovery({"search_stage": "cancelled_before_admission"})
                raise
            except Exception:
                if cancelled.is_set():
                    emit_discovery({"search_stage": "cancelled_before_admission"})
                    raise asyncio.CancelledError() from None
                emit_discovery({"search_stage": stage, **remaining.detail()})
                raise JointStop("identity_admission") from None
            # From begin onwards the owned operation must drain, even when
            # the original caller is gone. No await between this and begin.
            waiting_for_offer = False
            if extended:
                # Pin once for admission, both providers and aliases. No source
                # inherits the offer window or resets the shared source clock.
                now = before.time()
                source_deadline = _post_offer_deadline(
                    now,
                    offer_deadline,
                    (handoff.task.job.deadline - names._now()).total_seconds(),
                )
        identity = self._discovery(
            pending_transport,
            None,
            source_deadline,
            "search" if scheduled else "prepare",
        )
        async with identity as (resolver, transport):
            reviewed = self.reviewed_search
            if handoff is not None and (serial is None or not serial.covers(owner)):
                raise JointStop("identity_admission")
            if serial is not None and serial.covers(owner):
                if reviewed is not None or not scheduled or not window.private_access:
                    raise JointStop("identity_admission")
                request = request.model_copy(deep=True)
                try:
                    if isinstance(serial, StandingConnection):
                        if source_deadline is None:
                            raise JointStop("identity_admission")
                        original = await await_worker(
                            partial(self.admission.permissions, owner)
                        )
                        if (
                            staged_permissions is not None
                            and original != staged_permissions
                        ):
                            raise JointStop("identity_admission")
                        loop = asyncio.get_running_loop()
                        stop = Event()

                        def parent_active() -> bool:
                            return not stop.is_set() and loop.time() < source_deadline

                        pair = await await_worker(
                            partial(
                                serial.admit,
                                owner,
                                self.configuration.trial_id,
                                transport.operation,
                                request,
                                parent=window,
                                permissions=original,
                                scheduled=scheduled,
                                parent_active=parent_active,
                            ),
                            on_cancel=stop.set,
                        )
                    else:
                        pair = await await_worker(
                            partial(
                                serial.admit,
                                owner,
                                self.configuration.trial_id,
                                transport.operation,
                                request,
                            )
                        )
                    reviewed, transport.paired_search = pair
                except asyncio.CancelledError:
                    # Cancellation can win after the last worker-side check.
                    transport.failed = True
                    raise
                except Exception:
                    transport.failed = True
                    raise JointStop("identity_admission") from None
            found = await GameIdentityMatchService(
                AuthorizedSearch(
                    reviewed,
                    owner,
                    transport.operation,
                    self.configuration.trial_id,
                    source_deadline,
                )
                if reviewed is not None
                else resolver,
                WikidataIdentityService(
                    TrialWikidataIdentityClient(transport, self.wikidata_identity),
                    source_scope=partial(
                        transport.source_scope,
                        "wikidata",
                        deadline=source_deadline,
                        purpose="search",
                    ),
                ),
                igdb_only=not window.private_access,
                name_only=reviewed is not None,
                wikidata_alias_service=(
                    WikidataIdentityService(
                        TrialWikidataIdentityClient(
                            transport,
                            self.wikidata_identity,
                            search_stage="wikidata:alias_search",
                        ),
                        source_scope=partial(
                            transport.source_scope,
                            "wikidata",
                            deadline=source_deadline,
                            purpose="search",
                            step="alias",
                        ),
                    )
                    if self.discovery_alias_enabled and window.private_access
                    else None
                ),
                source_deadline=source_deadline,
            ).resolve(request)
        permissions = (
            await await_worker(partial(self.admission.permissions, owner))
            if window.private_access
            else None
        )
        response = TrialSearchData(
            matches=found.data,
            ends_at=None if window.private_access else window.ends_at,
            canonical_sources=permissions.canonical_sources
            if permissions is not None
            else ("IGDB",),
        )
        if handoff is not None:
            if (
                permissions != staged_permissions
                or transport.failed
                or handoff.task.job.source.active() is not True
                or not handoff.task.job.current()
            ):
                raise JointStop("identity_admission")
            # A failed IGDB lane cannot acknowledge its draw. Keep independent
            # Wikidata results available without opening the following slot.
            _, igdb = response.matches.provider_statuses
            if igdb.status not in ("completed", "empty"):
                return response
            try:
                await await_worker(partial(handoff.finish, response.matches))
            except Exception:
                raise JointStop("dispatch_unknown") from None
        return response

    async def prepare(
        self,
        owner: UUID,
        selected: TrialSelection | NeutralTrialSelection,
        *,
        source_deadline: float | None = None,
    ) -> JointIdentityData:
        if isinstance(selected, NeutralTrialSelection):
            from game_market_intel.api.bff_neutral_identity import prepare_neutral

            return await prepare_neutral(
                self, owner, selected, source_deadline=source_deadline
            )
        prepare_identity = (
            partial(self.identity, source_deadline=source_deadline)
            if self.source_gate.scheduled
            else self.identity
        )
        phase = "admission"
        try:
            self.require_owner(owner)
            window = await await_worker(partial(self.admission.window, owner))
            window.require_configuration(self.configuration)
            permissions = await await_worker(partial(self.admission.permissions, owner))
            selected.require_selection_scope(window)
            discovery = self.reviewed_search
            standing = False
            preparation = None
            serial = self.serial_search
            if isinstance(serial, StandingConnection):
                standing = True
                if (
                    discovery is not None
                    or not self.source_gate.scheduled
                    or source_deadline is None
                    or not window.private_access
                ):
                    raise JointStop("identity_admission")
                discovery = serial.accompanied("identity", owner=owner)
                if (
                    discovery is None
                    or not discovery.active()
                    or discovery.companion_intake is not serial.intake
                    or (serial.intake and serial.pending is not None)
                ):
                    raise JointStop("identity_admission")
                preparation = Preparation(discovery, source_deadline)
            if standing or selected.exclude_ambiguous_wikidata:
                from game_market_intel.api.bff_neutral_identity import admitted

                if "IGDB" not in permissions.canonical_sources or not admitted(
                    self, permissions, "igdb"
                ):
                    raise JointStop("identity_admission")
            phase = "identity"
            selected_adapter = (
                SelectedProductIdentityAdapter() if window.private_access else None
            )
            identity_context = (
                prepare_identity(owner, adapter=selected_adapter)
                if selected_adapter is not None
                else prepare_identity(owner)
            )
            search = None
            if discovery is not None:
                search = AuthorizedSearch(
                    discovery,
                    owner,
                    identity_context.transport.operation,
                    self.configuration.trial_id,
                    source_deadline,
                    preparation,
                )
                if preparation is not None and discovery.companion_intake:
                    item = search.selected_query(
                        selected, window, permissions, private=True
                    )
                    await preparation.stage(item)
                    # A fresh private receipt may slide forward. Never replace
                    # the original window, selection, rights or task deadline.
                    fresh = await await_worker(partial(self.admission.window, owner))
                    fresh.require_configuration(self.configuration)
                    rights = await await_worker(
                        partial(self.admission.permissions, owner)
                    )
                    now = self.clock()
                    window.require_active(owner, now)
                    fresh.require_active(owner, now)
                    note = preparation.handoff
                    if (
                        not fresh.private_access
                        or fresh.spend_policy != window.spend_policy
                        or fresh.retention_until != window.retention_until
                        or fresh.starts_at < window.starts_at
                        or fresh.ends_at < window.ends_at
                        or rights != permissions
                        or note is None
                        or note.task.job.request != item
                        or note.task.job.current() is not True
                        or preparation.deadline - asyncio.get_running_loop().time()
                        <= IGDB_SOURCE_SECONDS
                        or (note.task.job.deadline - now).total_seconds()
                        <= IGDB_SOURCE_SECONDS
                    ):
                        raise JointStop("identity_admission")
            reviewed_requests = 0
            async with identity_context as (resolver, transport):
                if search is not None:
                    try:
                        if search.operation != transport.operation:
                            raise JointStop("identity_admission")
                        found = await search.select(
                            selected, window, permissions, selected_adapter
                        )
                        if standing:
                            # The native taxonomy may still be unknown for a
                            # verified Windows main game. Never fetch a bundle.
                            (match,) = found.data.candidates
                            release = match.release_context.assessment
                            if (
                                release is None
                                or release.verdict != "supported"
                                or release.kind != "Main Game"
                                or match.entity_class
                                not in ("main/base game", "unknown")
                                or match.canonical_title != selected.selected_title
                            ):
                                raise JointStop("identity_conflict")
                    except BaseException:
                        if standing:
                            transport.failed = True
                        raise
                    # The product draw is separately metered in the database.
                    # Report its four confirmed calls once in the user receipt.
                    reviewed_requests = 4
                else:
                    found = await resolver.resolve(
                        IgdbIdIdentityRequest(mode="igdb_id", igdb_id=selected.igdb_id)
                    )
            if len(found.data.candidates) != 1:
                raise JointStop("identity_conflict")
            bundle_proof = None
            bundle_requests = 0
            candidate = found.data.candidates[0]
            edition_base = selected_adapter.edition_base if selected_adapter else None
            base_candidate = selected_adapter.version_base if selected_adapter else None
            if window.private_access and candidate.entity_class == "bundle":
                steam_ids = {
                    i.uid
                    for i in candidate.external_ids
                    if i.source.casefold() == "steam"
                }
                if not steam_ids:
                    base_adapter = BundleEditionIdentityAdapter(
                        candidate,
                        self.observation.bundle_edition_failure
                        if self.observation is not None
                        else None,
                    )
                    async with prepare_identity(owner, adapter=base_adapter) as (
                        members,
                        member_transport,
                    ):
                        await members.resolve(
                            IgdbIdIdentityRequest(
                                mode="igdb_id", igdb_id=selected.igdb_id
                            )
                        )
                    edition_base = base_adapter.edition_base
                    base_candidate = base_adapter.base_candidate
                    if edition_base is None or base_candidate is None:
                        raise TrialSelectionUnsupported("game_type")
                    bundle_requests = member_transport.requests
                else:
                    if len(steam_ids) != 1:
                        raise TrialSelectionUnsupported("game_type")
                    steam_id = next(iter(steam_ids))
                    if (
                        not steam_id.isascii()
                        or not steam_id.isdecimal()
                        or steam_id.startswith("0")
                        or not 0 < int(steam_id) <= 4_294_967_295
                    ):
                        raise TrialSelectionUnsupported("game_type")
                    bundle_adapter = SingleGameBundleAdapter(
                        selected.igdb_id, int(steam_id)
                    )
                    async with prepare_identity(owner, adapter=bundle_adapter) as (
                        members,
                        member_transport,
                    ):
                        await members.resolve(
                            IgdbIdIdentityRequest(
                                mode="igdb_id", igdb_id=selected.igdb_id
                            )
                        )
                    bundle_proof = bundle_adapter.proof
                    bundle_requests = member_transport.requests
            steam_edition = None
            edition_reason = "binding_unverified"
            edition_exclusions: tuple[BindingExclusion, ...] = ()
            related = selected_adapter.steam_edition if selected_adapter else None
            if (
                related is not None
                # A standing selection grants no second IGDB edition request.
                and not standing
                and edition_base is None
                and candidate.entity_class != "bundle"
                and not any(
                    e.source.casefold() == "steam" for e in candidate.external_ids
                )
            ):
                edition_steam = next(
                    e.uid
                    for e in related.external_ids
                    if e.source.casefold() == "steam"
                )
                if (
                    edition_steam.isascii()
                    and edition_steam.isdecimal()
                    and not edition_steam.startswith("0")
                    and 0 < int(edition_steam) <= 4_294_967_295
                    and len(related.canonical_title) <= 180
                ):
                    edition_adapter = SingleGameBundleAdapter(
                        related.source_game_id, int(edition_steam)
                    )
                    async with prepare_identity(owner, adapter=edition_adapter) as (
                        editions,
                        edition_transport,
                    ):
                        try:
                            await editions.resolve(
                                IgdbIdIdentityRequest(
                                    mode="igdb_id", igdb_id=related.source_game_id
                                )
                            )
                        except TrialSelectionUnsupported:
                            edition_adapter.proof = None
                        except IdentityServiceError as error:
                            if error.category in {
                                "identity_cleanup_uncertain",
                                "identity_input",
                                "identity_busy",
                            }:
                                raise
                            edition_adapter.proof = None
                            edition_reason = edition_transport.provider_failures.get(
                                "igdb"
                            ) or {
                                "identity_source_queue_busy": "source_queue_busy",
                                "identity_source_wait_expired": "source_wait_expired",
                                "identity_authentication": "provider_permission",
                                "identity_configuration": "not_configured",
                                "identity_timeout": "timeout",
                                "identity_rate_limited": "transient_rate_limit",
                                "identity_response_invalid": (
                                    "invalid_upstream_response"
                                ),
                            }.get(error.category, "upstream_unavailable")
                    bundle_requests += edition_transport.requests
                    proof = edition_adapter.proof
                    if proof is not None and proof.base_id == selected.igdb_id:
                        steam_edition = SteamEdition(
                            igdb_id=str(related.source_game_id),
                            title=related.canonical_title,
                            steam_app_id=int(edition_steam),
                            evidence_references=proof.references,
                        )
                if steam_edition is None:
                    edition_exclusions = tuple(
                        BindingExclusion.model_validate(
                            {"stream": stream, "reason": edition_reason}
                        )
                        for stream in ("steam_store", "steam_reviews", "itad")
                    )
            phase = "scope"
            revision = await await_worker(partial(self.admission.revision, owner))
            scope = trial_scope(
                selected,
                candidate,
                revision=revision,
                window=window,
                now=self.clock(),
                bundle_proof=bundle_proof,
                steam_edition=steam_edition,
                edition_base=edition_base,
                base_candidate=base_candidate,
                binding_exclusions=edition_exclusions,
                use_versions=tuple(
                    use.with_deadline(window.retention_until)
                    for use in permissions.use_versions
                ),
            )
            phase = "bindings"
            wiki: tuple[JointBinding, ...] = ()
            wiki_requests = 0
            exclusions = list(scope.binding_exclusions)
            qid = selected.wikidata_qid
            if qid is None and window.private_access:
                qid = next(
                    (b.provider_id for b in scope.bindings if b.stream == "wikidata"),
                    None,
                )
            if (
                qid is not None
                and standing
                and not admitted(self, permissions, "wikidata")
            ):
                # A hint cannot grant a lookup or override a native identity.
                edge = next((b for b in scope.bindings if b.stream == "wikidata"), None)
                if edge is not None and edge.provider_id != qid:
                    raise JointStop("identity_conflict")
                if edge is None and not any(e.stream == "wikidata" for e in exclusions):
                    exclusions.append(
                        BindingExclusion(
                            stream="wikidata",
                            reason="not_configured"
                            if "wikidata" not in self.resources.configured_streams
                            else "provider_permission",
                        )
                    )
                qid = None
            if qid and not any(e.stream == "wikidata" for e in exclusions):
                if not window.private_access:
                    raise JointStop("identity_admission")
                wiki_context = prepare_identity(owner)
                if preparation is not None:
                    wiki_context.transport.bind_selection(preparation)
                async with wiki_context as (_, wiki_transport):
                    try:
                        wiki = await selected_wikidata_binding(
                            wiki_transport,
                            self.wikidata_identity,
                            scope,
                            qid,
                            auxiliary_conflicts=window.private_access,
                            source_deadline=source_deadline,
                            discover_critic=window.private_access
                            and "opencritic" in permissions.providers
                            and "opencritic" in self.resources.configured_streams,
                        )
                    except JointMissing as error:
                        # The original fresh IGDB edge still supports an existing
                        # Wiki binding when only critic enrichment was unavailable.
                        failed_stream = (
                            "opencritic"
                            if any(b.stream == "wikidata" for b in scope.bindings)
                            else "wikidata"
                        )
                        exclusions.append(
                            BindingExclusion.model_validate(
                                {"stream": failed_stream, "reason": error.reason}
                            )
                        )
                wiki_requests = wiki_transport.requests
            (
                additional,
                discovery_requests,
                discovered_exclusions,
                catalog_binding,
            ) = await discover_bindings(
                self.admission,
                owner,
                scope,
                permissions,
                self.resources,
                self.observation,
                auxiliary_conflicts=window.private_access,
                verified_bindings=wiki,
                source_gate=self.source_gate,
                source_deadline=source_deadline,
                preparation=preparation,
            )
            # A successful independent binding supersedes an enrichment failure;
            # failed alternatives yield one source-local exclusion, never duplicates.
            failed = {e.stream: e for e in (*exclusions, *discovered_exclusions)}
            for binding in (*wiki, *additional):
                failed.pop(binding.stream, None)
            scope = trial_scope(
                selected,
                candidate,
                revision=revision,
                window=window,
                now=self.clock(),
                bundle_proof=bundle_proof,
                steam_edition=steam_edition,
                edition_base=edition_base,
                base_candidate=base_candidate,
                use_versions=scope.use_versions,
                additional_bindings=(*wiki, *additional),
                binding_exclusions=tuple(failed.values()),
            )
            if window.private_access:
                scope = retain_steam_catalog_title(scope, catalog_binding)
            phase = "manifest"
            requests = (
                transport.requests
                + reviewed_requests
                + wiki_requests
                + discovery_requests
                + bundle_requests
            )
            persist = partial(self.admission.prepare, owner, scope)
            if preparation is not None:
                parent = preparation.reconciled(requests)
                persist = partial(persist, standing_parent=parent)
            identity_id = await await_worker(persist)
            manifest = await await_worker(
                partial(
                    self.admission.manifest,
                    owner,
                    revision=revision,
                    igdb_id=selected.igdb_id,
                    selected_title=selected.selected_title,
                )
            )
            if preparation is not None:
                if manifest.manifest_id != identity_id or manifest.scope != scope:
                    raise JointStop("identity_conflict")
                manifest.require_current(self.clock())
                preparation.reconciled(requests)
            steam = next((b for b in scope.bindings if b.stream == "steam_store"), None)
            identity = JointIdentityData(
                selection=SelectedIgdbResearchReportRequest(
                    igdb_id=selected.igdb_id,
                    selected_title=selected.selected_title,
                    research_object_revision=revision,
                ),
                requested_streams=scope.requested_streams,
                verified_at=manifest.verified_at,
                expires_at=manifest.expires_at,
                fresh_source_requests=requests,
                bound_streams=tuple(binding.stream for binding in scope.bindings),
                binding_exclusions=scope.binding_exclusions,
                trial_ends_at=None if window.private_access else window.ends_at,
                private_access=window.private_access,
                steam_edition=steam_edition,
                edition_base=scope.edition_base,
                steam_candidate=(
                    JointSteamCandidate(
                        title=(
                            steam_edition.title
                            if steam_edition is not None
                            else steam.selected_title or selected.selected_title
                        ),
                        binding=steam,
                        source_url=(
                            f"https://store.steampowered.com/app/{steam.provider_id}/"
                            if steam_edition is not None
                            else str(scope.research_object.canonical_url)
                        ),
                    )
                    if window.private_access and steam is not None
                    else None
                ),
            )
            if preparation is not None:
                await preparation.complete(selected, identity, manifest)
            return identity  # Product result only.
        except Exception as error:
            if self.observation is not None:
                self.observation.trial_preparation_stop(
                    phase,
                    error.reason
                    if isinstance(error, JointStop)
                    else "internal_contract",
                    check=error.check
                    if isinstance(error, TrialSelectionUnsupported)
                    else None,
                )
            raise

    def _selection_authority(
        self, owner: UUID, selected: JointSelection
    ) -> tuple[ResearchTrialWindow, JointIdentityManifest]:
        self.require_owner(owner)
        window = self.admission.window(owner)
        window.require_configuration(self.configuration)
        if isinstance(selected, SelectedNeutralResearchRequest):
            if not window.private_access:
                raise JointStop("identity_admission")
            manifest = self.admission.manifest_selection(owner, selected)
        else:
            manifest = self.admission.manifest(
                owner,
                revision=selected.research_object_revision,
                igdb_id=selected.igdb_id,
                selected_title=selected.selected_title,
            )
        return window, manifest

    def validated_identity(
        self, owner: UUID, selected: JointSelection
    ) -> JointIdentityManifest:
        """Freeze an owned selection for admission without creating clients."""
        return self._selection_authority(owner, selected)[1]

    def validated_identity_in(
        self,
        uow: PostgresqlAuthenticatedPersistenceUnitOfWork,
        owner: UUID,
        selected: JointSelection,
    ) -> JointIdentityManifest:
        """Resolve inside the short queue-admission transaction; no external IO."""
        self.require_owner(owner)
        return self.admission.selection_in(uow, owner, selected, self.configuration)

    def controlled_for_selection(
        self,
        owner: UUID,
        selected: JointSelection,
        *,
        expected_identity: JointIdentityManifest | None = None,
    ) -> ControlledResearchAdmission:
        window, manifest = self._selection_authority(owner, selected)
        if expected_identity is not None and manifest != expected_identity:
            # Queued work cannot silently bind a replacement identity while waiting.
            raise JointStop("identity_admission")
        scope = manifest.scope
        return ControlledResearchAdmission(
            ControlledResearchConfiguration(
                mode="joint_selected",
                owner=owner,
                starts_at=window.starts_at,
                ends_at=window.ends_at,
                policy_version=CURRENT_POLICY_VERSION,
                query=scope.research_object.title,
                language=scope.locale,
                igdb_id=selected.igdb_id
                if isinstance(selected, SelectedIgdbResearchReportRequest)
                else None,
                igdb_title=selected.selected_title
                if isinstance(selected, SelectedIgdbResearchReportRequest)
                else None,
                families=(FAMILY,),
                joint=JointConfiguration(
                    manifest_id=manifest.manifest_id,
                    scope=scope,
                    configured_streams=self.resources.configured_streams,
                    trial_window=window,
                ),
            ),
            self.clock,
        )

    async def direct(
        self,
        owner: UUID,
        selected: JointSelection,
        *,
        expected_identity: JointIdentityManifest | None = None,
    ) -> BffDirectResearchRuntime:
        from game_market_intel.api.bff_joint_resources import build_joint_direct_runtime

        controlled = await await_worker(
            partial(
                self.controlled_for_selection,
                owner,
                selected,
                expected_identity=expected_identity,
            )
        )
        child = build_joint_direct_runtime(
            self.history,
            settings=self.settings,
            controlled=controlled,
            cost=self.cost.for_controlled(controlled),
            sources=self.sources,
            resources=self.resources,
            client=self.client,
            utc_clock=self.clock,
            monotonic_clock=self.monotonic,
            observation=self.observation,
            supplements=self.supplements,
            source_gate=self.source_gate,
        )
        return child

    async def generate(
        self,
        owner: UUID,
        selected: JointSelection,
        supplement: PreparedSteamSupplement | None = None,
        *,
        steam_access_decision: SteamAccessDecision | None = None,
        report_language: ReportLanguage | None = None,
    ) -> PreparedDirectReport | JointInsufficientData | JointSteamAccessRequired:
        child = await self.direct(owner, selected)
        try:
            return await child.generate(
                FAMILY,
                selected,
                owner=owner,
                steam_supplement=supplement,
                steam_access_decision=steam_access_decision,
                report_language=report_language,
            )
        finally:
            await child.aclose(clear_supplements=False)
