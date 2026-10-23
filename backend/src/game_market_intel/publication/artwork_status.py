"""Reader-safe persisted artwork state; no timers, provider text or claim proof."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

ArtworkState = Literal[
    "not_started",
    "preparing",
    "ready",
    "no_suitable_image",
    "fetch_failed",
    "save_failed",
    "expired",
    "revoked",
    "unknown",
    "unavailable",
]
ArtworkOutcome = Literal["ready", "no_suitable_image", "fetch_failed", "save_failed"]


class ArtworkStatus(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    state: ArtworkState
    can_prepare: bool

    @model_validator(mode="after")
    def unused_only(self) -> "ArtworkStatus":
        if self.can_prepare and self.state != "not_started":
            raise ValueError("Only an unused image allowance can be prepared.")
        return self
