"""Fixed-target, session-only Render reader for a local independent observer.

The caller has already verified the key's permissions and the approved service
out of band. No key inspection endpoint, discovery, credential store, log,
HTTP retry, redirect handling or proxy environment.
"""

from __future__ import annotations

import re
import ssl
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass
from datetime import datetime
from http.client import HTTPSConnection
from pathlib import Path
from time import monotonic
from typing import Never

import certifi

from .standing_inventory import (
    _DEPLOYS,
    SAMPLE_SECONDS,
    Evidence,
    Inventory,
    Lane,
    Phase,
    Target,
    Unobserved,
)

_HOST = "api.render.com"
SEND_SECONDS = 8
RESPONSE_SECONDS = 14
_MAX = 131072


@dataclass(frozen=True, slots=True, repr=False)
class Plan:
    """Pinned independently of the deployment's own assertions."""

    target: Target
    directory: Path
    permissions: str
    active: Callable[[Target, Lane, str, Phase], bool]
    turn_clock: Callable[[], datetime] | None = None


class Reader:
    """Own this in the masked desktop process only. Close on window exit."""

    __slots__ = ("_key", "_plan", "_allowed", "_clock", "_proof")

    _proof: Callable[[], AbstractContextManager[None]] | None

    @contextmanager
    def witnessing(
        self, proof: Callable[[], AbstractContextManager[None]]
    ) -> Iterator[None]:
        if self._proof is not None or self._key is None:
            raise Unobserved()
        self._proof = proof
        try:
            yield
        finally:
            self._proof = None

    def __init__(
        self,
        plan: Plan,
        key: str,
        approved: Callable[[Plan], bool],
        clock: Callable[[], datetime],
    ) -> None:
        self._plan = plan
        self._allowed = approved
        self._clock = clock
        self._proof = None
        self._key: bytearray | None = None
        try:
            plan.target.check(clock())
            if (
                not re.fullmatch("[0-9a-f]{64}", plan.permissions)
                or plan.permissions == "0" * 64
                or type(key) is not str
                or not re.fullmatch("[!-~]{16,512}", key)
                or approved(plan) is not True
            ):
                raise Unobserved()
            self._key = bytearray(key, "ascii")
            return
        except Exception:
            pass
        raise Unobserved()

    def __reduce__(self) -> Never:
        raise TypeError("Local observation only.")

    def close(self) -> None:
        k, self._key = self._key, None
        if k is not None:
            k[:] = bytearray(len(k))

    def _current(self, t: Target, lane: Lane, job: str, phase: Phase) -> bool:
        p = self._plan
        if self._key is None or t != p.target or self._allowed(p) is not True:
            return False
        granted = False
        proof = self._proof
        with proof() if proof is not None else nullcontext():
            granted = p.active(t, lane, job, phase) is True
        # A fresh task read can outlast the independent permission.
        return (
            granted
            and self._proof is proof
            and self._allowed(p) is True
            and self._key is not None
        )

    @property
    def plan(self) -> Plan:
        return self._plan

    def current(self, lane: Lane, job: str, phase: Phase) -> bool:
        """No API access. Also enforce the key and current local authority."""
        target = self._plan.target
        try:
            if self._current(target, lane, job, phase):
                target.check(self._clock())
                return True
        except Exception:
            pass
        return False

    def journal(self) -> Inventory:
        """The journal remains locally readable after the key is cleared."""

        def offline(_: str) -> bytes:
            raise Unobserved()

        p = self._plan
        t = p.target
        return Inventory(
            p.directory, t.decision, t.service, self._current, self._clock, offline
        )

    def recorded(self, lane: Lane, job: str, phase: Phase) -> Evidence | None:
        """Read the local record only, never replace a missing or torn result."""
        return self.journal().recorded(self._plan.target, lane, job, phase)

    def sample(
        self,
        lane: Lane,
        job: str,
        phase: Phase,
        *,
        start_before: datetime | None = None,
        reserve: Callable[[], None] | None = None,
    ) -> Evidence:
        p, t = self._plan, self._plan.target
        deadline = monotonic() + SAMPLE_SECONDS

        def check_turn() -> None:
            if phase == "before" and p.turn_clock is not None:
                if start_before is None or p.turn_clock() >= start_before:
                    raise Unobserved()
            if start_before is not None and self._clock() >= start_before:
                raise Unobserved()

        def claim() -> None:
            check_turn()
            if reserve is not None:
                reserve()
                check_turn()

        def fetch(path: str) -> bytes:
            if monotonic() >= deadline or path not in (
                t.path(_DEPLOYS),
                t.path("instances"),
            ):
                raise Unobserved()
            check_turn()
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            ctx.load_verify_locations(cafile=certifi.where())
            link = HTTPSConnection(_HOST, timeout=SEND_SECONDS, context=ctx)
            link.set_debuglevel(0)
            started = monotonic()
            try:
                link.connect()
                if not self._current(t, lane, job, phase) or self._key is None:
                    raise Unobserved()
                t.check(self._clock())
                if (
                    monotonic() >= min(deadline, started + SEND_SECONDS)
                    or link.sock is None
                ):
                    raise Unobserved()
                check_turn()
                link.request(
                    "GET",
                    path,
                    headers={
                        "Accept": "application/json",
                        "Accept-Encoding": "identity",
                        "Cache-Control": "no-cache",
                        "Connection": "close",
                        "Authorization": b"Bearer " + bytes(self._key),
                    },
                )
                with link.getresponse() as r:
                    size = r.getheader("Content-Length")
                    if (
                        r.status != 200
                        or r.getheader("Location") is not None
                        or r.getheader("Content-Encoding", "identity") != "identity"
                        or (r.getheader("Content-Type") or "")
                        .split(";")[0]
                        .strip()
                        .lower()
                        != "application/json"
                        or size is not None
                        and (not size.isdecimal() or int(size) > _MAX)
                        or r.getheader("Age", "0") != "0"
                    ):
                        raise Unobserved()
                    data = r.read(_MAX + 1)
                    if (
                        len(data) > _MAX
                        or size is not None
                        and len(data) != int(size)
                        or monotonic() - started > RESPONSE_SECONDS
                    ):
                        raise Unobserved()
                    return data
            finally:
                link.close()

        def live() -> bool:
            check_turn()
            return (
                self._key is not None
                and self._allowed(p) is True
                and self._key is not None
                and monotonic() < deadline
            )

        try:
            paired = (
                type(self) is Reader
                and self._proof is not None
                and p.turn_clock is not None
                and lane == "name"
                and phase == "before"
            )
            return Inventory(
                p.directory, t.decision, t.service, self._current, self._clock, fetch
            )._sample(
                t,
                lane,
                job,
                phase,
                before_claim=claim,
                local_guard=live if paired else None,
            )
        except Exception:
            self.close()
        raise Unobserved()
