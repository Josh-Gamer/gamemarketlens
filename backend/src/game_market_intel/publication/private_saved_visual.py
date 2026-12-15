"""Private members use finite, per-report Web/PDF grants with durable reuse."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from uuid import UUID

import httpx
from sqlalchemy.engine import Engine

from game_market_intel.publication.assets import ReviewedMetadata
from game_market_intel.publication.saved_image_read import SavedImageRead
from game_market_intel.publication.saved_visual import (
    SavedVisualDelivery,
    VisualPreparation,
)
from game_market_intel.publication.visual_configuration import (
    VISUAL_VERSION,
    SavedReportVisualConfiguration,
    VisualUse,
)
from game_market_intel.storage.postgresql.private_visual_admission import (
    PrivateVisualAdmission,
)
from game_market_intel.storage.postgresql.private_visual_expiry import (
    PrivateVisualExpiry,
)


class PrivateSavedVisualDelivery:
    def __init__(
        self,
        admission: PrivateVisualAdmission,
        credentials: Callable[[], tuple[str, str]],
        clock: Callable[[], datetime],
        engine: Engine,
        transport: Callable[[], httpx.BaseTransport | None] = lambda: None,
        *,
        durable_artwork: bool = False,
    ) -> None:
        self.reviewed: Callable[[UUID], ReviewedMetadata] | None = None
        self.durable_artwork = durable_artwork
        self.admission, self.credentials, self.clock = admission, credentials, clock
        self.engine, self.transport = engine, transport
        self.closed = threading.Event()
        self._guard = threading.Lock()
        self._children: set[SavedVisualDelivery] = set()
        self._expiry = PrivateVisualExpiry(engine)

    @contextmanager
    def lease(
        self,
        use: VisualUse,
        report: str,
        digest: str,
        game: int,
        user: UUID,
        cancelled: threading.Event,
    ) -> Iterator[VisualPreparation]:
        config = self.admission.configuration(user, report, digest, game)
        if config is None:
            # An expired, inert presentation lets PDF continue without images.
            now = self.clock()
            config = SavedReportVisualConfiguration(
                VISUAL_VERSION,
                UUID(int=0),
                user,
                report,
                digest,
                game,
                now - timedelta(hours=1),
                now - timedelta(seconds=1),
                1,
                1,
                8 * 1024 * 1024,
                "private-owner",
                "unavailable",
            )
        child = SavedVisualDelivery(
            config,
            self.admission,
            self.credentials,
            self.clock,
            self.transport,
            record_outcomes=self.durable_artwork,
            reviewed=self.reviewed,
        )
        with self._guard:
            if self.closed.is_set():
                child.close()
            self._children.add(child)
        try:
            with child.lease(use, report, digest, game, user, cancelled) as visual:
                yield visual
        finally:
            child.close()
            with self._guard:
                self._children.discard(child)
            self._expiry.changed()

    def read_saved(
        self,
        use: VisualUse,
        report: str,
        digest: str,
        game: int,
        user: UUID,
    ) -> SavedImageRead:
        if self.closed.is_set():
            raise ValueError("Saved image reader is closed.")
        read, clear = self.admission.saved_reader(user, report, digest, game, use)
        return SavedImageRead(
            read,
            self.clock,
            owner=user,
            report=report,
            digest=digest,
            game=game,
            use=use,
            clear_read=clear,
        )

    def close(self) -> None:
        self.closed.set()
        with self._guard:
            for child in self._children:
                child.close()
        self._expiry.close()
