"""Private startup and readback for a separately admitted two-game R2 panel.

A server-held decision identifies the original task. Neither a browser cursor
nor a database row may supply the expected protocol or history. Keep the proof
in process. Only the status word is suitable for an authenticated projection.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal, cast, get_args
from uuid import UUID

from sqlalchemy import Engine, text

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    checking_session,
    completing_only,
    execution_budget,
    protected_session,
)
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    PANEL_PROTOCOLS,
)
from game_market_intel.storage.postgresql.evaluation_store import Scope

from .experiment_bridge import Bridge, Worker
from .experiment_panel_worker import Result, Start, resume
from .experiment_review import matches_protocol
from .experiment_successor import Successor
from .experiment_supervisor import Client

type Status = Literal["accepted", "sealed", "inactive", "absent", "reconcile"]


@dataclass(frozen=True, repr=False)
class Pickup:
    start: Start
    binding: str
    ticket_deadline: datetime
    occupied_until: datetime
    verification_required: bool


@dataclass(frozen=True, repr=False)
class Intent:
    """Only the startup worker may consume this. It cannot authorize a ballot."""

    proof: BusinessSessionAuthorization
    cursor: str
    recorded: datetime
    until: datetime
    binding: str
    ticket_deadline: datetime
    occupied_until: datetime
    verification_required: bool
    generation: int


def _pin(value: str) -> bool:
    return (
        type(value) is str
        and re.fullmatch("[a-f0-9]{64}", value) is not None
        and value != "0" * 64
    )


def _stamp(value: str) -> datetime:
    if not re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)", value
    ):
        raise ValueError
    stamp = datetime.fromisoformat(value)
    require_utc(stamp)
    return stamp


@dataclass(frozen=True, repr=False)
class Queue:
    """Pins supplied independently by the approved deployment, never a request."""

    scope: Scope
    trial: UUID
    ticket: UUID
    history: str
    protocol: str
    approval: str
    deadline: datetime

    def _check(self, packet: Registration, release: str, at: datetime) -> None:
        require_utc(at)
        require_utc(self.deadline)
        order = packet.order
        keys = (self.scope.owner, self.scope.study, self.trial, self.ticket)
        if (
            any(type(key) is not UUID or not key.int for key in keys)
            or len(set(keys)) != 4
            or not all(_pin(v) for v in (self.history, self.approval, self.scope.seal))
            or self.history == self.protocol
            or self.protocol not in PANEL_PROTOCOLS
            or not matches_protocol(self.protocol)
            or self.protocol != order.rules.review_protocol
            or self.approval != order.approval
            or self.trial != packet.trial
            or self.scope.release != release
            or packet.deployment != release
            or self.scope.study != order.rules.study
            or self.scope.owner != order.owner
            or self.scope.seal != packet.seal
            or len(order.selections) != 2
            or not order.opens <= at < self.deadline <= order.closes
        ):
            raise PermissionError("Different or inactive R2 panel.")

    def _session(self, bridge: Bridge) -> BusinessSessionAuthorization:
        self._check(bridge.registration, bridge.release(), bridge.clock())
        proof = current_authorization()
        if (
            bridge.approval.scope != self.scope
            or bridge.permit is None
            or bridge.repair is not None
            or bridge.policy.synthetic
            or proof is None
            or proof.owner != self.scope.owner
            or not proof.session.int
            or bridge.clock() >= proof.admission_deadline
        ):
            raise PermissionError("Inactive panel session.")
        return proof

    def accept(
        self,
        worker: Worker,
        checkpoint: str,
        *,
        checked_until: datetime | None = None,
    ) -> None:
        """One fenced start. Reconcile a lost commit via status, never resend."""
        bridge, ticket = worker.bridge, worker.ticket
        proof = self._session(bridge)
        ticket.schedule(bridge.registration.order)
        at = bridge.clock()
        if checked_until is not None:
            checked_until = min(
                checked_until, proof.admission_deadline, worker.lease.until
            )
            if at >= checked_until:
                raise TimeoutError("Launch check elapsed before acceptance.")
        if (
            worker.window is not None
            or ticket.ticket != self.ticket
            or ticket.lane
            or ticket.stopped is not None
            or not _pin(ticket.binding)
            or not _pin(checkpoint)
            or ticket.binding == checkpoint
            or not worker.agent.int
            or not worker.lease.permit.int
            or worker.lease.head not in (ticket.binding, checkpoint)
            or not ticket.opens <= at < worker.lease.until
            or worker.lease.until > ticket.deadline
            or ticket.deadline > self.deadline
        ):
            raise PermissionError("Invalid panel start.")
        accepted = bridge.apply(
            "panel_accept",
            *worker.args(checkpoint),
            proof.admission_deadline,
            self.history,
            self.deadline,
            acceptance_until=checked_until,
        )
        if accepted is not True:
            raise PermissionError("Panel acceptance unconfirmed.")

    def status(self, bridge: Bridge, binding: str, checkpoint: str) -> Status:
        """Read custody in the original authenticated session. No acquisition."""
        self._session(bridge)
        if not _pin(binding) or not _pin(checkpoint) or binding == checkpoint:
            raise PermissionError("Unbound panel status.")
        value = bridge.apply(
            "panel_status",
            self.ticket,
            binding,
            checkpoint,
            self.history,
            self.deadline,
        )
        if type(value) is not str or value not in get_args(Status.__value__):
            raise PermissionError("Unconfirmed panel status.")
        return cast(Status, value)

    def _read(self, engine: Engine, *, launch: bool) -> object:
        scope = self.scope
        query = (
            "SELECT gmi.study_panel_launch_wake(:o,:s,:p,:r)"
            if launch
            else "SELECT gmi.study_panel_wake(:o,:s,:p,:r)"
        )
        with engine.begin() as conn:
            conn.exec_driver_sql("SET LOCAL statement_timeout='5s'")
            conn.exec_driver_sql("SET LOCAL lock_timeout='1s'")
            row: object = conn.execute(
                text(query),
                dict(o=scope.owner, s=scope.study, p=scope.seal, r=scope.release),
            ).scalar_one()
        return row

    def intent(
        self,
        engine: Engine,
        packet: Registration,
        release: str,
        clock: Callable[[], datetime],
    ) -> Intent | None:
        """Retrieve one explicit, still unaccepted instruction, never a start."""
        self._check(packet, release, clock())
        row = self._read(engine, launch=True)
        if row is None:
            return None
        try:
            if type(row) is not dict or "generation" not in row:
                raise ValueError
            fields = row.copy()
            generation = fields.pop("generation")
            if type(generation) is not int or generation not in (0, 1):
                raise ValueError
            data, proof, ticket, occupied = self._projection(fields, "cursor")
            recorded = _stamp(data["accepted"])
            until = _stamp(data["until"])
            if (
                not packet.order.opens <= recorded <= clock() < until
                or until > packet.order.closes
                or not recorded <= occupied <= ticket
                or (generation == 0) != (occupied == recorded)
            ):
                raise ValueError
            return Intent(
                proof,
                data["cursor"],
                recorded,
                until,
                data["binding"],
                ticket,
                occupied,
                data["auth"] == "verification_required",
                generation,
            )
        except (ValueError, TypeError, SessionAuthorizationRequired):
            raise PermissionError("Unverified panel instruction.") from None

    def wake(
        self,
        engine: Engine,
        packet: Registration,
        release: str,
        clock: Callable[[], datetime],
    ) -> Pickup | None:
        """Read on a separate connection. No receipt survives a failed commit."""
        self._check(packet, release, clock())
        row = self._read(engine, launch=False)
        if row is None:
            return None
        try:
            item = self._decode(row)
            start = item.start
            start.require(clock())
            if (
                start.accepted < packet.order.opens
                or start.until > packet.order.closes
                or not start.accepted < item.occupied_until <= packet.order.closes
            ):
                raise ValueError
        except (ValueError, TypeError, SessionAuthorizationRequired):
            raise PermissionError("Unverified panel session.") from None
        return item

    def _projection(
        self, row: object, key: Literal["checkpoint", "cursor"]
    ) -> tuple[dict[str, str], BusinessSessionAuthorization, datetime, datetime]:
        pins = {
            "owner": str(self.scope.owner),
            "study": str(self.scope.study),
            "seal": self.scope.seal,
            "release": self.scope.release,
            "ticket": str(self.ticket),
            "history_pin": self.history,
            "protocol_hash": self.protocol,
            "approval": self.approval,
        }
        fields = {
            "binding",
            key,
            "accepted",
            "until",
            "session_id",
            "registered_deadline",
            "ticket_deadline",
            "session_policy",
            "credential_digest",
            "session_deadline",
            "session_idle_deadline",
            "occupied_until",
            "auth",
        }
        if (
            type(row) is not dict
            or set(row) != fields | pins.keys()
            or not all(type(v) is str and 0 < len(v) <= 160 for v in row.values())
            or any(row[k] != v for k, v in pins.items())
            or row["auth"] not in ("authorized", "verification_required")
            or not _pin(row["binding"])
            or not _pin(row[key])
            or row[key] == row["binding"]
            or not _pin(row["credential_digest"])
        ):
            raise ValueError
        session = UUID(row["session_id"])
        if not session.int or str(session) != row["session_id"]:
            raise ValueError
        proof = BusinessSessionAuthorization(
            self.scope.owner,
            session,
            bytes.fromhex(row["credential_digest"]),
            _stamp(row["session_deadline"]),
            row["session_policy"],
            _stamp(row["session_idle_deadline"]),
        )
        occupied = _stamp(row["occupied_until"])
        ticket = _stamp(row["ticket_deadline"])
        if (
            _stamp(row["registered_deadline"]) != self.deadline
            or not occupied <= ticket <= self.deadline
            or _stamp(row["until"])
            != min(self.deadline, ticket, proof.admission_deadline)
        ):
            raise ValueError
        return row, proof, ticket, occupied

    def _decode(self, row: object) -> Pickup:
        data, proof, ticket, occupied = self._projection(row, "checkpoint")
        start = Start(
            proof,
            self.scope.release,
            self.scope.seal,
            self.ticket,
            data["checkpoint"],
            _stamp(data["accepted"]),
            _stamp(data["until"]),
        )
        return Pickup(
            start,
            data["binding"],
            ticket,
            occupied,
            data["auth"] == "verification_required",
        )

    def run(
        self,
        engine: Engine,
        lane: Successor,
        client: Client,
        *,
        previous: Worker | None = None,
        revalidate: Callable[[UUID], None] | None = None,
    ) -> Result | None:
        """One private service pickup. A missing wake never authorizes work."""
        bridge = lane.study.bridge
        if (
            current_authorization() is not None
            or checking_session() is not None
            or completing_only()
            or bridge.approval.scope != self.scope
            or bridge.permit is None
            or bridge.policy.synthetic
            or bridge.repair is not None
            or bridge.reference_gate is not None
            or bridge.panel_gate is not None
            or bridge.custody is not None
            or (previous is not None and previous.bridge is not bridge)
        ):
            raise PermissionError("Dedicated panel worker required.")
        packet, release, clock = bridge.registration, bridge.release(), bridge.clock
        bridge.approval.match(packet, release)
        item = self.wake(engine, packet, release, clock)
        if item is None:
            return None
        start = item.start
        proof = replace(start.proof, idle_deadline=start.until)

        def require_session() -> None:
            current = current_authorization()
            if (
                current is None
                or current != proof
                or current.admission_deadline != start.until
                or bridge.release() != release
            ):
                raise PermissionError("Panel session changed.")
            start.require(clock())

        def refresh() -> None:
            require_session()
            if revalidate is None:
                raise PermissionError("Panel verification required.")
            bridge.authorize()
            require_session()
            observed = current_authorization()
            at = clock()
            start.require(at)
            with (
                execution_budget((start.until - at).total_seconds()),
                protected_session(proof.owner, proof.session, proof.credential_digest),
            ):
                revalidate(proof.owner)
            if current_authorization() is not observed:
                raise PermissionError("Replaced panel session.")
            require_session()

        with authorization_scope(proof):
            if item.verification_required:
                refresh()
                item = self._renewed(engine, packet, release, clock, item)
            pickup = item
            if previous is not None and (
                previous.target != (self.ticket, pickup.binding)
                or previous.ticket.deadline != pickup.ticket_deadline
                or previous.ticket.stopped is not None
                or previous.ticket.lane
                or previous.window is not None
                or previous.lease.until != pickup.occupied_until
            ):
                raise PermissionError("Unrelated panel lease.")

            def status() -> Status:
                require_session()
                state = self.status(bridge, pickup.binding, start.checkpoint)
                require_session()
                return state

            def active() -> Start:
                require_session()
                return self._renewed(
                    engine, packet, release, clock, pickup, refresh=refresh
                ).start

            # Reconcile an interrupted contact before considering any new work.
            # During execution the current contact itself can be unsettled.
            state = status()
            if state != "accepted":
                return Result("blocked" if state == "inactive" else "reconcile")
            if previous is None and clock() < pickup.occupied_until:
                return Result("blocked")
            return resume(
                lane,
                start,
                active,
                client,
                sealed=lambda: status() == "sealed",
                previous=previous,
                occupied_until=pickup.occupied_until,
            )

    def active(
        self,
        engine: Engine,
        packet: Registration,
        release: str,
        clock: Callable[[], datetime],
        pickup: Pickup,
    ) -> Start:
        """Recheck authority inside a turn, independently of pending settlement.

        Status can legitimately be reconcile while the current worker owns
        an issued contact. Only the journal and contact fences decide progress.
        """
        return self._renewed(engine, packet, release, clock, pickup).start

    def _renewed(
        self,
        engine: Engine,
        packet: Registration,
        release: str,
        clock: Callable[[], datetime],
        pickup: Pickup,
        *,
        refresh: Callable[[], None] | None = None,
    ) -> Pickup:
        start = pickup.start
        start.require(clock())
        current = current_authorization()
        if (
            current is None
            or current != start.proof
            or current.admission_deadline < start.until
        ):
            raise PermissionError("Different panel session.")
        renewed = self.wake(engine, packet, release, clock)
        if (
            renewed is None
            or renewed.binding != pickup.binding
            or renewed.ticket_deadline != pickup.ticket_deadline
            or renewed.start != start
            or renewed.start.proof.admission_deadline != start.proof.admission_deadline
        ):
            raise PermissionError("Unconfirmed panel authority.")
        if renewed.verification_required:
            # Only refresh the same bound pickup, then require one new committed
            # observation. Never use a stale proof or retry a business action.
            if refresh is None:
                raise PermissionError("Unconfirmed panel authority.")
            refresh()
            return self._renewed(engine, packet, release, clock, renewed)
        return renewed
