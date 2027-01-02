"""Title-free, single-use bridge from confirmed names to the next profile.

Only a separately installed four-task controller can supply this bridge.
The same authenticated client confirms the exact ordered list and submits
an explicit IGDB number. The database timestamps the latter before insert.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from concurrent.futures import Future
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from threading import Condition, Lock, Timer
from typing import Never
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.standing_history import MAX_CYCLE

from .bff_choice_qualification import CheckedRow
from .bff_provider_window import Window
from .bff_standing_observer import Installation
from .bff_tenth_wait import TenthWait

type IdPairs = tuple[tuple[int, str], ...]


def _valid(pairs: IdPairs) -> bool:
    return (
        type(pairs) is tuple
        and len(pairs) <= 5
        and all(
            type(row) is tuple
            and len(row) == 2
            and type(row[0]) is int
            and 1 <= row[0] < 2**53
            and type(row[1]) is str
            and re.fullmatch("idc-[0-9a-f]{12}", row[1]) is not None
            for row in pairs
        )
        and len({g for g, _ in pairs}) == len(pairs)
        and len({c for _, c in pairs}) == len(pairs)
    )


@dataclass(frozen=True, slots=True, repr=False)
class SelectionEvent:
    challenge: str
    parent: UUID
    pairs: tuple[tuple[int, str], ...]
    game: int
    candidate: str
    witnessed: datetime
    qualification: str | None = None
    # Local send guard only. Never serialized in the choice protocol.
    transfer_end: datetime | None = None

    def __reduce__(self) -> Never:
        raise TypeError("Transient event.")


@dataclass(frozen=True, slots=True, repr=False)
class ServiceRound:
    """The service knows the boot commitment and audience, never the local plan."""

    window: Window
    trial: UUID
    build: str
    audience: str
    boot: str
    qualification: bool = False
    wait: TenthWait | None = None
    contract: str = ""

    def check(self) -> None:
        from .bff_standing_name import name_fence

        expected = digest(
            [
                "standing-name-boot-v1",
                name_fence(self.window),
                self.window.permission,
                self.audience,
                self.build,
                str(self.trial),
            ]
        )
        if self.boot != expected or self.window.profile_target is not None:
            raise Unconfirmed()


class ChoiceRelay:
    """Per-boot service memory. Authority must be rechecked on both ends."""

    def __init__(
        self,
        binding: Installation | ServiceRound,
        *,
        stopped: Future[None],
        now: Callable[[], datetime],
        current: Callable[[], bool],
        lease_live: Callable[[], bool] | None = None,
    ) -> None:
        binding.check()
        window = binding.window
        if (
            (
                isinstance(binding, Installation)
                and (
                    not binding.pair_cycle
                    or not binding.client_delivery
                    or binding.intake is None
                )
            )
            or type(binding) not in (Installation, ServiceRound)
            or window.uses != ("name", "profile")
            or window.turns != 4
            or window.period_seconds != 600
            or window.purpose != "product"
        ):
            raise Unconfirmed()
        from .bff_standing_ready import Rendezvous

        self._binding = binding
        self.notices = Rendezvous(now)
        self._window = window
        self._now = now
        self._current = current
        self._lease_live = lease_live
        self._lock = Condition(Lock())
        self._profile: UUID | None = None
        self._profile_until: datetime | None = None
        self._presentation: tuple[str, str] | None = None
        self._slot = 1
        self._drained = False
        self._login: str | None = None
        self._list: tuple[str, IdPairs] | None = None
        self._confirmed = False
        self._selection_end: datetime | None = None
        self._event: SelectionEvent | None = None
        self._checked: CheckedRow | None = None
        self._ready = False
        self._last = window.starts
        self._until = window.ends
        self._timer: Timer | None = None
        stopped.add_done_callback(lambda _: self.close())

    @property
    def closed(self) -> bool:
        with self._lock:
            return not self._slot and self._list is None and self._event is None

    def __reduce__(self) -> Never:
        raise TypeError("Transient relay.")

    def _clear(self) -> None:
        timer, self._timer = self._timer, None
        self._list = None
        self._confirmed = False
        self._selection_end = None
        self._event = None
        self._checked = None
        self._ready = False
        self._presentation = None
        self._profile = None
        self._profile_until = None
        self._lock.notify_all()
        if timer is not None:
            timer.cancel()

    @property
    def needs_qualification(self) -> bool:
        if isinstance(self._binding, Installation):
            return self._binding.cycle in range(4, MAX_CYCLE + 1)
        return self._binding.qualification

    def waiting_allowed(self) -> bool:
        """Local only, after submit and before discovery admission."""
        # A timer callback may be delayed. Check the signed lease directly,
        # outside the relay lock. Never run the authority callback on the loop.
        if self._lease_live is not None and self._lease_live() is not True:
            return False
        with self._lock:
            return bool(self._slot) and self._last <= self._now() < self._until

    def presence_allowed(self) -> bool:
        """A final ledger check may outlive selection custody, never its deadline."""
        with self._lock:
            return (
                bool(self._slot or self._drained)
                and self._last <= self._now() < self._until
            )

    def _stop(self) -> None:
        self.notices.close()
        self._drained = False
        self._login = None
        self._slot = 0
        self._clear()

    def close(self) -> None:
        with self._lock:
            self._stop()

    def _expire(self, slot: int, until: datetime) -> None:
        with self._lock:
            if self._slot == slot and self._until == until:
                self._stop()

    def _arm(self, at: datetime, until: datetime) -> None:
        if self._timer is not None:
            self._timer.cancel()
        self._until = until
        self._timer = Timer(
            (until - at).total_seconds(), self._expire, args=(self._slot, until)
        )
        self._timer.daemon = True
        self._timer.start()

    def _check(self) -> datetime:
        stamp = self._now()
        require_utc(stamp)
        if not self._slot or not self._last <= stamp < self._until:
            raise Unconfirmed()
        self._last = stamp
        return stamp

    @contextmanager
    def _step(self) -> Iterator[datetime]:
        try:
            if self._current() is not True:
                raise Unconfirmed()
            with self._lock:
                try:
                    yield self._check()
                except BaseException:
                    self._stop()
                    raise
        except BaseException:
            self.close()
            raise

    def matches(self, owner: UUID, trial: UUID, build: str) -> bool:
        from .bff_standing_name import owner_pin

        b = self._binding
        if (trial, build) != (b.trial, b.build):
            return False
        if isinstance(b, ServiceRound):
            return b.audience == owner_pin(build, trial, owner)
        return owner == b.owner

    def wait_hint(self, owner: UUID, session: UUID, expires: datetime) -> str | None:
        """A same-login client timeout hint. No database access or admission."""
        b = self._binding
        if (
            not isinstance(b, ServiceRound)
            or b.wait is None
            or not self.matches(owner, b.trial, b.build)
        ):
            return None
        with self._lock:
            end = min(expires, self._window.ends)
            if self._slot and self._last <= self._now() < min(end, self._until):
                return b.wait.hint(int(end.timestamp()), session, b.contract)
        return None

    def supports_readback(self, owner: UUID, session: UUID) -> bool:
        b = self._binding
        return (
            type(b) is ServiceRound
            and b.qualification
            and b.wait is not None
            and self.matches(owner, b.trial, b.build)
            and b.wait.supports_readback(session, b.contract)
        )

    def requires_ready(self, owner: UUID, session: UUID) -> bool:
        b = self._binding
        return (
            type(b) is ServiceRound
            and b.qualification
            and b.wait is not None
            and self.matches(owner, b.trial, b.build)
            and b.wait.requires_ready(session, b.contract)
        )

    def ready_until(self, step: int, *, preparing: bool = False) -> datetime:
        # Prebinding may precede the first heartbeat. Release and submission
        # must each still have a live lease and the correct untouched slot.
        if not preparing and self._current() is not True:
            raise Unconfirmed()
        with self._lock:
            self._check()
            if self._event is not None:
                raise Unconfirmed()
            if step == 1 and self._slot == 1 and self._list is None:
                return self._until
            if (
                step == 4
                and self._slot == 3
                and self._confirmed
                and self._list is not None
                and self._checked is not None
                and self._selection_end is not None
            ):
                return min(self._until, self._selection_end)
            raise Unconfirmed()

    def request_slot(
        self,
        owner: UUID,
        session: UUID,
        choice: tuple[str, int, str, str, str] | None,
    ) -> int:
        """Check the current lane without advancing it or consuming a choice."""
        if not self.supports_readback(owner, session) or not self.waiting_allowed():
            raise Unconfirmed()
        with self._lock:
            slot = self._slot
            if not self._last <= self._now() < self._until:
                raise Unconfirmed()
            if choice is None:
                if slot in (1, 3) and self._list is None and self._event is None:
                    return slot
            elif (
                slot in (1, 3)
                and self._confirmed
                and self._list is not None
                and (row := self._checked) is not None
                and choice
                == (row.challenge, row.game, row.candidate, row.client, row.title)
            ):
                return slot + 1
        raise Unconfirmed()

    def readable(self, ordinal: int) -> bool:
        """The original display may only be collected before its confirmation."""
        if not self.waiting_allowed():
            return False
        with self._lock:
            return (
                self._slot == ordinal
                and not self._confirmed
                and self._last <= self._now() < self._until
                and (self._list is not None or self._presentation is not None)
            )

    def discard_pending(self, ordinal: int) -> None:
        """Retire only this unacknowledged display, never a later selection."""
        with self._lock:
            if (
                self._slot == ordinal
                and not self._confirmed
                and (self._list is not None or self._presentation is not None)
            ):
                self._stop()

    def tenth_name(self, session: UUID, intent: str) -> int | None:
        """Resolve the outer wait for the verified login and exact next name."""
        b = self._binding
        if not isinstance(b, ServiceRound) or b.wait is None:
            return None
        with self._lock:
            seconds = b.wait.name_seconds(session, b.contract)
            if (
                seconds is None
                or self._slot not in (1, 3)
                or intent != (b.wait.first if self._slot == 1 else b.wait.third)
                or not self._last <= self._now() < self._until
            ):
                raise Unconfirmed()
        return seconds

    def _bind(self, window: Window, session: UUID) -> None:
        b = self._binding
        if (
            window != self._window
            or type(session) is not UUID
            or not session.int
            or (
                isinstance(b, ServiceRound)
                and b.wait is not None
                and not b.wait.matches(session, b.contract)
            )
        ):
            raise Unconfirmed()
        login = digest(["standing-pair-login-v1", window.permission, str(session)])
        if self._login is not None and login != self._login:
            raise Unconfirmed()
        self._login = login

    def admit_name(
        self, window: Window, session: UUID, ordinal: int | None = None
    ) -> None:
        with self._step() as at:
            self._bind(window, session)
            if (
                self._slot not in (1, 3)
                or ordinal is not None
                and self._slot != ordinal
                or self._list is not None
                or self._event is not None
            ):
                raise Unconfirmed()
            if self._timer is None:
                self._arm(at, self._until)

    def profile_presented(
        self,
        window: Window,
        session: UUID,
        ordinal: int,
        parent: UUID,
        challenge: str,
        expected: str,
        until: datetime,
    ) -> None:
        with self._step() as at:
            self._bind(window, session)
            require_utc(until)
            if (
                self._slot != ordinal
                or ordinal not in (2, 4)
                or self._profile != parent
                or self._presentation is not None
                or not at < until <= window.ends
            ):
                raise Unconfirmed()
            self._presentation = challenge, expected
            self._arm(at, min(self._until, until))

    def confirming(
        self, window: Window, session: UUID, challenge: str, receipt: str
    ) -> bool:
        """Classify a verified presentation, never infer lane from the prefix.

        Retire profile handoff data before SQL. Only database confirmation
        advances delivery. A failed transaction stops the relay.
        """
        with self._step():
            self._bind(window, session)
            if self._list is not None:
                expected, pairs = self._list
                if (
                    self._confirmed
                    or challenge != expected
                    or digest(["gml-client-name-v1", challenge, pairs]) != receipt
                ):
                    raise Unconfirmed()
                return True
            if self._slot not in (2, 4) or self._presentation != (challenge, receipt):
                raise Unconfirmed()
            if self._slot == 4:
                self._stop()
                # No selection, login or task remains available for retrieval.
                self._drained = True
            else:
                self._clear()
                self._slot = 3
                self._arm(self._check(), self._window.ends)
            return False

    def present(
        self,
        window: Window,
        session: UUID,
        ordinal: int,
        challenge: str,
        pairs: IdPairs,
        until: datetime,
        *,
        checked: CheckedRow | None = None,
        selection_end: datetime | None = None,
    ) -> None:
        """Only after the original presentation transaction has committed."""
        with self._step() as at:
            require_utc(until)
            if (
                self._slot != ordinal
                or ordinal not in (1, 3)
                or self._list is not None
                or self._event is not None
                or not _valid(pairs)
                or type(challenge) is not str
                or re.fullmatch("0[0-9a-f]{63}", challenge) is None
                or challenge == "0" * 64
                or not at < until <= window.ends
            ):
                raise Unconfirmed()
            self._bind(window, session)
            self._arm(at, until)
            if checked is not None and (
                not self.needs_qualification
                or type(checked) is not CheckedRow
                or (checked.game, checked.candidate) not in pairs
            ):
                raise Unconfirmed()
            self._checked = checked
            b = self._binding
            if (
                checked is not None
                and isinstance(b, ServiceRound)
                and b.wait is not None
                and b.wait.retains(session, b.contract)
            ):
                if selection_end is None or checked.challenge != challenge:
                    raise Unconfirmed()
                require_utc(selection_end)
                if not at < selection_end <= window.lease_end(at):
                    raise Unconfirmed()
                # Keep the original deadline through client and SQL confirmation.
                self._selection_end = selection_end
            self._list = (challenge, pairs)

    def confirmed(
        self,
        window: Window,
        session: UUID,
        challenge: str,
        receipt: str,
        *,
        authorization_end: datetime | None = None,
    ) -> datetime | None:
        """Require the original client's independent list acknowledgement."""
        with self._step():
            if self._list is None:
                raise Unconfirmed()
            self._bind(window, session)
            expected, pairs = self._list
            if (
                self._confirmed
                or challenge != expected
                or digest(["gml-client-name-v1", challenge, pairs]) != receipt
            ):
                raise Unconfirmed()
            self._confirmed = True
            if not pairs:
                self._stop()
            if self._selection_end is None:
                return None
            if authorization_end is None or self._checked is None:
                raise Unconfirmed()
            require_utc(authorization_end)
            at = self._check()
            end = min(self._selection_end, authorization_end)
            if at >= end:
                raise Unconfirmed()
            self._arm(at, end)
            return end

    def select(
        self,
        window: Window,
        session: UUID,
        parent: UUID,
        game: int,
        selection: tuple[str, str],
        seen: datetime,
        deadline: datetime,
        *,
        qualification: tuple[str, str] | None = None,
    ) -> None:
        """Use the explicit profile request. Never infer a choice from rank."""
        with self._step() as at:
            self._bind(window, session)
            require_utc(seen)
            require_utc(deadline)
            if (
                not self._confirmed
                or self._list is None
                or type(game) is not int
                or not 1 <= game <= 2_147_483_647
                or type(parent) is not UUID
                or not parent.int
                or at >= deadline
                or not window.starts <= seen < min(deadline, self._until)
            ):
                raise Unconfirmed()
            challenge, pairs = self._list
            selected = [cid for gid, cid in pairs if gid == game]
            if len(selected) != 1 or selection != (challenge, selected[0]):
                raise Unconfirmed()
            if deadline < self._until:
                self._arm(self._check(), deadline)
            self._profile_until = min(deadline, window.ends)
            stamp = None
            if self.needs_qualification:
                if self._checked is None:
                    raise Unconfirmed()
                stamp = self._checked.attest(
                    challenge, game, selected[0], qualification, parent, seen
                )
            elif qualification is not None:
                raise Unconfirmed()
            self._checked = None
            self._event = SelectionEvent(
                challenge,
                parent,
                pairs,
                game,
                selected[0],
                seen,
                stamp,
                self._until if self._selection_end is not None else None,
            )
            self._list = None
            self._confirmed = False

    def committed(self, ordinal: int, parent: UUID) -> None:
        with self._step():
            if (
                self._event is None
                or self._event.parent != parent
                or ordinal != self._slot + 1
                or self._ready
            ):
                raise Unconfirmed()
            self._ready = True
            self._lock.notify_all()

    def take(
        self,
        challenge: str,
        parent: UUID,
        *,
        number: int | None = None,
        until: datetime | None = None,
    ) -> SelectionEvent:
        """Only for the authenticated receiver adapter, after task readback."""
        with self._lock:
            pending = self._event
            limit = self._until if until is None else min(self._until, until)
            if (
                pending is not None
                and not self._ready
                and pending.parent == parent
                and pending.challenge == challenge
            ):
                # A task can be visible before the submitter has observed
                # commit. Do not turn that interval into a destructive take.
                self._lock.wait_for(
                    lambda: self._ready or self._event is not pending,
                    max(0.0, (limit - self._now()).total_seconds()),
                )
        with self._step() as at:
            event = self._event
            profile_until = self._profile_until
            if (
                profile_until is None
                or at >= min(profile_until, limit)
                or (number is not None and number != self._slot + 1)
                or event is None
                or not self._ready
                or event.parent != parent
                or event.challenge != challenge
            ):
                raise Unconfirmed()
            self._clear()
            self._slot += 1
            # The choice deadline travels with the event until its final write.
            # Once erased, only the profile's own confirmation is outstanding.
            self._profile = parent
            self._arm(at, profile_until)
            return event
