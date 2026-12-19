"""Hosting budgets and independent read-only confirmation of one transition.

Only a reviewed adapter supplies status readers. There is no write/retry or
credential transport here. A platform receipt does not attest database clients,
drain, schema or service permissions.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from tools.database_diagnostics import Denied
from tools.database_plan import checksum

Step = Literal["suspend", "resume"]
State = Literal["pending", "suspended", "live", "failed", "unknown"]


@dataclass(frozen=True)
class PlatformBudget:
    # Existing callers retain their original plan. Any adjustment is part
    # of the signed Upgrade, never taken from a response or reset on restart.
    suspend: int
    resume: int
    handoff: int
    evidence: str
    service: str
    prior: str
    sources: tuple[str, str]

    def check(self) -> None:
        if (
            type(self.sources) is not tuple
            or len(self.sources) != 2
            or len({self.evidence, self.service, self.prior, *self.sources}) != 5
            or not all(
                map(checksum, (self.evidence, self.service, self.prior, *self.sources))
            )
            or any(
                type(n) is not int for n in (self.suspend, self.resume, self.handoff)
            )
            or min(self.suspend, self.resume) < 180
            or max(self.suspend, self.resume) > 3600
            or not 30 <= self.handoff < min(self.suspend, self.resume)
        ):
            raise Denied

    def seconds(self, step: Step) -> int:
        self.check()
        if step not in ("suspend", "resume"):
            raise Denied
        return self.suspend if step == "suspend" else self.resume

    @property
    def reserve(self) -> int:
        self.check()
        return 1460 - 2 * 180 + self.suspend + self.resume


@dataclass(frozen=True)
class Transition:
    ticket: UUID
    step: Step
    service: str
    release: str
    prior: str
    issued: datetime
    sent: datetime
    expires: datetime


@dataclass(frozen=True)
class Reading:
    # IDs and source pins are scoped digests, never access tokens.
    source: str
    ticket: UUID
    service: str
    release: str
    deployment: str
    state: State
    observed: datetime
    ready: bool = False
    worker: bool = False


@dataclass(frozen=True)
class Confirmation:
    target: Transition
    first: Reading
    independent: Reading
    submitted: datetime


@dataclass(frozen=True)
class Verified:
    """The readback includes timing of the receipt store and verifier."""

    receipt: Confirmation
    acknowledged: datetime
    checked: datetime
    lost_reply: bool

    @property
    def elapsed(self) -> dict[str, float]:
        proof = self.receipt
        tx = proof.target
        times = (
            tx.issued,
            tx.sent,
            proof.first.observed,
            proof.independent.observed,
            proof.submitted,
            self.acknowledged,
            self.checked,
            tx.expires,
        )
        labels = (
            "handoff",
            "observed",
            "secondary",
            "prepare",
            "store",
            "read",
            "left",
        )
        return {
            k: (b - a).total_seconds()
            for k, a, b in zip(labels, times[:-1], times[1:], strict=True)
        }


Reader = Callable[[Transition], Awaitable[Reading]]
Clock = Callable[[], datetime]


@dataclass(frozen=True)
class Clients:
    """A fresh, aggregate-only sample excluding the inspecting connection."""

    total: int
    idle_previous_application: int
    in_transaction: int
    new: int


# Only a wait classification. This list does not confer access, waive role
# verification or authorize a migration with any remaining connection.
_APPLICATION_POOLS = (
    "gmi_authenticated_runtime",
    "gmi_auth_runtime",
    "gmi_preauth_runtime",
    "gmi_administration_runtime",
    "gmi_password_receiver_runtime",
    "gmi_password_revalidation_runtime",
)
_IDENTITY = """
    encode(sha256(convert_to(jsonb_build_array(pid, usesysid,
        extract(epoch from backend_start))::text, 'UTF8')), 'hex')
