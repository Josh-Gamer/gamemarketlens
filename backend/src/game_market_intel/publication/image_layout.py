"""Read-only placement of existing target assets; no acquisition or evidence claims."""

from __future__ import annotations

import hashlib
from typing import Literal

from game_market_intel.publication.assets import SafeImage

type BodyImageSlot = Literal["positioning", "experience"]


def body_image(
    images: tuple[SafeImage, ...],
    slot: BodyImageSlot,
    *,
    hero_fallback: bool = False,
) -> SafeImage | None:
    """Keep each screenshot once, excluding title artwork and duplicate assets."""
    if slot not in ("positioning", "experience"):
        raise ValueError("Unknown image placement.")
    reserved = tuple(image for image in images if image.provenance.kind != "screenshot")
    if hero_fallback and not reserved:
        reserved = images[:1]
    hashes = {hashlib.sha256(image.data).digest() for image in reserved}
    identities = {
        (image.provenance.game_id, image.provenance.image_id) for image in reserved
    }
    shots: list[SafeImage] = []
    for image in images:
        if image.provenance.kind != "screenshot":
            continue
        digest = hashlib.sha256(image.data).digest()
        identity = (image.provenance.game_id, image.provenance.image_id)
        if digest in hashes or identity in identities:
            continue
        hashes.add(digest)
        identities.add(identity)
        shots.append(image)
    index = 0 if slot == "positioning" else 1
    return shots[index] if index < len(shots) else None
