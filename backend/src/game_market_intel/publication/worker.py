"""Isolated, bounded stdin-to-PDF worker; no network clients or template paths."""

from __future__ import annotations

import base64
import hashlib
import sys

from pydantic import Field

from game_market_intel.publication.assets import (
    MAX_TOTAL_BYTES,
    AssetBundle,
    AssetProvenance,
    SafeImage,
)
from game_market_intel.publication.model import Publication, PublicationLimit
from game_market_intel.sources.itad_projection import Closed

MEMORY_BYTES = 192 * 1024 * 1024
MAX_INPUT_BYTES = 16 * 1024 * 1024


class EncodedImage(Closed):
    data: str = Field(max_length=4 * 1024 * 1024)
    provenance: AssetProvenance


class RenderInput(Closed):
    publication: Publication
    images: tuple[EncodedImage, ...] = Field(max_length=3)
    asset_status: str = Field(max_length=500)


def main() -> int:
    try:
        from game_market_intel.publication.process_limits import constrain

        constrain()
        payload = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(payload) > MAX_INPUT_BYTES:
            raise PublicationLimit()
        value = RenderInput.model_validate_json(payload, strict=True)
        images = []
        for encoded in value.images:
            data = base64.b64decode(encoded.data, validate=True)
            if hashlib.sha256(data).hexdigest() != encoded.provenance.safe_sha256:
                raise ValueError("Image integrity failed.")
            images.append(SafeImage(data, encoded.provenance))
        if sum(len(image.data) for image in images) > MAX_TOTAL_BYTES:
            raise PublicationLimit()
        from game_market_intel.publication.renderer import render_pdf

        pdf = render_pdf(
            value.publication,
            AssetBundle(tuple(images), value.asset_status),
        )
        sys.stdout.buffer.write(pdf)
        return 0
    except PublicationLimit:
        return 20
    except Exception:
        # No input, path, secret, provider response or traceback on private pipes.
        return 21


if __name__ == "__main__":
    raise SystemExit(main())
