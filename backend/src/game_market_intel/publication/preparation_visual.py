"""Finite preparation-only artwork; never evidence or saved-report permission."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import httpx

from game_market_intel import igdb_maintenance
from game_market_intel.publication.assets import (
    IgdbPresentationAssets,
    ReviewedMetadata,
    ReviewedRoute,
    VisualAdmission,
)
from game_market_intel.publication.web_images import WebImage, WebPresentation
from game_market_intel.research_reports.joint_contract import JointIdentityManifest
from game_market_intel.storage.postgresql.preparation_visual_admission import (
    PreparedVisualAdmission,
)


def prepared_game_id(manifest: JointIdentityManifest) -> int | None:
    binding = next((b for b in manifest.scope.bindings if b.stream == "igdb"), None)
    if binding is None or binding.method not in {"canonical_igdb", "official_cross_id"}:
        return None
    game = int(binding.provider_id)
    return game if game <= 2_147_483_647 else None


def prepared_grant(
    owner: UUID, game: int, scope: str, verified: datetime, expires: datetime
) -> VisualAdmission:
    """The original permission shape for both preparation and readback."""
    return VisualAdmission(
        game,
        scope,
        verified,
        min(expires, verified + timedelta(minutes=15)),
        "private-preparation-visual-v1",
        True,
        False,
        True,
        owner,
        "web",
    )


@dataclass(frozen=True, repr=False)
class PreparedArtwork:
    owner: UUID
    manifest: JointIdentityManifest
    game: int
    claim: UUID
    ends_at: datetime
    presentation: WebPresentation
    # Only this gate is shared. The originating request owns its task and proof.
    published: threading.Event | None = None


type StagePreview = Callable[
    [ReviewedMetadata, VisualAdmission, Callable[[], float]], ReviewedMetadata | None
]


class PreparedVisualDelivery:
    """At most eight process-memory images; loss never refills a durable claim."""

    def __init__(
        self,
        admission: PreparedVisualAdmission,
        credentials: Callable[[], tuple[str, str]],
        clock: Callable[[], datetime],
        transport: Callable[[], httpx.BaseTransport | None] = lambda: None,
        *,
        synthetic: bool = False,
    ) -> None:
        self.reviewed: ReviewedRoute | None = None
        self._synthetic = synthetic
        self.admission, self.credentials = admission, credentials
        self.clock, self.transport = clock, transport
        self._guard = threading.Lock()
        self._cache: dict[tuple[UUID, UUID], PreparedArtwork] = {}
        self._active: set[tuple[UUID, UUID]] = set()
        self._cancelled = threading.Event()
        self._worker = threading.Thread(target=self._expiry, daemon=True)
        self._worker.start()

    def _prune(self) -> None:
        now = self.clock()
        for key, item in tuple(self._cache.items()):
            if now >= item.ends_at:
                self._cache.pop(key).presentation.close()

    def _expiry(self) -> None:
        while not self._cancelled.wait(1):
            with self._guard:
                self._prune()

    def prepare(
        self,
        owner: UUID,
        manifest: JointIdentityManifest,
        cancelled: threading.Event,
        *,
        stage: StagePreview | None = None,
    ) -> PreparedArtwork | None:
        manifest.require_current(self.clock())
        game = prepared_game_id(manifest)
        if game is None:
            return None
        grant = prepared_grant(
            owner,
            game,
            manifest.scope.sha256,
            manifest.verified_at,
            manifest.expires_at,
        )
        ends_at = grant.ends_at
        if self.clock() >= ends_at or cancelled.is_set():
            return None
        key = (owner, manifest.manifest_id)
        with self._guard:
            self._prune()
            if self._cancelled.is_set():
                return None
            cached = self._cache.get(key)
            if cached is not None:
                if cached.published is not None and not cached.published.is_set():
                    return None
                return cached if cached.manifest == manifest else None
            if (
                (igdb_maintenance.issuance.held() and self.reviewed is None)
                or key in self._active
                or len(self._active) >= 2
            ):
                return None
            self._active.add(key)
        claim = uuid4()
        presentation: WebPresentation | None = None
        try:
            consumed = False
            route = self.reviewed

            def reserve() -> bool:
                nonlocal consumed
                if (
                    consumed
                    or self._cancelled.is_set()
                    or cancelled.is_set()
                    or self.clock() >= ends_at
                ):
                    return False
                consumed = self.admission.check(
                    owner, manifest, game, claim, consume=True
                )
                return consumed

            if route is None and not reserve():
                return None

            def current() -> bool:
                return (
                    not cancelled.is_set()
                    and not self._cancelled.is_set()
                    and self.clock() < ends_at
                    and self.admission.check(owner, manifest, game, claim)
                )

            def remaining() -> float:
                now = self.clock()
                if (
                    cancelled.is_set()
                    or self._cancelled.is_set()
                    or not grant.permits(game, manifest.scope.sha256, now, owner)
                ):
                    return 0.0
                return (ends_at - now).total_seconds()

            # Wait only on a fresh claim, before the image transport clock.
            reader = route(claim, manifest.manifest_id, "prepared") if route else None
            staged = (
                stage(reader, grant, remaining)
                if stage is not None and reader is not None
                else None
            )
            assets = IgdbPresentationAssets(
                grant,
                self.credentials,
                self.transport(),
                self.clock,
                current,
                image_limit=1,
                single_wide_hero=True,
                reviewed=staged if staged is not None else reader,
                consume=reserve if route else None,
            ).prepare(
                game,
                manifest.scope.sha256,
                cancelled,
                owner_user_id=owner,
            )
            if not consumed:
                return None
            if assets.cleanup == "unknown":
                self.close()
                return None
            if not assets.images or assets.cleanup != "confirmed" or not current():
                return None
            presentation = WebPresentation(grant, assets, synthetic=self._synthetic)
            item = PreparedArtwork(
                owner,
                manifest,
                game,
                claim,
                ends_at,
                presentation,
                published=threading.Event() if staged is not None else None,
            )
            with self._guard:
                if self._cancelled.is_set() or cancelled.is_set():
                    presentation.close()
                    return None
                while len(self._cache) >= 8:
                    self._cache.pop(next(iter(self._cache))).presentation.close()
                self._cache[key] = item
            return item
        except BaseException:
            if presentation is not None:
                presentation.close()
            raise
        finally:
            with self._guard:
                self._active.discard(key)

    def release(self, item: PreparedArtwork, owner: UUID) -> WebImage | None:
        if (
            item.owner != owner
            or self._cancelled.is_set()
            or self.clock() >= item.ends_at
            or not self.admission.check(
                owner,
                item.manifest,
                item.game,
                item.claim,
            )
        ):
            return None
        return item.presentation.select(
            item.game,
            item.manifest.scope.sha256,
            self.clock(),
            owner,
        )

    def close(self) -> None:
        self._cancelled.set()
        with self._guard:
            for item in self._cache.values():
                item.presentation.close()
            self._cache.clear()
        self._worker.join(timeout=2)
