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
from inspect import getattr_static
from pathlib import Path
from typing import TYPE_CHECKING, Literal, NamedTuple, Protocol
from urllib.parse import urlencode

from game_market_intel.api.bff_standing_instance import instance_pin
from game_market_intel.api.bff_tenth_wait import CONTINUATION_CYCLES
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.standing_history import MAX_CYCLE

from .standing_observation import (
    CONTINUATION,
    LEGACY,
    Failure,
    Timer,
    budget,
    validated,
)

type Phase = Literal["before", "after"]
type Lane = Literal["name", "identity", "profile", "prepared", "web", "pdf"]
type Fetch = Callable[[str], bytes]

if TYPE_CHECKING:
    from game_market_intel.api.bff_standing_observer import Installation
    from game_market_intel.storage.postgresql.standing_history import Interval


class Retained(Protocol):
    """The independently pinned hold, never a completed observation."""

    def verify(
        self, directory: Path, decision: str, service: str
    ) -> tuple[str, int]: ...

    def verify_prior(
        self, binding: Installation, previous: Interval, target: Target, directory: Path
    ) -> Path: ...


class Segment(NamedTuple):
    root: str
    held: int


SAMPLE_SECONDS = LEGACY.sample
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
_CYCLE_DIGITS = len(str(MAX_CYCLE))


class Unobserved(Exception):
    """Insufficient evidence. Stop the affected request, never retry in place."""

    observation: Failure | None = None

    @staticmethod
    def refused(reason: str, timer: Timer | None = None) -> Unobserved:
        error = Unobserved()
        operation = "pair" if timer is None else timer.operation
        stage = "authority" if timer is None else timer.stage
        error.observation = validated(Failure(operation, stage, reason))
        return error

    def schedule_rule(self) -> str | None:
        fields = vars(self)
        code = fields.get("code", fields.get("gml_rule"))
        rule = fields.get("gml_rule", code)
        if (
            type(code) is str
            and type(rule) is str
            and code == rule
            and code in ("sch_schedule_match", "sch_opening_arm")
        ):
            return code
        return None

    @staticmethod
    def sanitized(error: Exception, timer: Timer | None = None) -> Unobserved:
        """Copy only closed labels. Raise outside the handler to drop context."""
        stopped = Unobserved()
        if type(error) is Unobserved:
            stopped.observation = validated(error.observation)
            if (rule := error.schedule_rule()) is not None:
                vars(stopped).update(code=rule, gml_rule=rule)
        if timer is not None:
            timer.finish(error)
            stopped.observation = validated(timer.failure) or stopped.observation
        return stopped


def _pin(text: str) -> bool:
    return (
        type(text) is str
        and text != "0" * 64
        and re.fullmatch("[0-9a-f]{64}", text) is not None
    )


@dataclass(frozen=True, slots=True, repr=False)
class Startup:
    """Independent deployment start and application readiness, not an API guess."""

    earliest: datetime
    ready: datetime
    receipt: str
    instance_pin: str | None = None

    def check(self, now: datetime) -> None:
        require_utc(self.earliest)
        require_utc(self.ready)
        if self.instance_pin is not None and (
            not _pin(self.instance_pin) or self.instance_pin == self.receipt
        ):
            raise Unobserved()
        if not (
            _pin(self.receipt)
            and self.earliest <= self.ready <= now
            and self.ready - self.earliest <= timedelta(hours=3)
        ):
            raise Unobserved()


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
    created: datetime | Startup
    boot: str
    start: datetime
    until: datetime

    def check(self, now: datetime) -> None:
        for t in (self.start, self.until, now):
            require_utc(t)
        if isinstance(self.created, Startup):
            self.created.check(now)
            if self.created.receipt in (self.decision, self.scope, self.boot):
                raise Unobserved()
        else:
            require_utc(self.created)
            if self.created > now:
                raise Unobserved()
        if (
            not all(_pin(p) for p in (self.decision, self.scope, self.boot))
            or len({self.decision, self.scope, self.boot}) != 3
            or type(self.cycle) is not int
            or not 2 <= self.cycle <= MAX_CYCLE
            or not re.fullmatch("srv-[a-z0-9]{10,60}", self.service)
            or not re.fullmatch("dep-[a-z0-9]{10,60}", self.deployment)
            or not re.fullmatch("[a-f0-9]{40}", self.build)
            or not re.fullmatch("[A-Za-z0-9_-]{3,128}", self.instance)
            or not self.start <= now < self.until
            or self.until - self.start > timedelta(hours=3)
        ):
            raise Unobserved()

    def witness(self) -> str:
        if isinstance(self.created, datetime):
            return self.created.isoformat()
        pin = self.created.instance_pin
        return digest(
            [
                "standing-startup-v1" if pin is None else "standing-startup-v2",
                *([] if pin is None else [pin]),
                self.decision,
                self.service,
                self.scope,
                self.cycle,
                self.deployment,
                self.build,
                self.instance,
                self.boot,
                self.created.earliest.isoformat(),
                self.created.ready.isoformat(),
                self.created.receipt,
                self.start.isoformat(),
                self.until.isoformat(),
            ]
        )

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


