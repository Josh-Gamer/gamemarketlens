"""Restricted, non-credential study configuration from the startup snapshot."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from typing import Self

PIN = "GMI_BFF_STUDY_SHA256"
MANIFEST = "GMI_BFF_STUDY_MANIFEST"
REGISTRATION = "GMI_BFF_STUDY_REGISTRATION"
RELEASE = "RENDER_GIT_COMMIT"
FIELDS = (PIN, MANIFEST, REGISTRATION, RELEASE)


@dataclass(frozen=True, slots=True, repr=False)
class Deployment:
    pin: str
    manifest: bytes
    registration: bytes
    release: str

    @classmethod
    def load(cls, source: Mapping[str, str]) -> Self | None:
        # Invalid or incomplete configuration keeps this optional service
        # closed. Never make ordinary report access depend on a study window.
        if PIN not in source:
            return None
        pin, manifest, registration, release = (source.get(name, "") for name in FIELDS)
        if (
            not all(type(v) is str for v in (pin, manifest, registration, release))
            or not re.fullmatch("[0-9a-f]{64}", pin)
            or not re.fullmatch("[0-9a-f]{40}", release)
            or not 0 < len(manifest) <= 262144
            or not 0 < len(registration) <= 262144
        ):
            return None
        try:
            approved = manifest.encode()
            packet = registration.encode()
        except UnicodeError:
            return None
        if (
            max(len(approved), len(packet)) > 262144
            or sha256(approved).hexdigest() != pin
        ):
            return None
        return cls(pin, approved, packet, release)
