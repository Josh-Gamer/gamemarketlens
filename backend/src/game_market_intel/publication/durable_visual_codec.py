"""Bounded private bundle format. No executable deserialization or URL fetching."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict
from datetime import datetime

from game_market_intel.publication.assets import (
    MAX_IMAGE_BYTES,
    MAX_TOTAL_BYTES,
    SIZES,
    AssetBundle,
    AssetProvenance,
    SafeImage,
    image_url,
    safe_image,
)
from game_market_intel.publication.visual_configuration import (
    SavedReportVisualConfiguration,
)

MAGIC = b"GMLIMG02"
MAX_METADATA_BYTES = 12_288
MAX_CACHE_BYTES = MAX_TOTAL_BYTES + MAX_METADATA_BYTES + 12


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Invalid private visual cache.")
        result[key] = value
    return result


def _validate(image: SafeImage, config: SavedReportVisualConfiguration) -> None:
    p = image.provenance
    if (
        p.game_id != config.game_id
        or p.use_basis != config.use_basis
        or p.kind not in SIZES
        or p.size != SIZES[p.kind]
        or type(p.asset_id) is not int
        or p.asset_id <= 0
        or p.source_url != image_url(p.image_id, p.size)
        or type(p.received_bytes) is not int
        or not 1 <= p.received_bytes <= MAX_IMAGE_BYTES
        or type(p.safe_bytes) is not int
        or p.safe_bytes != len(image.data)
        or not 1 <= p.safe_bytes <= MAX_IMAGE_BYTES
        or re.fullmatch(r"[0-9a-f]{64}", p.received_sha256) is None
        or p.safe_sha256 != hashlib.sha256(image.data).hexdigest()
    ):
        raise ValueError("Invalid private visual cache.")
    fetched = datetime.fromisoformat(p.fetched_at)
    if fetched.tzinfo is None or not config.starts_at <= fetched < config.ends_at:
        raise ValueError("Invalid private visual cache.")
    # Revalidate bounded decoding without replacing the original safe bytes/hash.
    checked = safe_image(
        image.data,
        game_id=p.game_id,
        kind=p.kind,
        asset_id=p.asset_id,
        image_id=p.image_id,
        size=p.size,
        fetched_at=fetched,
        use_basis=p.use_basis,
    )
    if (p.width, p.height) != (checked.provenance.width, checked.provenance.height):
        raise ValueError("Invalid private visual cache.")


def encode_bundle(bundle: AssetBundle, config: SavedReportVisualConfiguration) -> bytes:
    if not 1 <= len(bundle.images) <= 3:
        raise ValueError("Invalid private visual cache.")
    metadata = json.dumps(
        [asdict(item.provenance) for item in bundle.images],
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    if len(metadata) > MAX_METADATA_BYTES:
        raise ValueError("Invalid private visual cache.")
    data = MAGIC + len(metadata).to_bytes(4, "big") + metadata
    data += b"".join(item.data for item in bundle.images)
    # One validator governs both storage and release.
    decode_bundle(data, config)
    return data


def decode_bundle(data: bytes, config: SavedReportVisualConfiguration) -> AssetBundle:
    try:
        if type(data) is not bytes or not 12 < len(data) <= MAX_CACHE_BYTES:
            raise ValueError()
        size = int.from_bytes(data[8:12], "big")
        if data[:8] != MAGIC or not 1 <= size <= MAX_METADATA_BYTES:
            raise ValueError()
        rows = json.loads(data[12 : 12 + size], object_pairs_hook=_unique)
        if type(rows) is not list or not 1 <= len(rows) <= 3:
            raise ValueError()
        offset = 12 + size
        images: list[SafeImage] = []
        kinds: set[str] = set()
        for row in rows:
            if type(row) is not dict or set(row) != set(
                AssetProvenance.__dataclass_fields__
            ):
                raise ValueError()
            for key in (
                "game_id",
                "asset_id",
                "width",
                "height",
                "received_bytes",
                "safe_bytes",
            ):
                if type(row[key]) is not int:
                    raise ValueError()
            if any(type(value) not in (str, int) for value in row.values()):
                raise ValueError()
            for key in set(row) - {
                "game_id",
                "asset_id",
                "width",
                "height",
                "received_bytes",
                "safe_bytes",
            }:
                if type(row[key]) is not str:
                    raise ValueError()
            p = AssetProvenance(**row)
            if (
                p.kind in kinds
                and p.kind != "screenshot"
                or any(
                    (item.provenance.kind, item.provenance.image_id)
                    == (p.kind, p.image_id)
                    for item in images
                )
                or not 1 <= p.safe_bytes <= MAX_IMAGE_BYTES
            ):
                raise ValueError()
            kinds.add(p.kind)
            item = SafeImage(data[offset : offset + p.safe_bytes], p)
            offset += p.safe_bytes
            _validate(item, config)
            images.append(item)
        if offset != len(data) or sum(len(i.data) for i in images) > MAX_TOTAL_BYTES:
            raise ValueError()
        return AssetBundle(
            tuple(images),
            "Private saved game images.",
            (),
            "not_requested",
            "durable_cache_reused",
        )
    except Exception:
        raise ValueError("Invalid private visual cache.") from None
