"""Bind an IGDB image draw to an existing, independently revocable claim."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime
from threading import Lock
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    current_authorization,
)
from game_market_intel.publication.assets import (
    AssetBundle,
    AssetUnavailable,
    ReviewedImages,
    ReviewedMetadata,
    VisualAdmission,
    VisualChannel,
    _Candidate,
)
from game_market_intel.publication.preparation_visual import PreparedArtwork
from game_market_intel.publication.web_images import WebImage
from game_market_intel.storage.postgresql.intake_catalog import DUAL_RISK

from .bff_provider_query import GameRead
from .bff_provider_window import Discovery, ImageAccessEnded
from .bff_standing_lanes import CompanionLease
from .bff_standing_preview import Preview, PreviewReadback, admission_pin
from .bff_trial_identity import IGDB_SOURCE_SECONDS

if TYPE_CHECKING:
    from game_market_intel.research_reports.joint_contract import JointIdentityManifest
    from game_market_intel.research_reports.joint_selection import JointSelection

    from .bff_standing_wait import Handoff


@dataclass(frozen=True, repr=False)
class ImageRead:
    discovery: Discovery
    claim: UUID
    permit: UUID
    channel: VisualChannel
    receipt: ArtworkReceipt | None = None

    def _query(
        self,
        admission: VisualAdmission,
        auth: BusinessSessionAuthorization,
        limit: int,
        prefer_cover: bool,
        wide: bool,
    ) -> GameRead:
        if (
            auth.owner != admission.owner_user_id
            or not self.claim.int
            or admission.consumer != ("web" if wide else self.channel)
        ):
            raise AssetUnavailable()
        return GameRead(
            purpose="image",
            trial=self.discovery.controller.trial,
            owner=auth.owner,
            game=admission.game_id,
            target=admission.game_id,
            parent=self.claim,
            slot=0,
            rights=admission_pin(admission),
            until=min(auth.admission_deadline, admission.ends_at),
            images=limit,
            prefer_cover=prefer_cover,
            wide=wide,
            visual_permit=self.permit,
            visual_channel=self.channel,
            visual_proof=admission.canonical_sha256,
        )

    def acquire(
        self,
        admission: VisualAdmission,
        current: Callable[[], bool],
        consume: Callable[[], bool],
        active: Callable[[], bool],
        limit: int,
        prefer_cover: bool,
        wide: bool,
    ) -> ReviewedImages:
        auth = current_authorization()
        if not auth or not current():
            raise AssetUnavailable()
        job = self._query(admission, auth, limit, prefer_cover, wide)
        note = self.receipt.handoff if self.receipt is not None else None
        if (self.channel == "prepared" and self.discovery.companion_intake is True) != (
            note is not None
        ):
            raise AssetUnavailable()
        claimed = False

        def permitted(item: GameRead) -> bool:
            return (
                item == job and current() and (not claimed or (active() and current()))
            )

        standing = self.discovery.controller.contract in DUAL_RISK
        lease: CompanionLease | None = None

        def retain(bound: CompanionLease) -> None:
            nonlocal lease
            if lease is not None or bound.session != auth.session:
                raise AssetUnavailable()
            lease = bound

        def reserve() -> bool:
            nonlocal claimed
            if (
                claimed
                or not current()
                or not self.discovery.active()
                or (
                    self.receipt is not None
                    and (
                        lease is None
                        or min(self.receipt.exchange_remaining(), lease.remaining())
                        <= IGDB_SOURCE_SECONDS
                    )
                )
                or (standing and (lease is None or not lease.live()))
            ):
                return False
            claimed = True
            return consume() and current() and active()

        try:
            if note is not None:
                value = self.discovery.read(
                    job,
                    auth.session,
                    permitted,
                    consume=reserve,
                    retain=retain,
                    companion_task=note,
                )
            elif standing:
                value = self.discovery.read(
                    job, auth.session, permitted, consume=reserve, retain=retain
                )
            else:
                value = self.discovery.read(
                    job, auth.session, permitted, consume=reserve
                )
        except ImageAccessEnded:
            if not claimed:
                raise AssetUnavailable() from None
            return ReviewedImages(None, lambda _: False)
        if not claimed or not isinstance(value, tuple) or len(value) > limit:
            raise AssetUnavailable()
        try:
            allowed = permitted(job)
        except Exception:
            # The draw already reconciled. A failed rights check blocks CDN.
            allowed = False
        if not allowed:
            return ReviewedImages(None, lambda _: False)

        # The single-use adapter downloads in metadata order, on this thread.
        # Never admit a fallback candidate after a refusal or a duplicate.
        selected = value
        cursor = 0

        def allow(item: _Candidate) -> bool:
            nonlocal cursor
            if (
                cursor >= len(selected)
                or item != selected[cursor]
                or (
                    standing
                    and (lease is None or not lease.current(self.discovery, job))
                )
            ):
                cursor = len(selected)
                return False
            cursor += 1
            return True

        def received(bundle: AssetBundle) -> None:
            capture = self.discovery.preview_result
            if capture is not None or self.receipt is not None:
                (item,) = selected
                pin = self.discovery.window.pin
                preview = Preview.acquired(pin, job, item, bundle, admission)
                if self.receipt is not None:
                    if lease is None or self.receipt.download is not None:
                        raise AssetUnavailable()
                    self.receipt.download = preview
                    self.receipt.lease = lease
                if capture is not None:
                    capture(preview)

        return ReviewedImages(
            selected,
            allow,
            received if standing and self.channel == "prepared" else None,
        )


@dataclass(slots=True, repr=False)
class ArtworkReceipt:
    """One HTTP operation, including the login recheck after preparation."""

    exchange_remaining: Callable[[], float]
    selection: JointSelection
    manifest: JointIdentityManifest
    synthetic: bool
    handoff: Handoff | None = field(default=None, init=False)
    download: Preview | None = field(default=None, init=False)
    lease: CompanionLease | None = field(default=None, init=False)
    _finish: Lock = field(default_factory=Lock, init=False)

    def stage(
        self,
        reader: ReviewedMetadata,
        grant: VisualAdmission,
        remaining: Callable[[], float],
    ) -> ImageRead | None:
        if (
            not isinstance(reader, ImageRead)
            or reader.discovery.companion_intake is not True
        ):
            return None
        from .bff_standing_wait import stage_companion

        def left() -> float:
            return min(remaining(), self.exchange_remaining())

        auth = current_authorization()
        if (
            auth is None
            or self.handoff is not None
            or reader.receipt is not None
            or reader.channel != "prepared"
            or reader.discovery.controller.contract not in DUAL_RISK
            or left() <= IGDB_SOURCE_SECONDS
        ):
            raise AssetUnavailable()
        from .bff_standing_delivery import requires_client

        query = reader._query(grant, auth, 1, prefer_cover=False, wide=True)
        if requires_client(reader.discovery.controller.contract, "prepared"):
            from game_market_intel.research_reports.joint_contract import STREAMS
            from game_market_intel.research_reports.joint_selection import (
                selection_matches_scope,
            )
            from game_market_intel.services.selected_igdb_research_report import (
                SelectedIgdbResearchReportRequest,
            )

            # No wake, claim or external request for an ineligible preview.
            scope = self.manifest.scope
            uses = [u for u in scope.use_versions if u.stream == "igdb"]
            if (
                self.synthetic is not False
                or type(self.selection) is not SelectedIgdbResearchReportRequest
                or self.selection.igdb_id != query.game
                or self.manifest.manifest_id != query.visual_permit
                or scope.sha256 != query.visual_proof
                or not selection_matches_scope(self.selection, scope)
                or scope.requested_streams != STREAMS
                or scope.purchase_selection is not None
                or len(uses) != 1
                or not uses[0].display
                or uses[0].retention_until is not None
            ):
                raise AssetUnavailable()
        self.handoff = stage_companion(
            reader.discovery, query, auth.session, left, lambda: left() > 0
        )
        # A wake can be delayed on return. Keep the 24s lifecycle reservation
        # through claim (20s asset budget plus room for the product receipt).
        if left() <= IGDB_SOURCE_SECONDS:
            raise AssetUnavailable()
        return replace(reader, receipt=self)

    def deliver(
        self, item: PreparedArtwork, image: WebImage, clock: Callable[[], datetime]
    ) -> None:
        note, preview, lease = self.handoff, self.download, self.lease
        if (
            not self._finish.acquire(blocking=False)
            or note is None
            or note.observation is None
            or preview is None
            or lease is None
            or item.published is None
            or item.published.is_set()
        ):
            raise AssetUnavailable()
        job = note.task.job
        query = job.request
        save = job.source.preview_delivery
        scope = item.manifest.scope.sha256
        if (
            not isinstance(query, GameRead)
            or save is None
            or item.owner != query.owner
            or not lease.current(job.source, query)
        ):
            raise AssetUnavailable()

        def authorized() -> bool:
            # Called inside the receiving transaction. Never open another one.
            return (
                job.current()
                and lease.live()
                and item.presentation.permits(item.game, scope, clock(), item.owner)
            )

        result = PreviewReadback(
            preview,
            PreviewReadback.delivered(
                item.claim,
                item.manifest.manifest_id,
                scope,
                item.game,
                image,
                preview.seal,
            ),
        )
        # Bind the actual Web encoding before preserving the minimal evidence.
        # A saved digest alone cannot satisfy the independent receipt check.
        if note.task._digest(result) != preview.projection or not authorized():
            raise AssetUnavailable()
        from .bff_standing_delivery import PreviewDisplay, requires_client

        save(result)
        if requires_client(job.source.controller.contract, "prepared"):
            if self.manifest != item.manifest:
                raise AssetUnavailable()
            note.deliver(
                result, authorized, PreviewDisplay(self.selection, item, image)
            )
            # Await the separate browser confirmation before allowing cache hits.
            return
        note.deliver(result, authorized)
        if not authorized():
            raise AssetUnavailable()
        item.published.set()
