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
    Evidence,
    Inventory,
    Lane,
    Phase,
    Retained,
    Target,
    Unobserved,
)
from .standing_observation import LEGACY, Timer, budget
from .standing_render_socket import configure

_HOST = "api.render.com"
SEND_SECONDS = LEGACY.send
RESPONSE_SECONDS = LEGACY.response
_MAX = 131072


@dataclass(frozen=True, slots=True, repr=False)
class Plan:
    """Pinned independently of the deployment's own assertions."""

    target: Target
    directory: Path
    permissions: str
    active: Callable[[Target, Lane, str, Phase], bool]
    turn_clock: Callable[[], datetime] | None = None
    retained: Retained | None = None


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

    def _current(
        self, t: Target, lane: Lane, job: str, phase: Phase, timer: Timer | None = None
    ) -> bool:
        p = self._plan
        if self._key is None:
            raise Unobserved.refused("closed", timer)
        if t != p.target:
            raise Unobserved.refused("binding", timer)

        def part(label: str) -> AbstractContextManager[None]:
            return timer.part(label) if timer is not None else nullcontext()

        with part("allow_start"):
            if self._allowed(p) is not True:
                raise Unobserved.refused("approval", timer)
        proof = self._proof
        with part("proof"), proof() if proof is not None else nullcontext():
            if p.active(t, lane, job, phase) is not True:
                raise Unobserved.refused("activity", timer)
        if self._proof is not proof:
            raise Unobserved.refused("binding", timer)
        with part("allow_end"):
            if self._allowed(p) is not True:
                raise Unobserved.refused("recheck", timer)
        if self._key is None:
            raise Unobserved.refused("closed", timer)
        return True

    @property
    def plan(self) -> Plan:
        return self._plan

    def current(self, lane: Lane, job: str, phase: Phase) -> bool:
        """No API access. Also enforce the key and current local authority."""
        try:
            return self.require_current(lane, job, phase)
        except Exception:
            return False

    def require_current(self, lane: Lane, job: str, phase: Phase) -> bool:
        target = self._plan.target
        try:
            if not self._current(target, lane, job, phase):
                raise Unobserved.refused("activity")
            now = self._clock()
            if now >= target.until:
                raise Unobserved.refused("target")
            target.check(now)
            return True
        except Exception as error:
            stopped = Unobserved.sanitized(error)
        raise stopped

    def journal(self) -> Inventory:
        """The journal remains locally readable after the key is cleared."""

        def offline(_: str) -> bytes:
            raise Unobserved()

        p = self._plan
        t = p.target
        return Inventory(
            p.directory,
            t.decision,
            t.service,
            self._current,
            self._clock,
            offline,
            p.retained,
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
        begin = monotonic()
        limits = budget(t.cycle)
        deadline = begin + limits.sample
        timer = Timer(begin, deadline, begin)

        def check_turn() -> None:
            if phase == "before" and p.turn_clock is not None:
                if start_before is None:
                    raise Unobserved.refused("binding", timer)
                if p.turn_clock() >= start_before:
                    raise Unobserved.refused("turn_clock", timer)
            if start_before is not None and self._clock() >= start_before:
                raise Unobserved.refused("turn", timer)

        def claim() -> None:
            check_turn()
            timer.remaining()
            if reserve is not None:
                reserve()
                check_turn()
                timer.remaining()

        def fetch(path: str) -> bytes:
            if path not in (t.path(_DEPLOYS), t.path("instances")):
                raise Unobserved()
            timer.step("context", "deploy" if path == t.path(_DEPLOYS) else "instance")
            check_turn()
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            ctx.load_verify_locations(cafile=certifi.where())
            configure(ctx, timer.remaining, started=timer.sending)
            started = monotonic()
            now = self._clock()
            timer.restrict("target", started + (t.until - now).total_seconds())
            if start_before is not None:
                if p.turn_clock is not None and phase == "before":
                    now = max(now, p.turn_clock())
                timer.restrict("turn", started + (start_before - now).total_seconds())
            timer.step("connect")
            timer.request("send", started + limits.send)
            link = HTTPSConnection(_HOST, timeout=timer.remaining(), context=ctx)
            link.set_debuglevel(0)
            try:
                link.connect()
                timer.remaining()
                timer.step("authority")
                if not self._current(t, lane, job, phase, timer) or self._key is None:
                    raise Unobserved.refused("closed", timer)
                t.check(self._clock())
                if link.sock is None:
                    raise Unobserved()
                check_turn()
                timer.remaining()
                timer.step("send")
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
                timer.remaining()
                timer.step("head")
                timer.request("response", started + limits.response)
                with link.getresponse() as r:
                    timer.remaining()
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
                    timer.step("body")
                    data = r.read(_MAX + 1)
                    timer.remaining()
                    if len(data) > _MAX or size is not None and len(data) != int(size):
                        raise Unobserved()
            except Exception as error:
                timer.finish(error)
                raise
            finally:
                if timer.failure is None:
                    timer.step("close")
                link.close()
            timer.step("verify")
            timer.complete()
            return data

        def live() -> bool:
            check_turn()
            if self._key is None:
                raise Unobserved.refused("closed", timer)
            if self._allowed(p) is not True or self._key is None:
                raise Unobserved.refused("recheck", timer)
            timer.remaining()
            return True

        try:
            paired = (
                type(self) is Reader
                and self._proof is not None
                and p.turn_clock is not None
                and lane == "name"
                and phase == "before"
            )
            journal = Inventory(
                p.directory,
                t.decision,
                t.service,
                lambda t, kind, key, step: self._current(t, kind, key, step, timer),
                self._clock,
                fetch,
                p.retained,
            )
            # Every TLS fetch still checks the full live task after dial.
            # Keep the paired entry and final approval on all four lanes.
            guarded = paired or (
                type(self) is Reader
                and limits is not LEGACY
                and p.turn_clock is not None
                and lane in ("name", "profile")
            )
            with timer.scope():
                return journal._sample(
                    t,
                    lane,
                    job,
                    phase,
                    before_claim=claim,
                    local_guard=live if guarded else None,
                    timer=timer,
                )
        except Exception as error:
            stopped = Unobserved.sanitized(error, timer)
            self.close()
        raise stopped
