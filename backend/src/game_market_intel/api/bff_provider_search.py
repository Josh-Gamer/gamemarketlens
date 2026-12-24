"""Separate IGDB draws for discovery and exact server-side selection."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from threading import Event
from uuid import UUID

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.identity.models import (
    MAX_PROJECTED_RESPONSE_BYTES,
    IdentityResolveData,
    IdentityResolveRequest,
    NameIdentityRequest,
)
from game_market_intel.identity.service import (
    IdentityServiceError,
    IdentityServiceResult,
    identity_result,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialWindow,
    TrialSelection,
)
from game_market_intel.storage.postgresql.research_trial import TrialPermissions

from .bff_http_common import await_worker
from .bff_profile_models import ProfileRequest
from .bff_provider_query import GameRead, Projection, Selected
from .bff_provider_window import Discovery
from .bff_search_admission import search_draw
from .bff_selected_product_identity import SelectedProductIdentityAdapter
from .bff_standing_preparation import Preparation


@dataclass(frozen=True, repr=False)
class AuthorizedSearch:
    discovery: Discovery
    owner: UUID
    operation: UUID
    trial: UUID
    deadline: float | None
    preparation: Preparation | None = None

    async def select(
        self,
        selection: TrialSelection,
        window: ResearchTrialWindow,
        permissions: TrialPermissions,
        adapter: SelectedProductIdentityAdapter | None,
    ) -> IdentityServiceResult:
        result = await self.selected_read(
            selection, window, permissions, private=adapter is not None
        )
        try:
            if isinstance(result, Selected):
                row = result.candidate
                data = IdentityResolveData(request_mode="igdb_id", candidates=(row,))
                if (
                    row.source_game_id == selection.igdb_id
                    and row.identity_provenance.source_game_id == selection.igdb_id
                    and len(data.model_dump_json().encode())
                    <= MAX_PROJECTED_RESPONSE_BYTES
                ):
                    if adapter is not None:
                        adapter.edition_base = result.edition_base
                        adapter.steam_edition = result.steam_edition
                        adapter.version_base = result.version_base
                    return identity_result(data)
        except Exception:
            pass
        raise IdentityServiceError(
            "identity_upstream", "IGDB selection did not complete.", 503
        )

    def selected_query(
        self,
        selection: TrialSelection | ProfileRequest,
        window: ResearchTrialWindow,
        permissions: TrialPermissions,
        *,
        private: bool,
    ) -> GameRead:
        """Build the same scope before observation and again before a draw."""
        profile = isinstance(selection, ProfileRequest)
        auth = current_authorization()
        deadline = self.deadline
        use = tuple(u for u in permissions.use_versions if u.stream == "igdb")
        if (
            not auth
            or auth.owner != self.owner
            or not self.operation.int
            or self.discovery.controller.trial != self.trial
            or window.trial_id != self.trial
            or window.owner_user_id != self.owner
            or window.closed
            or not window.starts_at <= datetime.now(UTC) < window.ends_at
            or window.private_access != private
            or "igdb" not in permissions.providers
            or "IGDB" not in permissions.canonical_sources
            or len(use) != 1
            or not use[0].display
            or window.retention_until != permissions.retention_until
            or deadline is None
            or ("profile" if profile else "identity") not in self.discovery.window.uses
        ):
            raise IdentityServiceError(
                "identity_configuration", "IGDB selection unavailable.", 503
            )
        until = min(
            window.ends_at,
            permissions.retention_until or window.ends_at,
            auth.admission_deadline,
        )
        try:
            item = GameRead(
                purpose="profile" if profile else "identity",
                owner=self.owner,
                trial=self.trial,
                parent=self.operation,
                slot=0,
                game=selection.igdb_id,
                target=selection.igdb_id,
                rights=digest(
                    [
                        "selected-profile-v1" if profile else "selected-identity-v1",
                        selection.model_dump(mode="json"),
                        use[0].model_dump(mode="json"),
                    ]
                ),
                selected_product=private and not profile,
                until=until,
            )

            if profile and not self.discovery.window.permits_target(item):
                raise ValueError("Selection outside the reviewed profile scope.")
            return item
        except Exception:
            pass
        raise IdentityServiceError(
            "identity_upstream", "IGDB selection did not complete.", 503
        )

    async def selected_read(
        self,
        selection: TrialSelection | ProfileRequest,
        window: ResearchTrialWindow,
        permissions: TrialPermissions,
        *,
        private: bool,
        profile_claim: Callable[[GameRead, str], None] | None = None,
    ) -> Projection:
        item = self.selected_query(selection, window, permissions, private=private)
        auth = current_authorization()
        deadline = self.deadline
        if auth is None or deadline is None:
            raise IdentityServiceError(
                "identity_configuration", "IGDB selection unavailable.", 503
            )
        loop = asyncio.get_running_loop()
        stop = Event()
        try:

            def permitted(query: GameRead) -> bool:
                return query == item and loop.time() < deadline and not stop.is_set()

            def read() -> Projection:
                if profile_claim is not None:
                    if self.preparation is not None or item.purpose != "profile":
                        raise ValueError()
                    return self.discovery.read(
                        item, auth.session, permitted, profile_claim=profile_claim
                    )
                if self.preparation is not None:
                    note = self.preparation.handoff
                    if self.discovery.companion_intake is not (note is not None):
                        self.preparation.stop()
                    if note is not None:
                        # The parent opened after the offer. Rebuilding the request
                        # must preserve every commitment, including the old cutoff.
                        job = note.task.job
                        if (
                            job.source is not self.discovery
                            or job.request != item
                            or job.session != auth.session
                            or job.current() is not True
                            or not permitted(item)
                        ):
                            self.preparation.stop()
                        return self.discovery.read(
                            item,
                            auth.session,
                            permitted,
                            retain=self.preparation.retain,
                            companion_task=note,
                        )
                    return self.discovery.read(
                        item, auth.session, permitted, retain=self.preparation.retain
                    )
                return self.discovery.read(item, auth.session, permitted)

            result = await await_worker(read, on_cancel=stop.set)
            if permitted(item):
                if self.preparation is not None:
                    if not isinstance(result, Selected):
                        self.preparation.stop()
                    self.preparation.capture(item, auth.session, result)
                return result
        except Exception:
            pass
        raise IdentityServiceError(
            "identity_upstream", "IGDB selection did not complete.", 503
        )

    async def resolve(self, request: IdentityResolveRequest) -> IdentityServiceResult:
        # A name permission cannot silently become an arbitrary exact lookup.
        auth = current_authorization()
        deadline = self.deadline
        if (
            deadline is None
            or self.discovery.controller.trial != self.trial
            or not auth
            or auth.owner != self.owner
            or not isinstance(request, NameIdentityRequest)
            or not self.discovery.window.names
            or not self.operation.int
        ):
            raise IdentityServiceError(
                "identity_configuration", "IGDB discovery unavailable.", 503
            )
        loop = asyncio.get_running_loop()
        stop = Event()

        def active() -> bool:
            return (
                not stop.is_set() and loop.time() < deadline and self.discovery.active()
            )

        query = request.model_copy(deep=True)
        draw = replace(self.discovery, active=active)
        key = search_draw(self.operation)
        try:
            rows = await await_worker(
                lambda: draw.run(query, key, self.owner, auth.session),
                on_cancel=stop.set,
            )
            if active():
                data = IdentityResolveData(request_mode="name", candidates=rows)
                if len(data.model_dump_json().encode()) <= MAX_PROJECTED_RESPONSE_BYTES:
                    return identity_result(data)
        except Exception:
            # No fallback to the ordinary token transport, even before admission.
            # The independent journal holds the actual outcome, including unknown.
            pass
        raise IdentityServiceError(
            "identity_upstream", "IGDB discovery did not complete.", 503
        )
