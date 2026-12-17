"""Independent deployment checks for the local standing observer only.

Use one protected journal per decision, across local process restarts and
both remaining cycles. Never infer retirement, authorization, tenant identity
or provider capacity solely from a successful dashboard response.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest

type Phase = Literal["before", "after"]
type Lane = Literal["name", "identity", "profile", "prepared", "web", "pdf"]
type Fetch = Callable[[str], bytes]

_ALLOWED = (
    "created",
    "queued",
    "build_in_progress",
    "pre_deploy_in_progress",
    "update_in_progress",
    "live",
)
_DEPLOYS = "deploys?" + urlencode({"status": _ALLOWED, "limit": 2}, doseq=True)
_MAX_PAIRS = 34


class Unobserved(Exception):
    """Insufficient evidence. Stop the affected request, never retry in place."""


def _pin(text: str) -> bool:
    return (
        type(text) is str
        and text != "0" * 64
        and re.fullmatch("[0-9a-f]{64}", text) is not None
    )


@dataclass(frozen=True, repr=False)
class Target:
    """Expected values from the approved deployment and separate boot check."""

    decision: str
    service: str
    cycle: int
    scope: str
    deployment: str
    build: str
    instance: str
    created: datetime
    boot: str
    start: datetime
    until: datetime

    def check(self, now: datetime) -> None:
        for t in (self.created, self.start, self.until, now):
            require_utc(t)
        if (
            not all(_pin(p) for p in (self.decision, self.scope, self.boot))
            or len({self.decision, self.scope, self.boot}) != 3
            or type(self.cycle) is not int
            or self.cycle not in (2, 3)
            or not re.fullmatch("srv-[a-z0-9]{10,60}", self.service)
            or not re.fullmatch("dep-[a-z0-9]{10,60}", self.deployment)
            or not re.fullmatch("[a-f0-9]{40}", self.build)
            or not re.fullmatch("[A-Za-z0-9_-]{3,128}", self.instance)
            or not self.created <= now
            or not self.start <= now < self.until
            or self.until - self.start > timedelta(hours=3)
        ):
            raise Unobserved()

    def path(self, part: str) -> str:
        if part not in (_DEPLOYS, "instances"):
            raise Unobserved()
        return "/v1/services/" + self.service + "/" + part


@dataclass(frozen=True)
class Evidence:
    sampled: datetime
    through: datetime
    sequence: int
    proof: str


def _stamp(value: object) -> datetime:
    if type(value) is not str or not ("T" in value and value.endswith(("Z", "+00:00"))):
        raise Unobserved()
    moment = datetime.fromisoformat(value)
    require_utc(moment)
    return moment.astimezone(UTC)


def _unique(items: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(items)
    if len(items) != len(obj):
        raise Unobserved()
    return obj


def _reject(_: str) -> object:
    raise Unobserved()


def _one(data: bytes) -> dict[str, object]:
    if type(data) is not bytes or len(data) > 131072:
        raise Unobserved()
    rows = json.loads(
        data.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_reject
    )
    if type(rows) is not list or len(rows) != 1 or type(rows[0]) is not dict:
        raise Unobserved()
    return dict(rows[0])


def _live(data: bytes, t: Target, at: datetime) -> str:
    deploy = _one(data)["deploy"]
    if not isinstance(deploy, dict) or (
        deploy["id"] != t.deployment
        or deploy["status"] != "live"
        or deploy["commit"]["id"] != t.build
        or not _stamp(deploy["startedAt"])
        <= t.created
        <= _stamp(deploy["finishedAt"])
        <= at
    ):
        raise Unobserved()
    return digest([t.deployment, t.build, deploy["startedAt"], deploy["finishedAt"]])


def _ready(data: bytes, t: Target) -> str:
    row = _one(data)
    if (
        row["id"] != t.instance
        or _stamp(row["createdAt"]) != t.created
        or row["status"] != "RUNNING"
        or row["ready"] is not True
    ):
        raise Unobserved()
    return digest([t.instance, t.created.isoformat(), "RUNNING", True])


def _mark(path: Path, value: str) -> None:
    import os

    with path.open("xb") as f:
        f.write(value.encode("ascii"))
        f.flush()
        os.fsync(f.fileno())


@dataclass(frozen=True, repr=False)
class Inventory:
    """One pre-provisioned decision directory. Never auto-create on startup.

    The trusted process validates the pinned directory and key permissions.
    Debit both reads before either GET. A torn or unfinished pair blocks
    further calls until independent reconciliation. No network retry.
    """

    directory: Path
    decision: str
    service: str
    current: Callable[[Target, Lane, str, Phase], bool]
    now: Callable[[], datetime]
    fetch: Fetch

    @staticmethod
    def identity(decision: str, service: str) -> str:
        return digest(["standing-inventory-v1", decision, service, _MAX_PAIRS])

    def _history(self) -> list[tuple[str, Evidence | None]]:
        """Read only complete cuts from the protected controller directory."""
        home = self.directory
        root = self.identity(self.decision, self.service)
        if (
            home.is_symlink()
            or home.is_junction()
            or not home.is_dir()
            or (home / "authority").read_bytes() != root.encode("ascii")
        ):
            raise Unobserved()
        previous = root
        rows: list[tuple[str, Evidence | None]] = []
        for n in range(1, _MAX_PAIRS + 1):
            started = home / f"{n}.start"
            if not started.exists():
                break
            prior = started.read_bytes().decode("ascii")
            if not _pin(prior) or (home / (prior + ".event")).read_bytes() != digest(
                [root, n, previous]
            ).encode("ascii"):
                raise Unobserved()
            raw = (home / f"{n}.done").read_bytes().decode("ascii")
            if "|" not in raw:
                # Old complete pairs still debit this decision. They have no
                # timestamps and can never serve as current observations.
                proof, binding = raw.split(":")
                if (
                    rows
                    and rows[-1][1] is not None
                    or not _pin(proof)
                    or binding != digest([root, n, prior, proof])
                ):
                    raise Unobserved()
                rows.append((prior, None))
                previous = prior
                continue
            if n % 2 == 0 and rows[-1][1] is None:
                raise Unobserved()
            proof, start, end, binding = raw.split("|")
            item = Evidence(_stamp(start), _stamp(end), n, proof)
            if (
                not _pin(proof)
                or binding != digest([root, n, prior, proof, start, end])
                or not timedelta()
                <= item.through - item.sampled
                < timedelta(seconds=30)
                or rows
                and rows[-1][1] is not None
                and rows[-1][1].through > item.sampled
            ):
                raise Unobserved()
            rows.append((prior, item))
            previous = prior
        if (
            len(list(home.iterdir())) != 1 + 3 * len(rows)
            or len(rows) % 2
            and rows[-1][1] is None
        ):
            raise Unobserved()
        return rows

    def debits(self) -> int:
        """Count complete pairs of reads, including earlier journal formats."""
        try:
            return len(self._history())
        except Exception:
            pass
        raise Unobserved()

    def _pair(self, t: Target, lane: Lane, job: str, phase: Phase) -> str:
        if (
            self.service != t.service
            or self.decision != t.decision
            or lane not in ("name", "identity", "profile", "prepared", "web", "pdf")
            or phase not in ("before", "after")
            or not _pin(job)
        ):
            raise Unobserved()
        return digest(
            [
                t.decision,
                t.scope,
                t.cycle,
                t.boot,
                t.deployment,
                t.instance,
                t.build,
                t.created.isoformat(),
                t.start.isoformat(),
                t.until.isoformat(),
                lane,
                job,
            ]
        )

    def recorded(
        self, t: Target, lane: Lane, job: str, phase: Phase
    ) -> Evidence | None:
        """No network, no authority. Reconcile loss of a local acknowledgement."""
        try:
            event = digest([self._pair(t, lane, job, phase), phase])
            for prior, item in self._history():
                if prior == event:
                    if item is None:
                        raise Unobserved()
                    t.check(item.sampled)
                    t.check(item.through)
                    if (item.sequence % 2 == 1) != (phase == "before"):
                        raise Unobserved()
                    return item
            return None
        except Exception:
            pass
        raise Unobserved()

    def _claim(self, event: str, pair: str, phase: Phase, begin: datetime) -> int:
        root = self.identity(self.decision, self.service)
        rows = self._history()
        n = len(rows) + 1
        previous = rows[-1][0] if rows else root
        if (
            n > _MAX_PAIRS
            or (phase == "before") != (n % 2 == 1)
            or n % 2 == 0
            and previous != digest([pair, "before"])
            or rows
            and rows[-1][1] is not None
            and rows[-1][1].through > begin
        ):
            raise Unobserved()
        # Exclusive creation wins. Torn or competing markers stop the journal.
        _mark(self.directory / (event + ".event"), digest([root, n, previous]))
        _mark(self.directory / f"{n}.start", event)
        return n

    def sample(self, t: Target, lane: Lane, job: str, phase: Phase) -> Evidence:
        try:
            pair = self._pair(t, lane, job, phase)
            begin = last = self.now()
            t.check(begin)

            def check() -> datetime:
                nonlocal last
                if self.current(t, lane, job, phase) is not True:
                    raise Unobserved()
                now = self.now()
                t.check(now)
                if now < last or now - begin >= timedelta(seconds=30):
                    raise Unobserved()
                last = now
                return now

            check()
            event = digest([pair, phase])
            slot = self._claim(event, pair, phase, begin)
            check()
            live = _live(self.fetch(t.path(_DEPLOYS)), t, begin)
            check()
            ready = _ready(self.fetch(t.path("instances")), t)
            end = check()
            stamp = digest(
                [
                    "inventory-cut-v1",
                    event,
                    t.scope,
                    t.cycle,
                    lane,
                    t.boot,
                    t.service,
                    live,
                    ready,
                    begin.isoformat(),
                    end.isoformat(),
                    slot,
                ]
            )
            check()
            root = self.identity(self.decision, self.service)
            fields = (stamp, begin.isoformat(), end.isoformat())
            mark = digest([root, slot, event, *fields])
            _mark(self.directory / f"{slot}.done", "|".join((*fields, mark)))
            item = Evidence(begin, end, slot, stamp)
            if self.recorded(t, lane, job, phase) != item:
                raise Unobserved()
            return item
        except Exception:
            pass
        raise Unobserved()
