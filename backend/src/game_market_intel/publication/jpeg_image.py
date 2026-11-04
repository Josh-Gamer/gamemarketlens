"""Embed sanitized saved JPEG streams without decoding pixels just for cache keys."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field

from PIL import Image
from reportlab.lib.utils import ImageReader  # type: ignore[import-untyped]

from game_market_intel.publication.assets import SafeImage


@dataclass(frozen=True, repr=False)
class SavedJpeg:
    data: bytes = field(repr=False)

    def __str__(self) -> str:
        # Canvas hashes this identity; PDFImageXObject consumes jpeg_fh directly.
        # Derive it from bytes, never a caller-supplied URL or provenance label.
        return "GML-saved-jpeg-" + hashlib.sha256(self.data).hexdigest()

    def jpeg_fh(self) -> io.BytesIO:
        return io.BytesIO(self.data)


def image_reader(image: SafeImage) -> SavedJpeg | ImageReader:
    # safe_image already strips metadata, checks pixels and produces RGB JPEG.
    # Retained legacy PNG/other modes keep their original rendering path.
    with Image.open(io.BytesIO(image.data)) as header:
        if header.format == "JPEG" and header.mode == "RGB":
            if header.size != (image.provenance.width, image.provenance.height):
                raise ValueError("Saved image dimensions do not match provenance.")
            return SavedJpeg(image.data)
    return ImageReader(io.BytesIO(image.data))
