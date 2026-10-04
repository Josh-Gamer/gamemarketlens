"""Explicit, finite, same-session Steam supplements; no waiting model task."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import Field

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.research_reports.joint_contract import JointScope, digest
from game_market_intel.research_reports.steam_supplement import SteamSupplement
from game_market_intel.services.joint_supplement_contract import (
    JointSteamBegin,
    JointSteamRequest,
    NativeSteamSelection,
)
from game_market_intel.services.joint_supplement_pairing import JointSupplementPairings
from game_market_intel.services.steam_browser_handoff import (
    CAPTURE_PROTOCOL,
    SteamBrowserHandoffError,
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
    handoff: JointSteamRequest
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
    research_object: JointSteamBegin


class JointSupplementCancelled(Closed):
    operation: Literal["joint_steam_supplement_cancelled"] = (
        "joint_steam_supplement_cancelled"
    )
    cancelled: Literal[True] = True


@dataclass(frozen=True, repr=False)
class PreparedSteamSupplement:
    provenance: SteamSupplement
    projection: SteamStoreProductPageProjectionV1


class JointSteamSupplementRegistry:
    """At most 32 session entries, including consumed one-shot ledgers."""

    def __init__(
        self,
        clock: Callable[[], datetime],
        monotonic_clock: Callable[[], float],
    ) -> None:
        self._clock = clock
        self._pairings = JointSupplementPairings(clock, monotonic_clock)

    def clear(self) -> None:
        self._pairings.clear()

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
        same_game = (
            selected.canonical_source == request.canonical_source
            and selected.canonical_source_id == request.canonical_source_id
            if isinstance(request, NativeSteamSelection)
            else selected.canonical_source == "IGDB"
            and selected.canonical_source_id == str(request.igdb_id)
        )
        if (
            binding is None
            or "steam_store" not in scope.requested_streams
            or not same_game
            or request.selected_title != selected.title
            or request.research_object_revision != selected.revision
            or str(request.steam_app_id) != binding.provider_id
            or request.steam_expected_title
            != (
                scope.steam_edition.title
                if scope.steam_edition
                else binding.selected_title or selected.title
            )
        ):
            raise SteamBrowserHandoffError(
                "source_identity_mismatch",
                "The supplement differs from its admitted identity.",
            )
        # This sole ledger consumes before parsing or reserving model work.
        issue = self._pairings.act(
            proof, scope.sha256, action.previous_report_id, request
        )
        if request.handoff_stage == "begin":
            assert issue is not None
            return JointSupplementPairing(
                pairing_id=issue.pairing_id,
                pairing_token=issue.pairing_token,
                bridge_nonce=issue.bridge_nonce,
                expires_at=issue.expires_at,
                research_object=request,
            )
        if request.handoff_stage == "cancel":
            return JointSupplementCancelled()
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
            verified_title_aliases=()
            if scope.steam_edition
            else binding.verified_title_aliases,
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
