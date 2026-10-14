"""A short Web release capability, separate from permission to contact IGDB."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from game_market_intel.publication.visual_configuration import (
    SavedReportVisualConfiguration,
)


@dataclass(frozen=True, slots=True, repr=False)
class CachedVisualRelease:
    configuration: SavedReportVisualConfiguration
    starts_at: datetime
    ends_at: datetime

    @property
    def use_basis(self) -> str:
        return self.configuration.use_basis

    def permits(
        self,
        game_id: int,
        canonical_sha256: str,
        now: datetime,
        owner_user_id: UUID | None,
    ) -> bool:
        c = self.configuration
        return (
            c.durable
            and owner_user_id is not None
            and c.permits_release(
                owner_user_id, c.report_id, canonical_sha256, game_id, "web", now
            )
            and self.starts_at <= now < self.ends_at
            and (c.release_ends_at is None or self.ends_at <= c.release_ends_at)
            and 0 < (self.ends_at - self.starts_at).total_seconds() <= 3600
        )
