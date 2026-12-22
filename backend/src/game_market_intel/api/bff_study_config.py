"""Restricted, non-credential study configuration from the startup snapshot."""

from __future__ import annotations

import base64
import re
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    from game_market_intel.api.bff_study_release import Clearance
    from game_market_intel.services.experiment_repair import Association

CLEARANCE = "GMI_BFF_STUDY_CLEARANCE"
REPAIR = "GMI_BFF_STUDY_REPAIR"
PIN = "GMI_BFF_STUDY_SHA256"
MANIFEST = "GMI_BFF_STUDY_MANIFEST"
REGISTRATION = "GMI_BFF_STUDY_REGISTRATION"
RELEASE = "RENDER_GIT_COMMIT"
FIELDS = (PIN, MANIFEST, REGISTRATION, RELEASE)

# One startup variable must fit the same restricted handoff as before.
# Compression is transport only. Hashing and authorization use the original bytes.
_PACKED = "gml-manifest-z1:"
_HANDOFF = 120 * 1024
_MAX_BYTES = 262144


def manifest_value(raw: bytes) -> str:
    """Encode a validated manifest for the startup snapshot, never a credential."""
    if not 0 < len(raw) <= _MAX_BYTES:
        raise ValueError("Invalid study manifest length.")
    value = raw.decode("utf-8")
    if len(raw) <= _HANDOFF:
        if value.startswith(_PACKED):
            raise ValueError("Reserved study manifest marker.")
        return value
    packed = _PACKED + base64.b64encode(zlib.compress(raw)).decode("ascii")
    if len(packed) > _HANDOFF:
        raise ValueError("Study manifest exceeds the handoff limit.")
    return packed


def _unpack(value: str) -> bytes:
    if not value.startswith(_PACKED):
        return value.encode()
    if len(value) > _HANDOFF:
        raise ValueError("Oversized study manifest envelope.")
    data = value.removeprefix(_PACKED).encode("ascii")
    payload = base64.b64decode(data, validate=True)
    if base64.b64encode(payload) != data:
        raise ValueError("Noncanonical study manifest encoding.")
    reader = zlib.decompressobj()
    raw = reader.decompress(payload, _MAX_BYTES + 1)
    if (
        not _HANDOFF < len(raw) <= _MAX_BYTES
        or not reader.eof
        or reader.unconsumed_tail
        or reader.unused_data
    ):
        raise ValueError("Invalid study manifest stream.")
    raw.decode("utf-8")
    return raw


@dataclass(frozen=True, slots=True, repr=False)
class Deployment:
    pin: str
    manifest: bytes
    registration: bytes
    release: str
    repair: Association | None = None
    clearance: Clearance | None = None

    @property
    def manifest_pin(self) -> str:
        if self.repair is None:
            return self.pin
        if self.repair.key != self.pin or self.repair.execution != self.release:
            raise PermissionError("Different study repair.")
        return self.repair.manifest

    @classmethod
    def load(cls, source: Mapping[str, str]) -> Self | None:
        # Invalid or incomplete configuration keeps this optional service
        # closed. Never make ordinary report access depend on a study window.
        if PIN not in source:
            return None
        if CLEARANCE in source:
            from game_market_intel.api.bff_study_release import Clearance

            raw = source[CLEARANCE]
            if (
                any(k in source for k in (REPAIR, MANIFEST, REGISTRATION))
                or type(raw) is not str
                or not 0 < len(raw) <= 3072
            ):
                return None
            try:
                grant = Clearance.model_validate_json(raw)
                if (
                    grant.model_dump_json() != raw
                    or source[PIN] != grant.key
                    or source.get(RELEASE) != grant.execution
                ):
                    return None
            except ValueError:
                return None
            return cls(grant.key, b"", b"", grant.execution, clearance=grant)
        pin, manifest, registration, release = (source.get(name, "") for name in FIELDS)
        if (
            not all(type(v) is str for v in (pin, manifest, registration, release))
            or not re.fullmatch("[0-9a-f]{64}", pin)
            or not re.fullmatch("[0-9a-f]{40}", release)
            or not 0 < len(manifest) <= _MAX_BYTES
            or not 0 < len(registration) <= _MAX_BYTES
        ):
            return None
        try:
            approved = _unpack(manifest)
            packet = registration.encode()
        except (ValueError, zlib.error):
            return None
        if max(len(approved), len(packet)) > _MAX_BYTES:
            return None
        repair: Association | None = None
        if REPAIR in source:
            from pydantic import TypeAdapter

            from game_market_intel.services.experiment_repair import Association

            raw = source[REPAIR]
            if type(raw) is not str or not 0 < len(raw) <= 2048:
                return None
            try:
                repair = TypeAdapter(Association).validate_json(raw)
                if repair.model_dump_json() != raw:
                    return None
            except ValueError:
                return None
        result = cls(pin, approved, packet, release, repair)
        try:
            expected = result.manifest_pin
        except PermissionError:
            return None
        return result if sha256(approved).hexdigest() == expected else None
