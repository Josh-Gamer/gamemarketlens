"""Independent controller for SC132/133. No service-side observation source.

Only the trusted operator process supplies these values, after checking the
deployment, login, both incidents, original task, issuance and clearance. The
operator has no business transport. The service still owns the sole claim.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Annotated
from uuid import UUID

from pydantic import Field, PlainSerializer
from sqlalchemy import Connection, text

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.standing_history import (
    MAX_CYCLE,
    Interval,
    Lane,
    Unsettled,
    read_interval,
)

from .bff_lookup_host import Packet
from .bff_provider_window import Window
from .bff_standing_lanes import LANES
from .bff_standing_name import Observation, name_fence, owner_pin
from .bff_trial_identity import IGDB_SOURCE_SECONDS

_OFFER = text(
    "SELECT gmi.provider_observe(:command,:scope,:ordinal,:previous,:proof,"
    ":observation,:witness,NULL,:lane,:intent,NULL)"
)


def _distinct(*pins: str) -> bool:
    return len(set(pins)) == len(pins) and all(
        type(pin) is str
        and len(pin) == 64
        and pin != "0" * 64
        and not set(pin) - set("0123456789abcdef")
        for pin in pins
    )


# The same stopped interval occurs in every later predecessor's prefix.
# Reuse only pure decoding and hashing, never the result of a live check.
_history: ContextVar[dict[str, tuple[Interval, str]] | None] = ContextVar(
    "standing_history", default=None
)


@contextmanager
def reviewing_history() -> Iterator[None]:
    """Bound the lifetime of detached interval proofs to one synchronous pass."""
    proofs: dict[str, tuple[Interval, str]] = {}
    token = _history.set(proofs)
    try:
        yield
    finally:
        proofs.clear()
        _history.reset(token)


def _stopped_image(previous: Interval) -> Interval:
    proofs = _history.get()
    if proofs is None:
        return Interval.model_validate_json(previous.model_dump_json())
    image = previous.model_dump_json(warnings="error")
    proof = proofs.get(image)
    if proof is None:
        checked = Interval.model_validate_json(image)
        proof = checked, checked.commitment
        proofs[image] = proof
    return proof[0]


def _prior_pin(pair: tuple[UUID, Interval]) -> str:
    """Never send the original registration or history to the relay."""
    registration, previous = pair
    proofs = _history.get()
    proof = None
    if proofs is not None and type(previous) is Interval:
        proof = proofs.get(previous.model_dump_json(warnings="error"))
    pin = proof[1] if proof and proof[0] == previous else previous.commitment
    return digest(["standing-empty-pair-v1", str(registration), pin])


def _tail_pins(cuts: tuple[tuple[UUID, Interval], ...]) -> tuple[str, ...]:
    return tuple(_prior_pin(cut) for cut in cuts)


@dataclass(frozen=True, repr=False)
class Installation:
    """Reviewed once per isolation interval, independent of work items."""

    window: Window
    registration: UUID
    trial: UUID
    owner: UUID
    origin: UUID
    cycle: int
    ends: datetime
    application: str
    build: str
    security: str
    compatibility: str
    acceptance: str
    study: str
    gap: str
    boot: str
    # Pinned by the independent review. Omit on legacy checkpoint frames.
    intake: Annotated[tuple[str, str] | None, Field(exclude_if=lambda v: v is None)] = (
        None
    )

    # Part of the restart marker. Historical grants must retain their old bytes.
    client_delivery: Annotated[bool, Field(exclude_if=lambda v: v is False)] = False

    # Only reviewed companion-capable plans can require the new challenges.
    companion_delivery: Annotated[bool, Field(exclude_if=lambda v: v is False)] = False

    # Only the protected host holds this independent stopped readback. Admission
    # checks its original registration and entire history against the old chain.
    pair_previous: Annotated[
        tuple[UUID, Interval] | None,
        Field(exclude_if=lambda v: v is None),
        PlainSerializer(_prior_pin, return_type=str, when_used="unless-none"),
    ] = None

    # A final successor also pins the earlier, separately stopped interval.
    pair_second: Annotated[
        tuple[UUID, Interval] | None,
        Field(exclude_if=lambda v: v is None),
        PlainSerializer(_prior_pin, return_type=str, when_used="unless-none"),
    ] = None

    # The continuation also binds cycle three. Omit on every earlier frame.
    pair_third: Annotated[
        tuple[UUID, Interval] | None,
        Field(exclude_if=lambda v: v is None),
        PlainSerializer(_prior_pin, return_type=str, when_used="unless-none"),
    ] = None

    # Round six pins the fourth cut separately from its immediate predecessor.
    pair_fourth: Annotated[
        tuple[UUID, Interval] | None,
        Field(exclude_if=lambda v: v is None),
        PlainSerializer(_prior_pin, return_type=str, when_used="unless-none"),
    ] = None

    # Round seven keeps the fifth observation cut separate from round six.
    pair_fifth: Annotated[
        tuple[UUID, Interval] | None,
        Field(exclude_if=lambda v: v is None),
        PlainSerializer(_prior_pin, return_type=str, when_used="unless-none"),
    ] = None

    # Preserve the sixth cut independently of the latest stopped interval.
    pair_sixth: Annotated[
        tuple[UUID, Interval] | None,
        Field(exclude_if=lambda v: v is None),
        PlainSerializer(_prior_pin, return_type=str, when_used="unless-none"),
    ] = None

    # Round nine keeps the seventh cut when its immediate predecessor is empty.
    pair_seventh: Annotated[
        tuple[UUID, Interval] | None,
        Field(exclude_if=lambda v: v is None),
        PlainSerializer(_prior_pin, return_type=str, when_used="unless-none"),
    ] = None

    # Preserve the empty eighth interval separately from the stopped ninth.
    pair_eighth: Annotated[
        tuple[UUID, Interval] | None,
        Field(exclude_if=lambda v: v is None),
        PlainSerializer(_prior_pin, return_type=str, when_used="unless-none"),
    ] = None

    # The expired ninth name belongs to its original interval.
    pair_ninth: Annotated[
        tuple[UUID, Interval] | None,
        Field(exclude_if=lambda v: v is None),
        PlainSerializer(_prior_pin, return_type=str, when_used="unless-none"),
    ] = None

    # Round twelve retains the empty tenth cut beside the stopped eleventh.
    pair_tenth: Annotated[
        tuple[UUID, Interval] | None,
        Field(exclude_if=lambda v: v is None),
        PlainSerializer(_prior_pin, return_type=str, when_used="unless-none"),
    ] = None

    # Keep the original frame through cycle twelve. Only the ordered
    # commitments for cycles 11 through N-2 may enter a later checkpoint.
    pair_tail: Annotated[
        tuple[tuple[UUID, Interval], ...],
        Field(exclude_if=lambda v: not v),
        PlainSerializer(_tail_pins, return_type=tuple[str, ...]),
    ] = ()

    @property
    def earlier_pairs(self) -> tuple[tuple[UUID, Interval] | None, ...]:
        """Legacy slots then the tail, excluding the direct predecessor."""
        return (
            self.pair_second,
            self.pair_third,
            self.pair_fourth,
            self.pair_fifth,
            self.pair_sixth,
            self.pair_seventh,
            self.pair_eighth,
            self.pair_ninth,
            self.pair_tenth,
            *self.pair_tail,
        )

    @property
    def pair_cycle(self) -> bool:
        if (
            type(self.cycle) is not int
            or type(self.pair_tail) is not tuple
            or len(self.pair_tail) != max(0, self.cycle - 12)
        ):
            return False
        pair = self.pair_previous
        earlier = self.earlier_pairs
        if self.cycle in range(4, MAX_CYCLE + 1):
            if pair is None or any(
                (cut is not None) != (n < self.cycle - 1)
                for n, cut in enumerate(earlier, 2)
            ):
                return False
            cuts = [cut for cut in earlier if cut is not None] + [pair]
            return (
                all(self._stopped_pair(cut, n) for n, cut in enumerate(cuts, 2))
                and len({key for key, _ in cuts}) == len(cuts)
                and len({cut.approval for _, cut in cuts}) == len(cuts)
                and all(cut.history == pair[1].history for _, cut in cuts)
            )
        if any(cut is not None for cut in earlier):
            return False
        if pair is None:
            return self.cycle == 2
        return self.cycle == 3 and self._stopped_pair(pair, 2)

    def _stopped_pair(self, pair: tuple[UUID, Interval], cycle: int) -> bool:
        if (
            type(pair) is not tuple
            or len(pair) != 2
            or self.intake is None
            or not self.client_delivery
            or self.window.uses != ("name", "profile")
            or self.window.turns != 4
            or self.window.period_seconds != 600
        ):
            return False
        registration, previous = pair
        return (
            type(registration) is UUID
            and registration.version == 4
            and registration != self.registration
            and type(previous) is Interval
            and previous.cycle == cycle
            and previous.stopped
            and not previous.withdrawn
            and previous.ends == self.ends
            and previous.approval is not None
            and previous.approval != self.intake[0]
            and previous.supplement == self.intake[1]
            and sorted(row.lane for row in previous.history)
            == ["name", "name", "profile", "profile"]
            and all(row.cycle == 1 and row.closed for row in previous.history)
            and _stopped_image(previous) == previous
        )

    def requires_client(self, lane: str) -> bool:
        return self.client_delivery and (
            lane in ("name", "profile")
            or self.companion_delivery
            and lane in ("identity", "prepared")
        )

    @property
    def needs_product_reader(self) -> bool:
        # Reviewed companion plans restore both the manifest and the original
        # download commitments from Owner records. Legacy plans need a reader.
        uses = set(self.window.uses) - {"name", "profile"}
        if self.requires_client("identity"):
            uses.discard("identity")
        if self.requires_client("prepared"):
            uses.discard("image")
        return bool(uses)

    def read(self, c: Connection) -> Interval:
        current = read_interval(
            c,
            registration=self.registration,
            scope=self.window.permission,
            decision=self.window.authorization,
        )
        if (current.approval, current.supplement) != (self.intake or (None, None)):
            raise Unsettled()
        if (
            current.cycle,
            current.deadline,
            current.ends,
        ) != (
            self.cycle,
            self.window.ends,
            self.ends,
        ):
            raise Unsettled()
        return current

    def check(self) -> str:
        w = self.window
        fence = name_fence(w)
        for instant in (self.ends, w.starts, w.ends):
            require_utc(instant)
        keys = (self.registration, self.trial, self.owner, self.origin)
        if (
            len(set(keys)) != 4
            or not all(type(x) is UUID and x.int for x in keys)
            or self.registration.version != 4
            or type(self.cycle) is not int
            or not 1 <= self.cycle <= MAX_CYCLE
            or type(self.client_delivery) is not bool
            or type(self.companion_delivery) is not bool
            or self.companion_delivery
            and not (
                self.client_delivery and {"identity", "image"}.intersection(w.uses)
            )
            or self.client_delivery
            and self.intake is None
            or self.intake is not None
            and (
                self.cycle == 1
                or type(self.intake) is not tuple
                or len(self.intake) != 2
            )
            or w.profile_target is not None
            or type(self.pair_tail) is not tuple
            or (
                self.cycle >= 4
                or self.pair_tail
                or self.pair_previous is not None
                or any(cut is not None for cut in self.earlier_pairs)
            )
            and not self.pair_cycle
            or not w.starts < w.ends <= self.ends
            or not w.scope_code
            or Window.model_validate_json(w.model_dump_json()) != w
            or not _distinct(
                w.pin,
                w.authorization,
                w.permission,
                self.application,
                self.security,
                self.compatibility,
                self.acceptance,
                self.study,
                self.gap,
                self.boot,
                *(self.intake or ()),
            )
            or self.boot
            != digest(
                [
                    "standing-name-boot-v1",
                    fence,
                    w.permission,
                    owner_pin(self.build, self.trial, self.owner),
                    self.build,
                    str(self.trial),
                ]
            )
        ):
            raise Unsettled()
        return fence


@dataclass(frozen=True, repr=False)
class Trigger:
    """A single admitted intent, including the prior independent audit cut."""

    command: UUID
    lane: Lane
    intent: str
    before: str
    predecessor: UUID
    proof: str
    previous_closed: datetime
    until: datetime
    population: str
    reviewer: str
    observed: str

    def validate(
        self, binding: Installation, view: Interval, item: Observation, now: datetime
    ) -> str:
        w = binding.window
        fence = binding.check()
        for stamp in (now, self.previous_closed, self.until):
            require_utc(stamp)
        raw = item.model_dump_json(warnings="error")
        spec = item.evidence.manifest
        release = spec.clearance
        cut = release.observation
        order = spec.order
        ticket = spec.assignment.ticket
        policy = release.decision
        joint = release.joint
        if (
            len(raw.encode()) > 98304
            or Observation.model_validate_json(raw) != item
            or view.commitment != self.before
            or (view.cycle, view.ends, view.deadline)
            != (binding.cycle, binding.ends, w.ends)
            or type(self.command) is not UUID
            or self.command.version != 4
            or type(self.predecessor) is not UUID
            or not self.predecessor.int
            or len(
                {
                    self.command,
                    self.predecessor,
                    order.request,
                    order.origin,
                    binding.registration,
                    binding.trial,
                    binding.owner,
                }
            )
            != 7
            or not _distinct(
                self.intent,
                self.before,
                self.proof,
                self.population,
                self.reviewer,
                self.observed,
            )
            or item.window != w
            or item.ordinal != view.next_slot(self.lane, now)
            or item.ordinal > w.turns
            or item.lane != self.lane
            or item.intent != self.intent
            or item.purpose != LANES[self.lane]
            or item.purpose not in w.uses
            or item.previous != self.predecessor
            or item.result != self.proof
            or item.recovery is not None
            or release.population.key != self.population
            or cut.key != self.observed
            or cut.reviewer != self.reviewer
            or cut.reviewer in (order.executor, order.custodian)
            or self.previous_closed > cut.starts
            or order.application != binding.application
            or order.owner_id != binding.owner
            or order.origin != binding.origin
            or order.deployment != binding.build
            or joint is None
            or joint.decision != w.authorization
            or joint.study != binding.study
            or joint.discovery.accounting != binding.gap
            or joint.discovery.trial != digest(str(binding.trial))
            or policy.acceptance != binding.acceptance
            or policy.permission != w.permission
            or (release.case.security, release.case.compatibility)
            != (binding.security, binding.compatibility)
            or policy.generation != fence
            or spec.assignment.generation != fence
            or order.subject is None
            or policy.feature != "lookup"
            or policy.purpose != "exact-windows-base-lookup-v1"
            or ticket.review != item.evidence.review.key
            or ticket.binding.feature != "lookup"
            or not w.starts
            <= policy.approved
            <= ticket.opens
            <= now
            < ticket.until
            <= policy.until
            or order.deadline != policy.until
            or order.deadline > min(self.until, w.lease_end(policy.approved))
            or now + timedelta(seconds=order.cleanup_seconds) >= ticket.until
            or (
                binding.intake is not None
                and now + timedelta(seconds=IGDB_SOURCE_SECONDS) >= ticket.until
            )
        ):
            raise Unsettled()
        spec.verify()
        packet = Packet(manifest=spec, review=item.evidence.review, title=item.lane)
        if packet.scope_pin(binding.trial) != w.pin:
            raise Unsettled()
        release.check(release.baseline, ticket, packet.review, now, 25, 4)
        return raw


def offer(
    conn: Connection,
    binding: Installation,
    trigger: Trigger,
    view: Interval,
    item: Observation,
    now: datetime,
) -> None:
    """One authorized Operator write. Caller owns commit and a fresh readback."""
    try:
        raw = trigger.validate(binding, view, item, now)
        if (
            conn.in_transaction()
            and conn.scalar(
                _OFFER,
                dict(
                    command=trigger.command,
                    scope=binding.window.permission,
                    ordinal=item.ordinal,
                    previous=trigger.predecessor,
                    proof=trigger.proof,
                    observation=sha256(raw.encode()).hexdigest(),
                    witness=raw,
                    lane=trigger.lane,
                    intent=trigger.intent,
                ),
            )
            is True
        ):
            return
    except Exception:
        pass
    raise Unsettled()
