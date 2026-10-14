"""Reading existing image bytes has no acquisition or credential capability."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.durable_visual_codec import (
    MAX_CACHE_BYTES,
    decode_bundle,
)
from game_market_intel.publication.visual_configuration import (
    VISUAL_KEY,
    SavedReportVisualConfiguration,
    VisualUse,
    load_visual_configuration,
)
from game_market_intel.publication.visual_diagnostics import visual_event, visual_step
from game_market_intel.publication.visual_release import CachedVisualRelease
from game_market_intel.publication.web_images import WebPresentation

type SavedImageState = Literal["available", "not_saved", "expired", "denied", "changed"]


class SavedImageInvalid(ValueError):
    """Existing bytes failed validation; never a reason to acquire replacements."""


@dataclass(frozen=True, slots=True, repr=False)
class SavedImageSnapshot:
    state: SavedImageState
    configuration: SavedReportVisualConfiguration | None = None
    payload: bytes | None = None

    @classmethod
    def parse(
        cls, row: tuple[object, object, object], *, check: bool
    ) -> SavedImageSnapshot:
        state, document, payload = row
        if state not in ("available", "not_saved", "expired", "denied", "changed"):
            raise ValueError("Saved image state is invalid.")
        if state != "available":
            if document is not None or payload is not None:
                raise ValueError("Denied image bytes are invalid.")
            if state == "not_saved":
                return cls("not_saved")
            if state == "expired":
                return cls("expired")
            if state == "changed":
                return cls("changed")
            return cls("denied")
        if not isinstance(document, dict):
            raise ValueError("Saved image configuration is invalid.")
        config = load_visual_configuration({VISUAL_KEY: json.dumps(document)})
        if config is None or not config.durable:
            raise ValueError("Saved image configuration is unavailable.")
        if check:
            if payload is not None:
                raise ValueError("Image check must not return bytes.")
        elif type(payload) is not bytes or not 1 <= len(payload) <= MAX_CACHE_BYTES:
            raise ValueError("Saved image byte budget is invalid.")
        return cls("available", config, payload)


class SavedImageRead:
    """Request-local release of one exact original and use; no paid fallback."""

    def __init__(
        self,
        read: Callable[[bool], SavedImageSnapshot],
        clock: Callable[[], datetime],
        *,
        owner: UUID,
        report: str,
        digest: str,
        game: int,
        use: VisualUse,
        clear_read: Callable[[], None] = lambda: None,
    ) -> None:
        self._read, self._clock, self._clear_read = read, clock, clear_read
        self._owner, self._report, self._digest, self._game = (
            owner,
            report,
            digest,
            game,
        )
        self.use = use
        self.configuration: SavedReportVisualConfiguration | None = None
        self.bundle = AssetBundle()
        self.state: SavedImageState = "not_saved"

    def load(self) -> SavedImageState:
        self.close()
        self.state = "not_saved"
        with visual_step("cache_load"):
            value = self._read(False)
        self.state = value.state
        visual_event("cache_load", "hit" if value.state == "available" else value.state)
        if value.state != "available":
            return value.state
        config = value.configuration
        if config is None or not config.permits_release(
            self._owner, self._report, self._digest, self._game, self.use, self._clock()
        ):
            self.state = "denied"
            return self.state
        if value.payload is None:
            raise SavedImageInvalid("Saved image bytes are unavailable.")
        with visual_step("cache_decode"):
            try:
                bundle = decode_bundle(value.payload, config)
            except ValueError as error:
                raise SavedImageInvalid("Invalid private visual cache") from error
        self.configuration, self.bundle = config, bundle
        return self.state

    def recheck(self) -> SavedImageState:
        config = self.configuration
        if config is None:
            return self.state
        if (
            config.release_ends_at is not None
            and self._clock() >= config.release_ends_at
        ):
            self.state = "expired"
            return self.state
        with visual_step("release"):
            value = self._read(True)
        if value.state != "available":
            self.state = value.state
        elif value.configuration != config or not config.permits_release(
            self._owner, self._report, self._digest, self._game, self.use, self._clock()
        ):
            self.state = "changed"
        return self.state

    def presentation(self) -> WebPresentation:
        config = self.configuration
        if config is None or self.state != "available" or self.use != "web":
            raise ValueError("Saved Web image is unavailable.")
        now = self._clock()
        return WebPresentation(
            CachedVisualRelease(config, now, config.release_deadline(now)),
            self.bundle,
        )

    def close(self) -> None:
        self.bundle, self.configuration = AssetBundle(), None
        self._clear_read()