"""
_OTHERS = """
    FROM pg_catalog.pg_stat_activity
    WHERE datname=current_database()
      AND coalesce(backend_type, 'client backend')='client backend'
      AND pid<>pg_backend_pid()
"""


@dataclass(frozen=True, repr=False)
class PoolCensus:
    """Link a drained foreground observation to the paused service in memory."""

    earlier: frozenset[str]

    @classmethod
    def capture(cls, connection: Connection) -> PoolCensus:
        connection.exec_driver_sql("SELECT pg_catalog.pg_stat_clear_snapshot()")
        rows = tuple(
            connection.exec_driver_sql(
                f"SELECT {_IDENTITY} {_OTHERS} "
                "AND backend_start IS NOT NULL AND usesysid IS NOT NULL"
            ).scalars()
        )
        if not rows or not all(map(checksum, rows)) or len(set(rows)) != len(rows):
            raise Denied
        return cls(frozenset(rows))

    def sample(self, connection: Connection, sent: datetime) -> Clients:
        _utc(sent)
        connection.exec_driver_sql("SELECT pg_catalog.pg_stat_clear_snapshot()")
        statement = text(
            f"""SELECT count(*)::int,
            count(*) FILTER (WHERE state='idle' AND xact_start IS NULL
              AND backend_start<:sent AND {_IDENTITY}=ANY(CAST(:prior AS text[]))
              AND NOT pg_has_role(usesysid,'gmi_operator_runtime','MEMBER')
              AND NOT pg_has_role(usesysid,'gmi_schema_owner','MEMBER')
              AND EXISTS(SELECT 1 FROM unnest(CAST(:roles AS text[])) AS r(name)
                         WHERE pg_has_role(usesysid,r.name::name,'MEMBER')))::int,
            count(*) FILTER (WHERE xact_start IS NOT NULL)::int,
            count(*) FILTER (WHERE backend_start>=:sent)::int
            {_OTHERS}"""
        )
        row = connection.execute(
            statement,
            dict(sent=sent, prior=list(self.earlier), roles=list(_APPLICATION_POOLS)),
        ).one()
        return Clients(*row)


def wait_for_release(
    read: Callable[[], Clients],
    remaining: Callable[[], float],
    *,
    pause: Callable[[float], None],
) -> tuple[Clients, ...]:
    """Within an authorized read, observe old idle clients draining.

    The caller refreshes activity statistics and checks revocation on each
    observation. Never reconnect or reset the deadline here. A fresh connection
    must still verify quiescence and conservation before the migration.
    """
    samples: list[Clients] = []
    for _ in range(7):
        if samples:
            if not remaining() > 5:
                raise Denied
            pause(3)
        if not remaining() > 2:
            raise Denied
        row = read()
        if (
            not remaining() > 0
            or type(row) is not Clients
            or any(type(v) is not int or v < 0 for v in vars(row).values())
            or row.in_transaction
            or row.new
            or row.total != row.idle_previous_application
            or (samples and row.total > samples[-1].total)
        ):
            raise Denied
        samples.append(row)
        if row.total == 0:
            return tuple(samples)
    raise Denied


def _utc(*values: datetime) -> None:
    if any(t.tzinfo is not UTC for t in values):
        raise Denied


def _check(
    target: Transition, row: Reading, pin: str, earliest: datetime, now: datetime
) -> bool:
    _utc(row.observed, now)
    if (
        row.ticket != target.ticket
        or row.source != pin
        or row.service != target.service
        or row.release != target.release
        or not earliest <= row.observed <= now
        or not checksum(row.deployment)
        or type(row.ready) is not bool
        or type(row.worker) is not bool
    ):
        raise Denied
    if row.state == "pending":
        if row.worker or row.ready:
            raise Denied
        return False
    if target.step == "suspend":
        if (
            row.state != "suspended"
            or row.deployment != target.prior
            or row.ready
            or row.worker
        ):
            raise Denied
    elif (
        row.state != "live"
        or row.deployment == target.prior
        or not row.ready
        or not row.worker
    ):
        raise Denied
    return True


async def observe_platform(
    target: Transition,
    budget: PlatformBudget,
    primary: Reader,
    independent: Reader,
    record_once: Callable[[Confirmation], Awaitable[None]],
    read_receipt: Callable[[UUID], Awaitable[Confirmation | None]],
    *,
    reads: int,
    clock: Clock,
    interval: float,
) -> Verified:
    """Poll pending status only. Never resend the action or a missing receipt."""
    _utc(target.issued, target.sent, target.expires)
    if (
        not target.ticket.int
        or not target.issued <= target.sent < target.expires
        or target.expires - target.issued
        != timedelta(seconds=budget.seconds(target.step))
        or (target.service, target.prior) != (budget.service, budget.prior)
        or primary is independent
        or not checksum(target.release)
        or type(reads) is not int
        or reads < 2
        or not 0 < interval < budget.seconds(target.step)
    ):
        raise Denied
    stop = target.expires - timedelta(seconds=budget.handoff)
    opened = clock()
    _utc(opened)
    if not target.sent <= opened < stop:
        raise Denied
    latest = opened
    async with asyncio.timeout((stop - opened).total_seconds()):
        while reads >= 2:
            start = clock()
            _utc(start)
            if not latest <= start < stop:
                raise Denied
            first = await primary(target)
            reads -= 1
            middle = clock()
            if _check(target, first, budget.sources[0], start, middle):
                if middle >= stop:
                    raise Denied
                second = await independent(target)
                reads -= 1
                finished = clock()
                if (
                    not _check(target, second, budget.sources[1], middle, finished)
                    or second.deployment != first.deployment
                    or finished >= stop
                ):
                    raise Denied
                receipt = Confirmation(target, first, second, finished)
                lost = False
                try:
                    await record_once(receipt)
                except OSError:
                    # The store may have committed. Read the original only.
                    lost = True
                acknowledged = clock()
                _utc(acknowledged)
                if not finished <= acknowledged < stop:
                    raise Denied
                stored = await read_receipt(target.ticket)
                end = clock()
                _utc(end)
                if (
                    stored != receipt
                    or not acknowledged <= end < stop
                    or end - second.observed > timedelta(seconds=45)
                ):
                    raise Denied
                return Verified(receipt, acknowledged, end, lost)
            latest = middle
            if reads < 2 or (stop - middle).total_seconds() <= interval:
                break
            await asyncio.sleep(interval)
    raise Denied


def verify_confirmation(
    reading: Verified | None,
    budget: PlatformBudget,
    step: str,
    ticket: UUID,
    until: datetime,
    release: str,
    now: datetime,
) -> None:
    """Reject stale or unrelated acknowledgements at the coordinator too."""
    if type(reading) is not Verified or type(reading.receipt) is not Confirmation:
        raise Denied
    proof = reading.receipt
    target = proof.target
    _utc(reading.acknowledged, reading.checked)
    _utc(target.issued, target.sent, target.expires, proof.submitted, until, now)
    if (
        target.ticket != ticket
        or target.step != step
        or target.service != budget.service
        or target.release != release
        or target.prior != budget.prior
        or target.expires != until
        or until - target.issued != timedelta(seconds=budget.seconds(target.step))
        or not target.issued <= target.sent <= proof.submitted <= now
        or not proof.submitted <= reading.acknowledged <= reading.checked <= now
        or now - proof.independent.observed > timedelta(seconds=45)
        or now >= until - timedelta(seconds=budget.handoff)
        or proof.first.deployment != proof.independent.deployment
        or not _check(
            target, proof.first, budget.sources[0], target.sent, proof.submitted
        )
        or not _check(
            target,
            proof.independent,
            budget.sources[1],
            proof.first.observed,
            proof.submitted,
        )
    ):
        raise Denied
