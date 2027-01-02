"""One task, one readiness signal and one receiving product.

Notifications have no authority. PostgreSQL verifies the witness for the
same login and parent at claim. No listener outlives the pre-admission wait.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import timedelta
from hashlib import sha256
from threading import Lock
from time import monotonic
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveData
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed

from . import bff_standing_delivery as delivery
from . import bff_standing_name as names
from .bff_provider_query import GameRead
from .bff_search_admission import Key
from .bff_standing_exchange import ExchangeTrace, Job, Submitted
from .bff_standing_lanes import CompanionLease, read_lane
from .bff_standing_result import NameResult
from .bff_trial_identity import IGDB_SOURCE_SECONDS

if TYPE_CHECKING:
    from .bff_provider_window import Discovery
    from .bff_standing_preview import PreviewReadback
    from .bff_standing_selection import Selection


@dataclass(slots=True, repr=False)
class WaitBudget:
    """Remember the first observed refusal without sampling any guard twice."""

    seconds: Callable[[], float]
    cancelled: Callable[[], bool] | None = None
    _cause: str | None = field(default=None, init=False)

    def __call__(self) -> float:
        if self.cancelled is not None and self.cancelled():
            self._cause = self._cause or "cancelled_before_admission"
            return 0.0
        left = self.seconds()
        if left <= 0:
            self._cause = self._cause or "monotonic_expired"
        return left

    def check(
        self,
        valid: bool,
        reason: Literal["authorization_lost", "task_deadline", "receiver_closed"],
    ) -> bool:
        if not valid and self._cause is None:
            self._cause = reason
        return valid

    def detail(self) -> dict[str, object]:
        return {"wait_cause": self._cause} if self._cause is not None else {}


def channel(scope: str, parent: UUID) -> str:
    """Private identifiers and the query never appear on the notification bus."""
    if not parent.int:
        raise Unconfirmed()
    return "gml_" + digest(["standing-wake-v1", scope, str(parent)])[:56]


@dataclass(slots=True, repr=False)
class Handoff:
    task: Submitted
    observation: str | None = None
    _draw: Lock = field(default_factory=Lock, init=False)
    _lease: CompanionLease | None = field(default=None, init=False)
    _remaining: Callable[[], float] | None = field(default=None, init=False)

    def receiver_available(self) -> bool:
        """Pre-admission only. An admitted operation owns its cleanup."""
        relay = self.task.job.source.choice_relay
        return relay is None or relay.waiting_allowed() is True

    def _can_draw(self) -> bool:
        return (
            self._remaining is not None
            and self._remaining() > IGDB_SOURCE_SECONDS
            and names._now() + timedelta(seconds=IGDB_SOURCE_SECONDS)
            < self.task.job.deadline
        )

    def claim(self, source: Discovery, query: GameRead, session: UUID) -> None:
        job = self.task.job
        if (
            not self._draw.acquire(blocking=False)
            or self.observation is not None
            or job.source is not source
            or job.session != session
            or job.request != query
            or read_lane(query) not in ("identity", "prepared")
            or not source.companion_intake
            or not self._can_draw()
            or job.current() is not True
        ):
            raise Unconfirmed()

    def reconciled(self, lease: CompanionLease) -> None:
        # Capture precedes commit. Require a successful, reconciled IGDB turn
        # before the product can submit even a perfectly matching digest.
        job = self.task.job
        key = job.request
        if (
            not self._draw.locked()
            or self.observation is None
            or self._lease is not None
            or not isinstance(key, GameRead)
            or lease.session != job.session
            or lease.until > job.deadline
            or job.current() is not True
            or not lease.current(job.source, key)
        ):
            raise Unconfirmed()
        self._lease = lease

    def deliver(
        self,
        result: Selection | PreviewReadback,
        authorized: Callable[[], bool],
        display: delivery.IdentityDisplay | delivery.PreviewDisplay | None = None,
    ) -> None:
        lease = self._lease
        job = self.task.job
        if lease is None or self.observation is None:
            raise Unconfirmed()

        def current() -> bool:
            return authorized() is True and job.current() is True and lease.live()

        key = job.request
        if not isinstance(key, GameRead):
            raise Unconfirmed()
        if delivery.requires_client(job.source.controller.contract, read_lane(key)):
            if display is None:
                raise Unconfirmed()
            self.task.receive(
                self.observation, result, display=display, authorized=current
            )
        else:
            self.task.receive(self.observation, result, authorized=current)
        # A committed receipt survives a later revocation. Withhold the result
        # and reconcile the existing task without submitting a second time.
        if not lease.current(job.source, key) or not current():
            raise Unconfirmed()

    def capture(self, key: Key | GameRead, raw: str) -> None:
        job = self.task.job
        item = names.Observation.model_validate_json(raw)
        proof = current_authorization()
        if proof is None or proof.session != job.session:
            raise Unconfirmed()
        if isinstance(key, Key):
            if key.proof is not proof:
                raise Unconfirmed()
            lane, intent = "name", key.name
        elif key.owner == proof.owner:
            lane, intent = read_lane(key), key.rights
            if lane != "profile" and (
                lane not in ("identity", "prepared")
                or not self._draw.locked()
                or not self._can_draw()
            ):
                raise Unconfirmed()
        else:
            raise Unconfirmed()
        if (
            self.observation is not None
            or key != job.request
            or item.ordinal != self.task.ordinal
            or item.intent != intent
            or item.window != job.source.window
            or item.lane != lane
            or item.evidence.manifest.order.deadline > job.deadline
            or names._now() + timedelta(seconds=IGDB_SOURCE_SECONDS)
            >= item.evidence.manifest.order.deadline
            or job.current() is not True
        ):
            raise Unconfirmed()
        self.observation = sha256(raw.encode()).hexdigest()

    def finish(self, data: GameIdentityMatchResolveData) -> None:
        if self.observation is None:
            raise Unconfirmed()
        self.task.receive(
            self.observation, NameResult.from_matches(data), original=data
        )


_profile: ContextVar[Handoff | None] = ContextVar("standing_profile", default=None)


@contextmanager
def profile_claim(
    handoff: Handoff | None,
) -> Iterator[Callable[[GameRead, str], None] | None]:
    """Keep the same task through the owned worker, including cancellation."""
    token = _profile.set(handoff)
    try:
        yield handoff.capture if handoff is not None else None
    finally:
        _profile.reset(token)


def profile_admitted(query: GameRead, session: UUID) -> None:
    """Only the host calls this, after entry commits and its readback checks."""
    handoff = _profile.get()
    if handoff is None:
        return
    if (
        type(handoff) is not Handoff
        or handoff.observation is None
        or query.purpose != "profile"
        or handoff.task.job.request != query
        or handoff.task.job.session != session
    ):
        raise Unconfirmed()
    from .bff_standing_progress import admitted

    admitted(handoff)


def stage_companion(
    source: Discovery,
    query: GameRead,
    session: UUID,
    remaining: Callable[[], float],
    active: Callable[[], bool],
) -> Handoff:
    """Wait on an owned worker before the source clock or an image claim starts."""
    proof = current_authorization()
    lane = read_lane(query)
    if (
        proof is None
        or proof.session != session
        or proof.owner != query.owner
        or not source.companion_intake
        or source.companion_current is None
        or lane not in ("identity", "prepared")
        or (lane == "identity" and not callable(source.selection_result))
        or (lane == "prepared" and not callable(source.preview_delivery))
    ):
        raise Unconfirmed()
    started = monotonic()
    now = names._now()
    deadline = min(
        now + timedelta(seconds=min(remaining(), 600)),
        source.window.ends,
        query.until,
        proof.admission_deadline,
    )
    stop = started + (deadline - now).total_seconds()

    def left() -> float:
        return min(remaining(), stop - monotonic())

    def current() -> bool:
        # The final presentation may have refreshed the same login. Never
        # renew the task or the earlier session cutoff with the new proof.
        latest = current_authorization()
        return (
            latest is not None
            and latest == proof
            and active() is True
            and left() > 0
            and names._now() < min(deadline, latest.admission_deadline)
        )

    job = Job(source, query, session, deadline, current)
    note = await_offer(job, left)
    if (
        note.task.job is not job
        or note.observation is not None
        or note._remaining is not None
        or not current()
    ):
        raise Unconfirmed()
    note._remaining = left
    if not note._can_draw():
        raise Unconfirmed()
    return note


def await_offer(job: Job, remaining: Callable[[], float]) -> Handoff:
    """Wait without holding a transaction or consuming a scheduler turn or draw."""
    trace = ExchangeTrace("wait")
    try:
        # Disabled web factories must not load a database driver or its metadata.
        from psycopg import Connection, sql

        with trace.observe():
            _, args = job._bindings()
            parent = args["parent"]
        if not isinstance(parent, UUID):
            raise Unconfirmed()
        signal = channel(job.source.window.permission, parent)
        # Preserve the IGDB lifecycle within both the monotonic search budget
        # and the earlier login, parent, order and task cutoffs.
        reserve = timedelta(seconds=IGDB_SOURCE_SECONDS)

        def enough(handoff: Handoff | None = None) -> bool:
            # Submission itself validates initial receiver presence. After
            # commit do not wait for an offer this receiver can no longer use.
            relay = job.source.choice_relay
            if relay is not None and relay.closed:
                trace.stage = "receiver_unavailable"
                if type(remaining) is WaitBudget:
                    remaining.check(False, "receiver_closed")
                return False
            if handoff is not None and not handoff.receiver_available():
                trace.stage = "receiver_unavailable"
                return False
            if job.current() is not True:
                trace.stage = "task_inactive"
                return False
            if job.source.active() is not True:
                trace.stage = "authority_inactive"
                return False
            if not remaining() > reserve.total_seconds():
                trace.stage = "wait_budget"
                return False
            if names._now() + reserve >= job.deadline:
                trace.stage = "task_deadline"
                return False
            return True

        with trace.observe():
            if not enough():
                raise Unconfirmed()
        trace.stage = "connect"
        with job.source.controller.engine.connect() as listener, trace.observe():
            trace.stage = "detach"
            peer = listener.connection.driver_connection
            listener.detach()
            if not isinstance(peer, Connection) or listener.in_transaction():
                raise Unconfirmed()
            trace.stage = "listen_begin"
            with listener.begin(), trace.observe():
                trace.stage = "listen"
                with peer.cursor() as cursor, trace.observe():
                    cursor.execute(sql.SQL("LISTEN {}").format(sql.Identifier(signal)))
                    trace.stage = "cursor_close"
                trace.stage = "listen_commit"
            trace.stage = "pre_submit"
            if listener.in_transaction() or not enough():
                raise Unconfirmed()
            trace.stage, trace.transaction = "submit", "submit_unconfirmed"
            handoff = Handoff(job.submit(remaining=remaining))
            trace.transaction = "submit_returned"
            trace.stage = "registration_progress"
            from .bff_standing_progress import registered

            registered(job, handoff)
            trace.stage = "wait_budget"
            while enough(handoff):
                trace.stage = "notification"
                pending = peer.notifies(timeout=0.25, stop_after=1)
                with closing(pending) as notices, trace.observe():
                    wake = next(notices, None)
                    trace.stage = "notification_close"
                if wake is not None:
                    trace.stage = "validate"
                    if wake.channel != signal or wake.payload or not enough(handoff):
                        raise Unconfirmed()
                    trace.stage = "listener_close"
                    return handoff
                trace.stage = "wait_budget"
            # A missing notification does not establish that the task was lost.
            raise Unconfirmed()
    except Exception as error:
        if trace.first and type(remaining) is WaitBudget:
            trace.first.update(remaining.detail())
            stage = trace.first.get("wait_stage")
            if stage in ("task_inactive", "receiver_unavailable"):
                trace.first.setdefault("wait_cause", "unknown")
        trace.report(error)
        if type(job) is Job:
            relay = job.source.choice_relay
            if relay is not None and not relay.closed:
                job.source.stop_choice()
    raise Unconfirmed()
