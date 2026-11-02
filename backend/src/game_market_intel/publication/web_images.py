"""An explicit Web capability over already acquired safe presentation bytes.

No credential loader, HTTP client, URL input or implicit PDF-grant inheritance.
A caller must independently authorize Web display for this exact owned original.
"""

from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from game_market_intel.publication.assets import (
    MAX_IMAGE_BYTES,
    MAX_TOTAL_BYTES,
    SIZES,
    AssetBundle,
    AssetKind,
    SafeImage,
    VisualAdmission,
    safe_image,
)
from game_market_intel.publication.image_layout import BodyImageSlot, body_image
from game_market_intel.publication.visual_release import CachedVisualRelease


@dataclass(frozen=True, slots=True, repr=False)
class WebImage:
    data: bytes
    kind: AssetKind
    synthetic: bool


class WebPresentation:
    def __init__(
        self,
        admission: VisualAdmission | CachedVisualRelease | None = None,
        assets: AssetBundle = AssetBundle(),
        *,
        synthetic: bool = False,
    ) -> None:
        if (
            (
                admission is not None
                and type(admission) not in (VisualAdmission, CachedVisualRelease)
            )
            or type(assets) is not AssetBundle
            or type(synthetic) is not bool
            or len(assets.images) > 3
            or any(
                type(item) is not SafeImage
                or type(item.data) is not bytes
                or not 1 <= len(item.data) <= MAX_IMAGE_BYTES
                for item in assets.images
            )
            or sum(len(item.data) for item in assets.images) > MAX_TOTAL_BYTES
        ):
            raise ValueError("Web presentation bytes are unavailable.")
        self._admission = admission
        self._assets = assets
        self._synthetic = synthetic
        self._lock = threading.Lock()

    def permits(
        self, game_id: int, canonical_sha256: str, now: datetime, owner_user_id: UUID
    ) -> bool:
        with self._lock:
            return self._admission is not None and self._admission.permits(
                game_id, canonical_sha256, now, owner_user_id
            )

    def select(
        self,
        game_id: int,
        canonical_sha256: str,
        now: datetime,
        owner_user_id: UUID,
        *,
        thumbnail: bool = False,
        section: BodyImageSlot | None = None,
    ) -> WebImage | None:
        with self._lock:
            admission = self._admission
            if admission is None or not admission.permits(
                game_id, canonical_sha256, now, owner_user_id
            ):
                return None
            kinds = (
                ("cover", "artwork")
                if thumbnail
                else ("artwork", "cover", "screenshot")
            )
            images = self._assets.images
            if section is not None:
                if thumbnail:
                    return None
                eligible = tuple(
                    item
                    for item in images
                    if item.provenance.game_id == game_id
                    and item.provenance.use_basis == admission.use_basis
                    and item.provenance.safe_sha256
                    == hashlib.sha256(item.data).hexdigest()
                )
                chosen = body_image(eligible, section, hero_fallback=True)
                images = (chosen,) if chosen is not None else ()
            for kind in kinds:
                for item in images:
                    p = item.provenance
                    if (
                        p.kind != kind
                        or p.game_id != game_id
                        or p.use_basis != admission.use_basis
                        or p.safe_sha256 != hashlib.sha256(item.data).hexdigest()
                    ):
                        continue
                    try:
                        # Reuse bounded decoding, metadata removal and geometry rules.
                        clean = safe_image(
                            item.data,
                            game_id=game_id,
                            kind=p.kind,
                            asset_id=p.asset_id,
                            image_id=p.image_id,
                            size=SIZES[p.kind],
                            fetched_at=now,
                            use_basis=admission.use_basis,
                        )
                    except ValueError:
                        continue
                    return WebImage(clean.data, p.kind, self._synthetic)
            return None

    def expires_at(self) -> str:
        with self._lock:
            if self._admission is None:
                raise ValueError("Web presentation permission unavailable.")
            return self._admission.ends_at.strftime("%Y-%m-%dT%H:%M:%SZ")

    def close(self) -> None:
        with self._lock:
            self._admission = None
            self._assets = AssetBundle()
