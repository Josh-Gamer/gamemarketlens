"""Bind an IGDB image draw to an existing, independently revocable claim."""

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.publication.assets import (
    AssetBundle,
    AssetUnavailable,
    ReviewedImages,
    VisualAdmission,
    VisualChannel,
    _Candidate,
)
from game_market_intel.storage.postgresql.disposition_catalog import (
    CONTRACT as DISPOSITION,  # Standing image claims require both risk records.
)

from .bff_provider_query import GameRead
from .bff_provider_window import Discovery, ImageAccessEnded
from .bff_standing_lanes import CompanionLease
from .bff_standing_preview import Preview, admission_pin


@dataclass(frozen=True, repr=False)
class ImageRead:
    discovery: Discovery
    claim: UUID
    permit: UUID
    channel: VisualChannel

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
        if (
            not auth
            or auth.owner != admission.owner_user_id
            or not self.claim.int
            or admission.consumer != ("web" if wide else self.channel)
            or not current()
        ):
            raise AssetUnavailable()
        job = GameRead(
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
        claimed = False

        def permitted(item: GameRead) -> bool:
            return item == job and current() and (not claimed or active())

        standing = self.discovery.controller.contract == DISPOSITION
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
                or (standing and (lease is None or not lease.live()))
            ):
                return False
            claimed = True
            return consume() and current() and active()

        try:
            if standing:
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
            if capture is not None:
                (item,) = selected
                pin = self.discovery.window.pin
                capture(Preview.acquired(pin, job, item, bundle, admission))

        return ReviewedImages(
            selected,
            allow,
            received if standing and self.channel == "prepared" else None,
        )
