"""Bind a standing name observation before either source can dispatch."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from threading import Lock
from uuid import UUID

from pydantic import Field
from sqlalchemy import Connection, Engine, text
from sqlalchemy.orm import Session

from game_market_intel import igdb_maintenance
from game_market_intel.api.bff_lookup_host import Packet, Search
from game_market_intel.api.bff_provider_window import Window
from game_market_intel.api.bff_search_admission import Key
from game_market_intel.api.bff_standing_lanes import LANES, USES, Lane, Use
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    current_authorization,
)
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_availability import Review
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.services.lookup_snapshot import Manifest
from game_market_intel.storage.postgresql.intake_catalog import DUAL_RISK
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.standing_catalog import CONTRACT

_DRAW = text(
    "SELECT gmi.provider_draw(:owner,:trial,:build,:fence,:scope,:parent,"
    ":request,'name',0,NULL,NULL,:name,:name,:until,NULL,NULL,NULL)"
)
_CURRENT = text(
    "SELECT gmi.provider_name_current(:owner,:trial,:build,:fence,:scope,"
    ":parent,:request,:name)"
)
_LOCK = text("SELECT pg_try_advisory_lock_shared(18413,16)")
_ZERO = "0" * 64


def direct_session(engine: Engine) -> bool:
    """Match the admitted direct engine, with no routing overrides."""
    host = engine.url.host
    query = engine.url.query
    return bool(
        host
        and engine.dialect.driver == "psycopg"
        and not {"host", "hostaddr", "service"}.intersection(query)
        and (
            host in ("127.0.0.1", "::1")
            or (
                host.endswith(".neon.tech")
                and "-pooler" not in host
                and query.get("sslmode") == "verify-full"
                and "sslrootcert" not in query
            )
        )
    )


def owner_pin(build: str, trial: UUID, owner: UUID) -> str:
    return digest(["serial-name-owner-v1", build, str(trial), str(owner)])


def name_fence(window: Window) -> str:
    """Shared exclusive installation for the selected account."""
    if (
        window.purpose != "product"
        or not window.names
        or not set(window.uses) <= USES
        or window.period_seconds > 600
        or window.turns > 17
        or window.ends - window.starts > timedelta(hours=3)
        or _ZERO in (window.pin, window.authorization, window.permission)
    ):
        raise Unconfirmed()
    return sha256(b"igdb-hold-v1:" + window.pin.encode("ascii")).hexdigest()


def _now() -> datetime:
    """Use current UTC for each admission and dispatch."""
    return datetime.now(UTC)


class _Evidence(Frozen):
    manifest: Manifest
    review: Review


class Observation(Frozen):
    """Exact standing observation. Repair draws remain unavailable."""

    window: Window
    purpose: Use
    ordinal: int = Field(strict=True, ge=1, le=17)
    previous: UUID
    result: Hash
    lane: Lane
    intent: Hash
    recovery: None
    evidence: _Evidence = Field(repr=False)


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise Unconfirmed()
    return result


def _template(raw: object, window: Window, key: Key, fence: str) -> Packet:
    return checked_template(
        raw,
        window,
        fence,
        key.proof,
        key.trial,
        key.build,
        key.operation,
        key.draw,
        "name",
        key.name,
    )


def checked_template(
    raw: object,
    window: Window,
    fence: str,
    proof: BusinessSessionAuthorization,
    trial: UUID,
    build: str,
    operation: UUID,
    draw: UUID,
    lane: Lane,
    intent: str,
) -> Packet:
    """Reconcile a committed operator witness with this exact parent."""
    if type(raw) is not str or not 0 < len(raw.encode("utf-8")) <= 98304:
        raise Unconfirmed()
    # Reconcile the exact decoded fields, without relying on JSON key order.
    data = json.loads(raw, object_pairs_hook=_unique)
    item = Observation.model_validate_json(raw)
    if item.model_dump(mode="json", warnings="error") != data:
        raise Unconfirmed()
    spec = item.evidence.manifest
    spec.verify()
    packet = Packet(manifest=spec, review=item.evidence.review, title=lane)
    ticket, order = spec.assignment.ticket, spec.order
    release = spec.clearance
    policy, joint = release.decision, release.joint
    now = _now()
    if (
        item.window != window
        or item.ordinal > window.turns
        or not item.previous.int
        or item.previous in (order.request, order.origin, operation, draw)
        or item.result == _ZERO
        or item.intent != intent
        or item.lane != lane
        or item.purpose != LANES[lane]
        or item.purpose not in window.uses
        or joint is None
        or joint.decision != window.authorization
        or joint.discovery.trial != digest(str(trial))
        or packet.scope_pin(trial) != window.pin
        or policy.permission != window.permission
        or policy.purpose != "exact-windows-base-lookup-v1"
        or policy.feature != "lookup"
        or ticket.binding.feature != "lookup"
        or order.subject is None
        or spec.assignment.generation != fence
        or policy.generation != fence
        or ticket.review != packet.review.key
        or order.owner_id != proof.owner
        or order.deployment != build
        or draw in (order.request, order.origin)
        or order.deadline != policy.until
        or not window.starts <= policy.approved <= ticket.opens <= now < policy.until
        or policy.until > window.lease_end(policy.approved)
        or policy.until > proof.admission_deadline
    ):
        raise Unconfirmed()
    release.check(release.baseline, ticket, packet.review, now, 25, 4)
    return packet


@dataclass(frozen=True, repr=False)
class NameAdapter:
    """Only a server-installed scope can select an owner and commit a draw."""

    engine: Engine
    contract: str
    trial: UUID
    build: str
    owner: UUID
    window: Window
    bind_and_enrol: Callable[[Window, Key, Packet], None]
    parent_active: Callable[[], bool]
    capture: Callable[[Key, str], None] | None = None

    @property
    def fence(self) -> str:
        return name_fence(self.window)

    def covers(self, owner: UUID) -> bool:
        return (
            self.owner == owner
            and igdb_maintenance.issuance.audience()
            == owner_pin(self.build, self.trial, owner)
        )

    def _valid(self, key: Key, until: datetime) -> bool:
        return (
            self.parent_active() is True
            and current_authorization() is key.proof
            and self.covers(key.proof.owner)
            and igdb_maintenance.issuance.matches(self.fence)
            and self.window.starts
            <= _now()
            < min(until, self.window.ends, key.proof.admission_deadline)
        )

    def _key(
        self,
        owner: UUID,
        trial: UUID,
        parent: UUID,
        request: GameIdentityMatchResolveRequest,
    ) -> Key:
        proof = current_authorization()
        window = self.window
        if (
            proof is None
            or proof.owner != owner
            or not proof.session.int
            or not owner.int
            or trial != self.trial
            or not trial.int
            or not parent.int
            or self.contract not in (CONTRACT, *DUAL_RISK)
            or re.fullmatch("[a-f0-9]{40}", self.build) is None
            or self.engine.dialect.name != "postgresql"
            or not direct_session(self.engine)
            or self.engine.echo
            or not self.engine.hide_parameters
            or not callable(self.bind_and_enrol)
            or Window.model_validate_json(window.model_dump_json()) != window
            or type(request) is not GameIdentityMatchResolveRequest
        ):
            raise Unconfirmed()
        original = GameIdentityMatchResolveRequest.model_validate(request.model_dump())
        search = Search(mode="name", **original.model_dump())
        key = Key(proof, trial, self.build, parent, search)
        if not self._valid(key, window.ends):
            raise Unconfirmed()
        return key

    def _transaction(
        self,
        connection: Connection,
        key: Key,
        until: datetime,
        *,
        draw: bool,
        lock: bool,
    ) -> object:
        if (
            not self._valid(key, until)
            or connection.in_transaction()
            or (draw and lock)
        ):
            raise Unconfirmed()
        args: dict[str, object] = dict(
            owner=key.proof.owner,
            trial=key.trial,
            build=key.build,
            fence=self.fence,
            scope=self.window.permission,
            parent=key.operation,
            request=key.draw,
            name=key.name,
        )
        if draw:
            args["until"] = min(until, key.proof.admission_deadline)
        with Session(connection) as session, session.begin():
            bind_transaction_authorization(session, key.proof.owner)
            if lock and session.scalar(_LOCK) is not True:
                raise Unconfirmed()
            if not self._valid(key, until):
                raise Unconfirmed()
            value = session.scalar(_DRAW if draw else _CURRENT, args)
            if draw and self.capture is not None:
                if type(value) is not str or not 0 < len(value.encode()) <= 98304:
                    raise Unconfirmed()
                # Reject a different task before committing its draw. Full
                # witness validation and enrolment still precede dispatch.
                self.capture(key, value)
        if connection.in_transaction() or not self._valid(key, until):
            raise Unconfirmed()
        return value

    def admit(
        self,
        owner: UUID,
        trial: UUID,
        operation: UUID,
        request: GameIdentityMatchResolveRequest,
    ) -> NameLease:
        """Run once. Any exception requires independent operator reconciliation."""
        try:
            key = self._key(owner, trial, operation, request)
            with self.engine.connect() as c:
                c.detach()
                raw = self._transaction(c, key, self.window.ends, draw=True, lock=False)
            template = _template(raw, self.window, key, self.fence)
            until = template.manifest.order.deadline
            if not self._valid(key, until):
                raise Unconfirmed()
            # A second, separately committed turn is required. Its binder must
            # call Window.bind with key.search and key.draw and Store.enroll()
            # under this login. Read it back over another direct session.
            self.bind_and_enrol(self.window, key, template)
            with self.engine.connect() as c:
                c.detach()
                if self._transaction(c, key, until, draw=False, lock=False) is not True:
                    raise Unconfirmed()
            if not self._valid(key, until):
                raise Unconfirmed()
            return NameLease(self, key, until)
        except Exception:
            pass
        # Do not propagate a raw DB exception, witness or submitted name.
        raise Unconfirmed()


@dataclass(repr=False)
class NameLease:
    """Companion fence only. TrialIdentityTransport retains stage/byte permits."""

    adapter: NameAdapter
    key: Key
    until: datetime
    _gate: Lock = field(default_factory=Lock, init=False)
    _started: int = field(default=0, init=False)
    _stopped: bool = field(default=False, init=False)

    @contextmanager
    def companion(self) -> Iterator[Callable[[], bool]]:
        """Hold the SC130 session barrier through one companion handoff."""
        if not self._gate.acquire(blocking=False):
            raise Unconfirmed()
        inside = False
        downstream: BaseException | None = None

        def active() -> bool:
            return inside and self.adapter._valid(self.key, self.until)

        try:
            if self._stopped or self._started >= 3:
                raise Unconfirmed()
            self._started += 1
            if not self.adapter._valid(self.key, self.until):
                raise Unconfirmed()
            with self.adapter.engine.connect() as c:
                c.detach()
                current = self.adapter._transaction(
                    c, self.key, self.until, draw=False, lock=True
                )
                if current is not True:
                    raise Unconfirmed()
                inside = True
                if not active():
                    raise Unconfirmed()
                try:
                    yield active
                except BaseException as cause:
                    downstream = cause
                    raise
                finally:
                    inside = False
            return
        except BaseException as error:
            self._stopped = True
            if error is downstream or not isinstance(error, Exception):
                raise
        finally:
            self._gate.release()
        raise Unconfirmed()
