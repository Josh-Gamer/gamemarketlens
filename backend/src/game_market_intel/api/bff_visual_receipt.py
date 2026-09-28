"""Small private response receipt, without credentials or report content."""

import base64
import hashlib
import json
from dataclasses import asdict

from game_market_intel.publication.saved_visual import VisualPreparation


def visual_headers(
    preparation: VisualPreparation,
    delivered: bytes,
) -> dict[str, str]:
    provenance = []
    for image in preparation.bundle.images:
        item = asdict(image.provenance)
        item.pop("use_basis")  # Already recorded in the authorized contract/PDF.
        provenance.append(item)
    receipt = json.dumps(
        {
            "version": 1,
            "use": preparation.use,
            "consumed": preparation.consumed,
            "cache_reused": preparation.cache_reused,
            "requests": dict(preparation.bundle.requests),
            "cleanup": preparation.bundle.cleanup,
            "stopped_after": preparation.bundle.stopped_after,
            "last_http_status": preparation.bundle.last_http_status,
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
        "X-GML-Image-Expires": preparation.owner.config.ends_at.strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
    }
