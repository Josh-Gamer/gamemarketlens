"""Explicit, finite, same-session Steam supplements; no waiting model task."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import Field

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.research_reports.joint_contract import JointScope, digest
from game_market_intel.research_reports.steam_supplement import SteamSupplement
from game_market_intel.services.steam_browser_handoff import (
    CAPTURE_PROTOCOL,
    SteamBrowserHandoffBeginRequest,
    SteamBrowserHandoffCancelRequest,
    SteamBrowserHandoffCoordinator,
    SteamBrowserHandoffError,
    SteamBrowserHandoffRequest,
    SteamBrowserResearchComposite,
    SteamBrowserSubmission,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.steam_store_browser_capsule import (
    validate_steam_browser_product_page_url,
    validate_steam_store_browser_capsule,
)
from game_market_intel.sources.steam_store_html import (
    SteamStoreProductPageProjectionV1,
    project_steam_store_html,
)


class JointSupplementAction(Closed):
    handoff: SteamBrowserHandoffRequest
    previous_report_id: str | None = Field(
        default=None, pattern=r"^report-[0-9a-f]{12}$"
    )


class JointSupplementPairing(Closed):
    operation: Literal["joint_steam_supplement_pairing"] = (
        "joint_steam_supplement_pairing"
    )
    pairing_id: str = Field(pattern=r"^[A-Za-z0-9_-]{22}$")
    pairing_token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$", repr=False)
    bridge_nonce: str = Field(pattern=r"^[A-Za-z0-9_-]{22}$")
    expires_at: datetime
    capture_protocol: Literal["steam_store_browser_parser_capsule_v1"] = (
        CAPTURE_PROTOCOL
    )
    research_object: SteamBrowserHandoffBeginRequest


class JointSupplementCancelled(Closed):
    operation: Literal["joint_steam_supplement_cancelled"] = (
        "joint_steam_supplement_cancelled"
    )
    cancelled: Literal[True] = True


@dataclass(frozen=True, repr=False)
class PreparedSteamSupplement:
    provenance: SteamSupplement
    projection: SteamStoreProductPageProjectionV1


@dataclass(frozen=True, repr=False)
class _Entry:
    proof: BusinessSessionAuthorization
    scope_sha256: str
    previous_report_id: str | None
    coordinator: SteamBrowserHandoffCoordinator
    expires_at: datetime


class JointSteamSupplementRegistry:
    """At most 32 session entries, including consumed one-shot ledgers."""

    def __init__(
        self,
        clock: Callable[[], datetime],
        monotonic_clock: Callable[[], float],
    ) -> None:
        self._clock, self._monotonic = clock, monotonic_clock
        self._entries: dict[str, _Entry] = {}
        self._lock = threading.Lock()

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def act(
        self, scope: JointScope, action: JointSupplementAction
    ) -> JointSupplementPairing | JointSupplementCancelled | PreparedSteamSupplement:
        proof = current_authorization()
        now = self._clock()
        if proof is None or now >= proof.admission_deadline:
            raise SessionAuthorizationRequired()
        selected = scope.research_object
        binding = next((b for b in scope.bindings if b.stream == "steam_store"), None)
        request = action.handoff
        if (
            binding is None
            or "steam_store" not in scope.requested_streams
            or request.igdb_id != int(selected.canonical_source_id)
            or request.selected_title != selected.title
            or request.research_object_revision != selected.revision
            or str(request.steam_app_id) != binding.provider_id
            or request.steam_expected_title
            != (scope.steam_edition.title if scope.steam_edition else selected.title)
        ):
            raise SteamBrowserHandoffError(
                "source_identity_mismatch",
                "The supplement differs from its admitted identity.",
            )
        composite = SteamBrowserResearchComposite.from_request(request)
        with self._lock:
            self._entries = {
                key: entry
                for key, entry in self._entries.items()
                if entry.expires_at > now
            }
            if isinstance(request, SteamBrowserHandoffBeginRequest):
                # Explicit replacement only; opening the page never invokes this.
                self._entries = {
                    key: entry
                    for key, entry in self._entries.items()
                    if entry.proof != proof
                }
                if len(self._entries) >= 32:
                    raise SteamBrowserHandoffError(
                        "research_report_busy",
                        "The bounded supplement registry is full.",
                    )
                coordinator = SteamBrowserHandoffCoordinator(
                    utc_clock=self._clock, monotonic_clock=self._monotonic
                )
                coordinator.register_eligibility(composite)
                issue = coordinator.begin(composite)
                expires_at = min(issue.expires_at, proof.admission_deadline)
                self._entries[issue.pairing_id] = _Entry(
                    proof,
                    scope.sha256,
                    action.previous_report_id,
                    coordinator,
                    expires_at,
                )
                return JointSupplementPairing(
                    pairing_id=issue.pairing_id,
                    pairing_token=issue.pairing_token,
                    bridge_nonce=issue.bridge_nonce,
                    expires_at=expires_at,
                    research_object=request,
                )
            entry = self._entries.get(request.pairing_id)
            if (
                entry is None
                or entry.proof != proof
                or entry.scope_sha256 != scope.sha256
                or entry.previous_report_id != action.previous_report_id
            ):
                raise SteamBrowserHandoffError(
                    "source_browser_handoff_stale",
                    "Return to GMI and explicitly prepare a new supplement pairing.",
                )
            if isinstance(request, SteamBrowserHandoffCancelRequest):
                entry.coordinator.cancel(request)
                return JointSupplementCancelled()
            submission = SteamBrowserSubmission.from_request(request)
            # Consumed before parsing or model reservation; failures are never replayed.
            entry.coordinator.consume_submission(submission)
        page_url = validate_steam_browser_product_page_url(
            request.page_url, request.steam_app_id
        )
        capsule = validate_steam_store_browser_capsule(request.page_html)
        projection = project_steam_store_html(
            capsule,
            steam_app_id=request.steam_app_id,
            expected_title=request.steam_expected_title,
            retrieved_at=now,
            allow_title_case_variants=True,
        )
        return PreparedSteamSupplement(
            SteamSupplement(
                steam_app_id=request.steam_app_id,
                page_url=page_url,
                received_at=now,
                content_sha256=digest(projection.canonical_dict()),
                previous_report_id=action.previous_report_id,
            ),
            projection,
        )
