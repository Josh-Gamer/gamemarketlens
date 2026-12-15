"""Bounded preparation with session-checked reuse of the one approved Web entry."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
from uuid import UUID, uuid4

import httpx

from game_market_intel import igdb_maintenance
from game_market_intel.publication.assets import (
    AssetBundle,
    IgdbPresentationAssets,
    ReviewedRoute,
    VisualAdmission,
)
from game_market_intel.publication.durable_visual_codec import (
    decode_bundle,
    encode_bundle,
)
from game_market_intel.publication.saved_image_read import (
    SavedImageRead,
    SavedImageSnapshot,
)
from game_market_intel.publication.visual_cache import WindowedVisualCache
from game_market_intel.publication.visual_configuration import (
    SavedReportVisualConfiguration,
    VisualUse,
)
from game_market_intel.publication.visual_diagnostics import visual_event, visual_step
from game_market_intel.publication.visual_release import CachedVisualRelease
from game_market_intel.storage.postgresql.visual_admission import SavedVisualAdmission


class VisualPreparation:
    """The claim is request-local; durable receipts remain authoritative."""

    def __init__(
        self,
        owner: SavedVisualDelivery,
        use: VisualUse,
        report: str,
        digest: str,
        game: int,
        user: UUID,
        cancelled: threading.Event,
    ) -> None:
        self.owner = owner
        self.use = use
        self.report, self.digest, self.game, self.user = report, digest, game, user
        self.cancelled = cancelled
        self.claim = uuid4()
        self.bundle = AssetBundle()
        self.consumed = False
        self.attempted = False
        self.cache_reused = False

    def active(self) -> bool:
        config = self.owner.config
        return not (self.cancelled.is_set() or self.owner.closed.is_set()) and (
            config.permits_release(
                self.user,
                self.report,
                self.digest,
                self.game,
                self.use,
                self.owner.clock(),
            )
        )

    def release_permitted(self) -> bool:
        if self.owner.config.durable and self.cache_reused:
            return (
                self.active()
                and self.owner.admission.cache(self.owner.config, self.use, "check")
                == b"\x01"
                and self.active()
            )
        allowed = bool(
            self.active()
            and self.consumed
            and self.owner.admission.check(
                self.owner.config,
                self.use,
                self.claim,
            )
        )
        return allowed and self.active()

    def web_release(self) -> VisualAdmission | CachedVisualRelease:
        c = self.owner.config
        if c.durable:
            now = self.owner.clock()
            return CachedVisualRelease(c, now, c.release_deadline(now))
        return self.visual_admission()

    def visual_admission(self) -> VisualAdmission:
        c = self.owner.config
        return VisualAdmission(
            c.game_id,
            c.canonical_sha256,
            c.starts_at,
            c.ends_at,
            c.use_basis,
            self.use == "web",
            self.use == "pdf",
            True,
            c.owner_user_id,
            self.use,
        )

    @visual_step("preparation")
    def prepare(self) -> AssetBundle:
        if self.attempted or not self.active():
            visual_event(
                "preparation", "already_attempted" if self.attempted else "inactive"
            )
            return AssetBundle()
        self.attempted = True
        if self.owner.config.durable:
            return self._durable_prepare()
        if self.use != "web":
            return self._prepare()
        with self.owner.web_cache.prepare() as acquired:
            if not acquired:
                visual_event("cache_load", "pending")
                return AssetBundle(status="Web image preparation is already pending.")
            cached = self.owner.web_cache.get()
            visual_event("cache_load", "hit" if cached is not None else "miss")
            if cached is not None:
                self.claim, self.consumed = cached.claim, True
                if not self.release_permitted():
                    self.owner.web_cache.discard()
                    return AssetBundle()
                self.cache_reused = True
                self.bundle = replace(
                    cached.bundle,
                    requests=(),
                    cleanup="not_requested",
                    stopped_after="cache_reused",
                    last_http_status=None,
                )
                return self.bundle
            bundle = self._prepare()
            if bundle.images and self.release_permitted():
                self.owner.web_cache.put(self.claim, bundle)
            return bundle

    def _durable_prepare(self) -> AssetBundle:
        c = self.owner.config
        with visual_step("cache_load"):
            payload = self.owner.admission.cache(c, self.use, "load")
        visual_event("cache_load", "hit" if payload is not None else "miss")
        if payload is not None:
            with visual_step("cache_decode"):
                self.bundle = decode_bundle(payload, c)
            self.cache_reused = True
            if not self.release_permitted():
                raise ValueError("Visual release unavailable.")
            return self.bundle
        # Cache absence/corruption never replenishes the durable acquisition claim.
        if not c.permits(
            self.user, self.report, self.digest, self.game, self.use, self.owner.clock()
        ):
            visual_event("claim", "inactive")
            return AssetBundle()
        bundle = self._prepare()
        if bundle.images:
            try:
                with visual_step("cache_store"):
                    payload = encode_bundle(bundle, c)
                    if (
                        not self.active()
                        or self.owner.admission.cache(
                            c, self.use, "store", self.claim, payload
                        )
                        != b"\x01"
                    ):
                        raise ValueError(
                            "Private visual cache persistence unavailable."
                        )
            except Exception:
                # The restricted receipt refuses failure if bytes actually
                # committed. An ambiguous store/receipt remains unknown (or ready
                # on independent cache read), never a manufactured failure.
                try:
                    self._record_outcome("save_failed")
                except Exception as error:
                    visual_event("cache_store", "failed", error=error)
                raise
        elif self.consumed:
            self._record_outcome(
                "no_suitable_image"
                if bundle.stopped_after == "complete"
                else "fetch_failed"
            )
        return bundle

    def _record_outcome(self, state: str) -> None:
        if not self.owner.record_outcomes or not self.consumed or not self.active():
            return
        if not self.owner.admission.record_outcome(
            self.owner.config, self.use, self.claim, state
        ):
            raise ValueError("Image preparation outcome could not be confirmed.")

    def _prepare(self) -> AssetBundle:
        route = self.owner.reviewed
        if igdb_maintenance.issuance.held() and route is None:
            return AssetBundle(
                status="No game images: IGDB maintenance.",
                stopped_after="dispatch_denied",
            )
        deadline = 20 + time.monotonic()

        def claim() -> bool:
            if (
                self.consumed
                or not self.active()
                or time.monotonic() >= deadline
                or self.cancelled.is_set()
            ):
                return False
            with visual_step("claim"):
                self.consumed = self.owner.admission.check(
                    self.owner.config, self.use, self.claim, consume=True
                )
            visual_event("claim", "allowed" if self.consumed else "denied")
            return self.consumed

        if (route is None and not claim()) or not self.active():
            return AssetBundle(status="No game images: visual preparation unavailable.")

        def permitted() -> bool:
            c = self.owner.config
            return (
                time.monotonic() < deadline
                and c.permits(
                    self.user,
                    self.report,
                    self.digest,
                    self.game,
                    self.use,
                    self.owner.clock(),
                )
                and self.release_permitted()
            )

        adapter = IgdbPresentationAssets(
            self.visual_admission(),
            self.owner.credentials,
            transport=self.owner.transport(),
            clock=self.owner.clock,
            dispatch_permitted=permitted,
            prefer_cover=self.use == "web",
            reviewed=route(self.claim, self.owner.config.admission_id, self.use)
            if route
            else None,
            consume=claim if route else None,
        )
        result = adapter.prepare(
            self.game,
            self.digest,
            self.cancelled,
            owner_user_id=self.user,
            preparation_deadline=deadline,
        )
        if route and not self.consumed:
            return AssetBundle(stopped_after="dispatch_denied")
        self.bundle = result
        if self.bundle.images and not self.release_permitted():
            raise ValueError("Visual release unavailable.")
        return self.bundle

    def clear(self) -> None:
        self.bundle = AssetBundle()


class SavedVisualDelivery:
    def __init__(
        self,
        config: SavedReportVisualConfiguration,
        admission: SavedVisualAdmission,
        credentials: Callable[[], tuple[str, str]],
        clock: Callable[[], datetime],
        transport: Callable[[], httpx.BaseTransport | None] = lambda: None,
        *,
        record_outcomes: bool = False,
        reviewed: ReviewedRoute | None = None,
    ) -> None:
        self.reviewed = reviewed
        self.record_outcomes = record_outcomes
        self.config, self.admission = config, admission
        self.credentials, self.clock, self.transport = credentials, clock, transport
        self.closed = threading.Event()
        self._guard = threading.Lock()
        self._active: set[threading.Event] = set()
        # Process memory only. A miss still needs the original durable unused claim.
        self.web_cache = WindowedVisualCache(config.ends_at, clock)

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
        with self._guard:
            self._active.add(cancelled)
        preparation = VisualPreparation(
            self,
            use,
            report,
            digest,
            game,
            user,
            cancelled,
        )
        try:
            yield preparation
        finally:
            preparation.clear()
            with self._guard:
                self._active.discard(cancelled)

    def read_saved(
        self,
        use: VisualUse,
        report: str,
        digest: str,
        game: int,
        user: UUID,
    ) -> SavedImageRead:
        def read(check: bool) -> SavedImageSnapshot:
            c = self.config
            if self.closed.is_set() or not c.durable:
                return SavedImageSnapshot("denied")
            if c.release_ends_at is not None and self.clock() >= c.release_ends_at:
                return SavedImageSnapshot("expired")
            if not c.permits_release(user, report, digest, game, use, self.clock()):
                return SavedImageSnapshot("denied")
            payload = self.admission.cache(c, use, "check" if check else "load")
            if payload is None:
                return SavedImageSnapshot("not_saved")
            if check and payload != b"\x01":
                raise ValueError("Saved image permission is unavailable.")
            return SavedImageSnapshot("available", c, None if check else payload)

        return SavedImageRead(
            read,
            self.clock,
            owner=user,
            report=report,
            digest=digest,
            game=game,
            use=use,
        )

    def close(self) -> None:
        self.closed.set()
        with self._guard:
            for cancelled in self._active:
                cancelled.set()
        self.web_cache.close()
