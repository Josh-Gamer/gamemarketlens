"""Small private response receipt, without credentials or report content."""

import base64
import hashlib
import json
from dataclasses import asdict

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.saved_image_read import SavedImageRead
from game_market_intel.publication.saved_visual import VisualPreparation


def visual_headers(
    preparation: VisualPreparation,
    delivered: bytes,
) -> dict[str, str]:
    return _headers(
        preparation.bundle,
        preparation.use,
        preparation.consumed,
        preparation.cache_reused,
        preparation.owner.config.ends_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        delivered,
    )


def saved_image_headers(read: SavedImageRead, delivered: bytes) -> dict[str, str]:
    if read.configuration is None:
        raise ValueError("Saved image receipt is unavailable.")
    return _headers(
        read.bundle,
        read.use,
        False,
        True,
        read.configuration.release_ends_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        delivered,
    )


def _headers(
    bundle: AssetBundle,
    use: str,
    consumed: bool,
    reused: bool,
    expires: str,
    delivered: bytes,
) -> dict[str, str]:
    provenance = []
    for image in bundle.images:
        item = asdict(image.provenance)
        item.pop("use_basis")  # Already recorded in the authorized contract/PDF.
        provenance.append(item)
    receipt = json.dumps(
        {
            "version": 1,
            "use": use,
            "consumed": consumed,
            "cache_reused": reused,
            "requests": dict(bundle.requests),
            "cleanup": bundle.cleanup,
            "stopped_after": bundle.stopped_after,
            "last_http_status": bundle.last_http_status,
            "images": provenance,
            "delivered_bytes": len(delivered),
            "delivered_sha256": hashlib.sha256(delivered).hexdigest(),
        },
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("ascii")
    encoded = base64.urlsafe_b64encode(receipt).decode("ascii")
    if len(encoded) > 8192:
        raise ValueError("Visual receipt exceeds limit.")
    return {
        "X-GML-Visual-Receipt": encoded,
        "X-GML-Image-Expires": expires,
    }
