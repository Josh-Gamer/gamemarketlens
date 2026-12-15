"""Bind an IGDB image draw to an existing, independently revocable claim."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from uuid import UUID

from pydantic import TypeAdapter

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.publication.assets import (
    AssetUnavailable,
    VisualAdmission,
    VisualChannel,
    _Candidate,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest

from .bff_provider_query import GameRead
from .bff_provider_window import Discovery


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
    ) -> tuple[_Candidate, ...]:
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
            rights=digest(
                TypeAdapter(object).dump_python(asdict(admission), mode="json")
            ),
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

        def reserve() -> bool:
            nonlocal claimed
            if claimed or not current() or not self.discovery.active():
                return False
            claimed = True
            return consume() and current() and active()

        value = self.discovery.read(job, auth.session, permitted, consume=reserve)
        if not claimed or not isinstance(value, tuple) or not permitted(job):
            raise AssetUnavailable()
        return value
