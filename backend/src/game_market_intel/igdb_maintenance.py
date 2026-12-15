"""Deny new IGDB application grants for the lifetime of one service process.

Install before application construction. This is one participant in a drain.
It cannot report the state of other boots, release a grant or admit a caller.
"""

from __future__ import annotations

import hashlib
import json
import re
from threading import Lock


class IssuanceHold:
    def __init__(self) -> None:
        self._guard = Lock()
        self._bound = False
        self._proof: str | None = None
        self._audience: str | None = None

    def audience(self) -> str | None:
        with self._guard:
            return self._audience

    def bind(self, pin: str | None, *, audience: str | None = None) -> str:
        """A deployment supplies a non-secret control digest or omits the field."""
        if pin is not None and (
            type(pin) is not str
            or re.fullmatch("[0-9a-f]{64}", pin) is None
            or pin == "0" * 64
        ):
            raise ValueError("Invalid IGDB maintenance reference.")
        if audience is not None and (
            pin is None
            or type(audience) is not str
            or not re.fullmatch("[0-9a-f]{64}", audience)
            or audience == "0" * 64
        ):
            raise ValueError("Invalid IGDB search audience.")
        proof = (
            hashlib.sha256(b"igdb-hold-v1:" + pin.encode("ascii")).hexdigest()
            if pin is not None
            else None
        )
        with self._guard:
            if self._bound and (self._proof, self._audience) != (proof, audience):
                raise ValueError("An IGDB policy change needs a new process.")
            self._audience = audience
            self._proof = proof
            self._bound = True
        return json.dumps(
            {
                "event": "igdb_issuance_policy",
                "version": 1,
                "held": proof is not None,
                "reference": proof,
            },
            separators=(",", ":"),
        )

    def matches(self, reference: str) -> bool:
        """Only the exact, already installed hold can match a reviewed cut."""
        with self._guard:
            return self._bound and self._proof is not None and self._proof == reference

    def reference(self) -> str | None:
        """The public boot commitment. It cannot install or lift the hold."""
        with self._guard:
            return self._proof

    def held(self) -> bool:
        # A running service that has started ordinary work cannot later claim that it
        # was fenced at boot. Non-Render entry points have no implicit hold.
        with self._guard:
            self._bound = True
            return self._proof is not None


issuance = IssuanceHold()