type _Instant = tuple[datetime, int]


def _instant(value: object) -> _Instant:
    # fromisoformat alone accepts partial times and discards sub-microseconds.
    if type(value) is not str:
        raise Unobserved()
    match = re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(?:\.([0-9]{1,9}))?(?:Z|\+00:00)",
        value,
    )
    if not match:
        raise Unobserved()
    fraction = (match[1] or "").ljust(9, "0")
    moment = datetime.fromisoformat(value)
    require_utc(moment)
    return moment.astimezone(UTC), int(fraction[6:])


def _stamp(value: object) -> datetime:
    moment, remainder = _instant(value)
    if remainder:
        raise Unobserved()
    return moment


def _unique(items: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(items)
    if len(items) != len(obj):
        raise Unobserved()
    return obj


def _reject(_: str) -> object:
    raise Unobserved()


def _instance_cut(reason: str) -> Unobserved:
    error = Unobserved()
    error.observation = validated(Failure("instance", "verify", reason))
    return error


def _one(data: bytes, *, instance: bool = False) -> dict[str, object]:
    def reject(reason: str) -> Unobserved:
        return _instance_cut(reason) if instance else Unobserved()

    if type(data) is not bytes or len(data) > 131072:
        raise reject("payload")
    try:
        rows = json.loads(
            data.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_reject
        )
    except Unobserved:
        raise reject("unsafe_json") from None
    if type(rows) is not list:
        raise reject("shape")
    if not rows:
        raise reject("empty")
    if len(rows) != 1:
        raise reject("multiple")
    if type(rows[0]) is not dict:
        raise reject("item")
    return dict(rows[0])


def _live(data: bytes, t: Target, at: datetime) -> tuple[str, _Instant, _Instant]:
    deploy = _one(data)["deploy"]
    if not isinstance(deploy, dict) or (
        deploy["id"] != t.deployment
        or deploy["status"] != "live"
        or deploy["commit"]["id"] != t.build
    ):
        raise Unobserved()
    start = _instant(deploy["startedAt"])
    end = _instant(deploy["finishedAt"])
    if not start <= end <= (at, 0) or (
        isinstance(t.created, datetime) and not start <= (t.created, 0) <= end
    ):
        raise Unobserved()
    live = digest([t.deployment, t.build, deploy["startedAt"], deploy["finishedAt"]])
    return live, start, end


def _ready(data: bytes, t: Target, start: _Instant, end: _Instant) -> str:
    row = _one(data, instance=True)
    if "createdAt" not in row:
        raise _instance_cut("created_missing")
    try:
        birth = _instant(row["createdAt"])
    except Unobserved:
        raise _instance_cut("created_format") from None
    if isinstance(t.created, Startup):
        if birth < (t.created.earliest, 0):
            raise _instance_cut("startup_early")
        if birth > (t.created.ready, 0):
            raise _instance_cut("startup_late")
    elif birth != (t.created, 0):
        raise _instance_cut("created_mismatch")
    if "id" not in row:
        raise _instance_cut("id_missing")
    pin = t.created.instance_pin if isinstance(t.created, Startup) else None
    if pin is None:
        matches = row["id"] == t.instance
    else:
        try:
            matches = instance_pin(t.service, t.build, t.boot, row["id"]) == pin
        except ValueError:
            matches = False
    if not matches:
        raise _instance_cut("id_mismatch")
    if birth < start:
        raise _instance_cut("deploy_early")
    if birth > end:
        raise _instance_cut("deploy_late")
    if "status" not in row:
        raise _instance_cut("status_missing")
    if row["status"] != "RUNNING":
        raise _instance_cut("status_mismatch")
    if "ready" not in row:
        raise _instance_cut("ready_missing")
    if row["ready"] is not True:
        raise _instance_cut("not_ready")
    stamp, nanos = birth
    return digest(
        [t.instance, stamp.isoformat(), "RUNNING", True, *([nanos] if nanos else [])]
    )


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
    retained: Retained | None = None

    @staticmethod
    def identity(decision: str, service: str) -> str:
        return digest(["standing-inventory-v1", decision, service, _MAX_PAIRS])

    @staticmethod
    def held_cycles(retained: Retained) -> tuple[int, ...]:
        """Only the frozen predecessor used the single-hold interface."""
        first = CONTINUATION_CYCLES.start - 1
        missing = object()
        if getattr_static(retained, "held_cycles", missing) is missing:
            return (first,)
        cycles: object = getattr(retained, "held_cycles")
        if (
            type(cycles) is not tuple
            or not cycles
            or len(cycles) > len(CONTINUATION_CYCLES)
            or any(type(n) is not int for n in cycles)
            or cycles[0] != first
            or any(n not in CONTINUATION_CYCLES[:-1] for n in cycles[1:])
            or tuple(sorted(set(cycles))) != cycles
        ):
            raise Unobserved()
        return cycles

    @classmethod
    def segment(
        cls, home: Path, decision: str, service: str, retained: Retained | None
    ) -> Segment:
        original = cls.identity(decision, service)
        if retained is None:
            return Segment(original, 0)
        cycles = cls.held_cycles(retained)
        root, held = retained.verify(home, decision, service)
        if (
            not _pin(root)
            or root == original
            or type(held) is not int
            or held != len(cycles)
            or cls.held_cycles(retained) != cycles
        ):
            raise Unobserved()
        return Segment(root, held)

    def _history(
        self,
    ) -> tuple[list[tuple[str, Evidence | None]], dict[int, tuple[str, str]], Segment]:
        """Read only complete cuts from the protected controller directory."""
        home = self.directory
        segment = self.segment(home, self.decision, self.service, self.retained)
        root = segment.root
        if (
            home.is_symlink()
            or home.is_junction()
            or not home.is_dir()
            or (home / "authority").read_bytes() != root.encode("ascii")
        ):
            raise Unobserved()
        previous = root
        rows: list[tuple[str, Evidence | None]] = []
        anchors: dict[int, tuple[str, str]] = {}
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
            proof, start, end, *anchor, binding = raw.split("|")
            window = CONTINUATION if segment.held else LEGACY
            if anchor:
                cycle, witness, instance = anchor
                if (
                    len(cycle) > _CYCLE_DIGITS
                    or re.fullmatch("[1-9][0-9]*", cycle) is None
                    or not 2 <= int(cycle) <= MAX_CYCLE
                    or (budget(int(cycle)) is not LEGACY) != bool(segment.held)
                    or int(cycle) >= 4
                    and any(old != int(cycle) for old in anchors)
                    or not _pin(witness)
                    or not _pin(instance)
                    or n > 1
                    and not anchors
                    or int(cycle) < max(anchors, default=2)
                    or n % 2 == 0
                    and int(cycle) not in anchors
                    or anchors.setdefault(int(cycle), (witness, instance))
                    != (witness, instance)
                ):
                    raise Unobserved()
                window = budget(int(cycle))
            elif anchors:
                raise Unobserved()
            item = Evidence(_stamp(start), _stamp(end), n, proof)
            if (
                not _pin(proof)
                or binding != digest([root, n, prior, proof, start, end, *anchor])
                or not timedelta()
                <= item.through - item.sampled
                < timedelta(seconds=window.sample)
                or rows
                and rows[-1][1] is not None
                and rows[-1][1].through > item.sampled
            ):
                raise Unobserved()
            rows.append((prior, item))
            previous = prior
        if (
            len(list(home.iterdir())) != 1 + 3 * len(rows)
            or len(rows) + segment.held > _MAX_PAIRS
            or len(rows) % 2
            and rows[-1][1] is None
        ):
            raise Unobserved()
        return rows, anchors, segment

    def _bound(
        self, target: Target
    ) -> tuple[list[tuple[str, Evidence | None]], str | None, Segment]:
        rows, anchors, segment = self._history()
        # An already provisioned journal cannot change modes on restart.
        if rows and bool(anchors) != isinstance(target.created, Startup):
            raise Unobserved()
        if (budget(target.cycle) is not LEGACY) != bool(segment.held) or (
            self.retained is not None
            and self.held_cycles(self.retained)[-1] >= target.cycle
        ):
            raise Unobserved()
        if target.cycle < max(anchors, default=2):
            raise Unobserved()
        # Match _history before claiming another pair or charging any reads.
        if target.cycle >= 4 and any(n != target.cycle for n in anchors):
            raise Unobserved()
        previous = anchors.get(target.cycle)
        if previous is not None and previous[0] != target.witness():
            raise Unobserved()
        return rows, previous[1] if previous else None, segment

    def charged_pairs(self) -> int:
        """Include the permanent debit without inventing a local sequence."""
        rows, _, segment = self._history()
        return len(rows) + segment.held

    def debits(self) -> int:
        """Local sequence for matching the business ledger and its cuts."""
        try:
            return len(self._history()[0])
        except Exception:
            pass
        raise Unobserved()

    def preflight(
        self,
        target: Target,
        now: datetime,
        *,
        previous: Target | None,
        verified: tuple[tuple[Lane, str, Evidence, Evidence], ...],
        planned: int,
        second: Target | None = None,
        third: Target | None = None,
        fourth: Target | None = None,
        fifth: Target | None = None,
        sixth: Target | None = None,
        seventh: Target | None = None,
        eighth: Target | None = None,
        ninth: Target | None = None,
        tenth: Target | None = None,
        tail: tuple[Target, ...] = (),
    ) -> int:
        """Return GETs left before this plan. Inspect one local cut only.

        The caller checks the stopped scope and supplies its independently
        verified work in ledger order. Each sample debits two GETs. An orphan
        opening cut stays charged and cannot close under the new target.
        """
        try:
            if (
                type(target) is not Target
                or type(target.cycle) is not int
                or type(tail) is not tuple
                or len(tail) != max(0, target.cycle - 12)
            ):
                raise Unobserved()
            earlier = (
                second,
                third,
                fourth,
                fifth,
                sixth,
                seventh,
                eighth,
                ninth,
                tenth,
                *tail,
            )
            if (
                target.decision != self.decision
                or target.service != self.service
                or type(verified) is not tuple
                or type(planned) is not int
                or planned <= 0
                or (target.cycle == 2) != (previous is None)
                or any(
                    (cut is not None) != (n < target.cycle - 1)
                    for n, cut in enumerate(earlier, 2)
                )
            ):
                raise Unobserved()
            target.check(now)
            if second is not None:
                if type(previous) is not Target or verified or planned != 4:
                    raise Unobserved()
                older = [t for t in earlier if t is not None]
                scopes = {previous.scope, target.scope}
                boots = {previous.boot, target.boot}
                later = previous
                for old in reversed(older):
                    if (
                        type(old) is not Target
                        or old.cycle != later.cycle - 1
                        or old.service != self.service
                        or old.decision != self.decision
                        or old.start >= later.start
                        or old.scope in scopes
                        or old.boot in boots
                    ):
                        raise Unobserved()
                    old.check(min(later.start, old.until - timedelta.resolution))
                    scopes.add(old.scope)
                    boots.add(old.boot)
                    later = old
            if previous is not None:
                if (
                    type(previous) is not Target
                    or previous.cycle != target.cycle - 1
                    or previous.service != self.service
                    or previous.decision != self.decision
                    or previous.start >= target.start
                    or previous.scope == target.scope
                    or previous.boot == target.boot
                ):
                    raise Unobserved()
                # Early closure can precede the previous technical deadline.
                previous.check(min(target.start, previous.until - timedelta.resolution))
            elif verified:
                raise Unobserved()

            # An empty continuation starts on the new target, even when
            # the last stopped scope used the original segment.
            reference = previous if previous is not None and verified else target
            rows, anchors, segment = self._bound(reference)
            charged = segment.held + len(rows)
            if (
                len(rows) != 2 * len(verified)
                or charged + 2 * planned > _MAX_PAIRS
                or rows
                and bool(anchors) != isinstance(target.created, Startup)
            ):
                raise Unobserved()
            seen: set[str] = set()
            for n, entry in enumerate(verified):
                if previous is None or type(entry) is not tuple:
                    raise Unobserved()
                lane, job, opening, closing = entry
                pair = self._pair(previous, lane, job, "before")
                if job in seen:
                    raise Unobserved()
                seen.add(job)
                for index, cut in enumerate((opening, closing), start=2 * n):
                    event, saved = rows[index]
                    phase = "before" if index % 2 == 0 else "after"
                    if (
                        type(cut) is not Evidence
                        or type(cut.sequence) is not int
                        or event != digest([pair, phase])
                        or saved != cut
                        or cut.through > target.start
                    ):
                        raise Unobserved()
                    previous.check(cut.sampled)
                    previous.check(cut.through)
            return 2 * (_MAX_PAIRS - charged)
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
                t.witness(),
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
            rows, _, _ = self._bound(t)
            for prior, item in rows:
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

    def _claim(
        self,
        t: Target,
        event: str,
        pair: str,
        phase: Phase,
        begin: datetime,
        before_claim: Callable[[], None] | None,
    ) -> tuple[int, str | None]:
        rows, anchor, segment = self._bound(t)
        n = len(rows) + 1
        previous = rows[-1][0] if rows else segment.root
        if (
            n + segment.held > _MAX_PAIRS
            or (phase == "before") != (n % 2 == 1)
            or n % 2 == 0
            and previous != digest([pair, "before"])
            or rows
            and rows[-1][1] is not None
            and rows[-1][1].through > begin
        ):
            raise Unobserved()
        if before_claim is not None:
            before_claim()
        # Exclusive creation wins. Torn or competing markers stop the journal.
        _mark(self.directory / (event + ".event"), digest([segment.root, n, previous]))
        _mark(self.directory / f"{n}.start", event)
        return n, anchor

    def sample(
        self,
        t: Target,
        lane: Lane,
        job: str,
        phase: Phase,
        *,
        before_claim: Callable[[], None] | None = None,
    ) -> Evidence:
        return self._sample(
            t, lane, job, phase, before_claim=before_claim, local_guard=None
        )

    def _sample(
        self,
        t: Target,
        lane: Lane,
        job: str,
        phase: Phase,
        *,
        before_claim: Callable[[], None] | None,
        local_guard: Callable[[], bool] | None,
        timer: Timer | None = None,
    ) -> Evidence:
        """Only the TLS reader can supply a separate connection guard.

        It checks the full task after each connect, immediately before sending.
        Standalone inventories continue checking the task before each fetch.
        """
        try:
            pair = self._pair(t, lane, job, phase)
            begin = last = self.now()
            t.check(begin)

            def check(*, local: bool = False) -> datetime:
                nonlocal last
                if (
                    local_guard()
                    if local and local_guard is not None
                    else self.current(t, lane, job, phase)
                ) is not True:
                    raise Unobserved()
                now = self.now()
                t.check(now)
                if now < last:
                    raise Unobserved.refused("turn_clock", timer)
                if now - begin >= timedelta(seconds=budget(t.cycle).sample):
                    raise Unobserved.refused("sample", timer)
                if timer is not None:
                    timer.remaining()
                last = now
                return now

            check()
            if timer is not None:
                timer.step("claim")
            event = digest([pair, phase])
            slot, anchor = self._claim(t, event, pair, phase, begin, before_claim)
            check(local=True)
            deployment = self.fetch(t.path(_DEPLOYS))
            live, start, finish = _live(deployment, t, begin)
            check(local=True)
            ready = _ready(self.fetch(t.path("instances")), t, start, finish)
            if timer is not None:
                timer.step("confirm", "pair")
            # Only local validation and hashing separate this timestamp from
            # the full post-response approval below.
            end = check(local=True)
            extra: tuple[str, ...] = ()
            if isinstance(t.created, Startup):
                exact = digest(["standing-instance-v1", t.witness(), live, ready])
                if anchor is not None and anchor != exact:
                    raise Unobserved()
                extra = (str(t.cycle), t.witness(), exact)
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
            if timer is not None:
                timer.step("record")
            root = self.segment(
                self.directory, self.decision, self.service, self.retained
            ).root
            fields = (stamp, begin.isoformat(), end.isoformat(), *extra)
            mark = digest([root, slot, event, *fields])
            _mark(self.directory / f"{slot}.done", "|".join((*fields, mark)))
            if timer is not None:
                timer.step("readback")
            item = Evidence(begin, end, slot, stamp)
            if self.recorded(t, lane, job, phase) != item:
                raise Unobserved()
            if timer is not None:
                timer.remaining()
                timer.finish()
            return item
        except Exception as error:
            stopped = Unobserved.sanitized(error, timer)
        raise stopped
