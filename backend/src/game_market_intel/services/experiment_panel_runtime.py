"""Server-only R2 enrollment and service-owned pickup of a durable panel.

The manifest pins a single task. A notification is only a hint to check the
database. No browser callback, request context or gate survives the handoff.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import ExitStack
from contextvars import Context
from dataclasses import dataclass, field, replace
from datetime import datetime
from threading import Event, Lock
from typing import TYPE_CHECKING, Literal, Protocol
from uuid import UUID, uuid4

from pydantic import Field, field_serializer

from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    execution_budget,
    protected_session,
)
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
    COMBINED,
    INHERITING,
    ORDERED,
    PANEL_PROTOCOLS,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.research_reports.strategy_contract import Hash

from . import experiment_request_trace as trace
from .experiment_panel_projection import Lane
from .experiment_timing import Sink, monitor

if TYPE_CHECKING:
    from concurrent.futures import ThreadPoolExecutor

    from sqlalchemy import Engine

    from game_market_intel.research_reports.quality_pair.experiment_admission import (
        Registration,
    )
    from game_market_intel.research_reports.quality_pair.experiment_journal import (
        Journal,
        Ticket,
    )
    from game_market_intel.storage.postgresql.evaluation_store import ReceiptFrame

    from .experiment_bridge import Bridge, Lease, Worker
    from .experiment_panel_queue import Pickup, Queue
    from .experiment_panel_worker import Result
    from .experiment_successor import Successor
    from .experiment_supervisor import Client


class PreviewReceipt(Frozen):
    """The controller attests the verified event inside the pinned manifest."""

    preview_seal: Hash
    event_digest: Hash
    scope: Hash
    binding: Hash


class PanelGrant(Frozen):
    """Admission material inside a separately pinned deployment manifest."""

    version: Literal[
        "independent-panel-v2",
        "independent-panel-v3",
        "independent-panel-v4",
        "independent-panel-v5",
        "independent-panel-v6",
        "independent-panel-v6b",
        "independent-panel-v6c",
        "independent-panel-v6d",
        "independent-panel-v6e",
    ]
    owner: UUID
    study: UUID
    trial: UUID
    ticket: UUID
    seal: Hash
    release: str = Field(pattern="^[0-9a-f]{40}$")
    protocol: Hash
    approval: Hash
    history: Hash
    projection: Hash
    ledger: Hash
    deadline: datetime
    lanes: tuple[Lane, Lane] = Field(repr=False)

    # A fresh, private draw committed once in the pre-window manifest.
    # Never included in requests, diagnostics or the public projection.
    execution: Hash | None = Field(
        default=None, repr=False, exclude_if=lambda value: value is None
    )

    predecessor: tuple[Lane, Lane] | None = Field(
        default=None, repr=False, exclude_if=lambda value: value is None
    )

    preview: Literal[True] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    receipt: PreviewReceipt | None = Field(
        default=None, repr=False, exclude_if=lambda value: value is None
    )
    audit_public: str | None = Field(
        default=None, repr=False, exclude_if=lambda value: value is None
    )

    @property
    def inline(self) -> bool:
        return self.version == "independent-panel-v6c"

    @property
    def renewed(self) -> bool:
        return self.version == "independent-panel-v6e"

    @property
    def blocks(self) -> bool:
        return self.renewed or self.version == "independent-panel-v6d"

    @property
    def allocated(self) -> bool:
        return self.version == "independent-panel-v6b" or self.inline or self.blocks

    def preview_scope(self) -> Hash:
        """Compare the signed research, independent of fresh use identities."""
        from game_market_intel.research_reports import blind_wire

        return canonical_sha256(
            [
                "panel-preview-v1"
                if self.execution is None
                else (
                    [
                        "panel-execution-v2",
                        self.version,
                        self.execution,
                        self.audit_public,
                    ]
                    if self.renewed
                    else ["panel-execution-v1", self.version, self.execution]
                ),
                str(self.owner),
                str(self.trial),
                self.release,
                self.approval,
                self.protocol,
                self.ledger,
                self.model_dump(mode="json", include={"predecessor"}),
                [
                    [lane.head, lane.case, lane.signature, lane.closed.isoformat()]
                    for lane in self.lanes
                ],
                blind_wire.SDK_VERSION,
                blind_wire.POLICY.limit,
            ]
        )

    def accepts_profile(
        self, *, replacement: bool, choice: bool = False, execution: bool = False
    ) -> bool:
        """Only the trusted controller issues a receipt, never the caller."""
        record = self.receipt
        if (
            sum((replacement, choice, execution)) > 1
            or self.renewed != (self.audit_public is not None)
            or (execution or choice) != (self.protocol == CHOICE)
            or execution != self.allocated
            or execution != (self.execution is not None)
            or (execution and self.predecessor is None)
            or self.execution
            in {
                self.seal,
                self.protocol,
                self.approval,
                self.history,
                self.projection,
                self.ledger,
                "0" * 64,
            }
        ):
            return False
        if not (replacement or choice or execution):
            return record is None and self.preview is None
        if replacement and self.protocol != CITATION:
            return False
        if choice and (
            self.version != "independent-panel-v6" or self.predecessor is None
        ):
            return False
        if self.preview is not None:
            return self.preview is True and record is None
        if record is None or record.scope != self.preview_scope():
            return False
        unique = {record.preview_seal, record.event_digest, self.seal, "0" * 64}
        return len(unique) == 4 and record.binding == canonical_sha256(
            [
                "panel-replacement-v1",
                record.scope,
                record.preview_seal,
                record.event_digest,
                self.seal,
                str(self.ticket),
                self.history,
                self.projection,
            ]
        )

    @field_serializer("lanes", "predecessor", when_used="json")
    def _canonical(
        self, lanes: tuple[Lane, Lane] | None
    ) -> list[dict[str, object]] | None:
        if lanes is None:
            return None
        # Match evidence_key across processes with different hash seeds.
        result = [lane.model_dump(mode="json") for lane in lanes]
        for lane in result:
            for item in lane["evidence"]:
                for arm in ("control", "candidate"):
                    item[arm].sort()
        return result

    def queue(self, packet: Registration, release: str) -> Queue:
        from game_market_intel.storage.postgresql.evaluation_store import Scope

        from .experiment_panel_queue import Queue

        require_utc(self.deadline)
        if self.audit_public is not None:
            from .experiment_panel_audit import public_key

            public_key(self.audit_public)
        pins = {
            self.seal,
            self.protocol,
            self.approval,
            self.history,
            self.projection,
            self.ledger,
        }
        if (
            len(pins) != 6
            or "0" * 64 in pins
            or self.protocol not in PANEL_PROTOCOLS
            or (self.preview is not None and self.protocol not in INHERITING)
            or (self.version == "independent-panel-v3") != (self.protocol == COMBINED)
            or (self.version == "independent-panel-v4") != (self.protocol == ORDERED)
            or (self.version == "independent-panel-v5") != (self.protocol == CITATION)
            or (self.version == "independent-panel-v6" or self.allocated)
            != (self.protocol == CHOICE)
            or self.allocated != (self.execution is not None)
            or (self.predecessor is not None) != (self.protocol in INHERITING)
            or (
                self.protocol == CHOICE
                and not self.accepts_profile(
                    replacement=False,
                    choice=self.execution is None,
                    execution=self.execution is not None,
                )
            )
            or self.release != release
            or release == "0" * 40
            or packet.frozen is None
            or self.ticket in packet.budget.samples
            or self.ticket in {item.ticket for item in markers(packet)}
        ):
            raise PermissionError("Unbound independent panel.")
        for lane, selected in zip(self.lanes, packet.order.selections, strict=True):
            require_utc(lane.retain_until)
            require_utc(lane.closed)
            if (
                lane.revoked
                or lane.closed > packet.order.opens
                or lane.retain_until <= packet.order.closes
                or lane.authority != selected.evidence_rights
            ):
                raise PermissionError("Different R2 use or retention.")
            for receipt in lane.evidence:
                receipt.check(packet.order.closes)
        if self.predecessor is not None:
            # Historical execution rights may have ended. Check their identity
            # and revocation before any body read. The current grant covers reuse.
            seen = {"0" * 64}
            for old, new in zip(self.predecessor, self.lanes, strict=True):
                require_utc(old.closed)
                require_utc(old.retain_until)
                if (
                    old.revoked
                    or old.retain_until <= old.closed
                    or old.authority == new.authority
                    or (old.case, old.signature, old.head, old.closed)
                    != (new.case, new.signature, new.head, new.closed)
                    or len(old.evidence) != len(new.evidence)
                ):
                    raise PermissionError("Different historical inventory.")
                for prior, use in zip(old.evidence, new.evidence, strict=True):
                    prior.check(old.closed)
                    if (
                        (prior.key, prior.record) != (use.key, use.record)
                        or prior.license_sha256 == use.license_sha256
                        or prior.license_sha256 in seen
                        or use.license_sha256 in seen
                    ):
                        raise PermissionError("Changed source or reused receipt.")
                    seen.update((prior.license_sha256, use.license_sha256))
        queue = Queue(
            Scope(self.owner, self.study, self.seal, self.release),
            self.trial,
            self.ticket,
            self.history,
            self.protocol,
            self.approval,
            self.deadline,
        )
        # Structural admission here. Wake and accept require the live clock.
        queue._check(packet, release, packet.order.opens)
        return queue


type Binder = Callable[
    [UUID, UUID, Callable[[], None], Callable[[], bool]], "Successor"
]


class WorkerObserver(Protocol):
    def __call__[T](self, execute: Callable[[], T], /) -> T: ...


def _direct[T](execute: Callable[[], T]) -> T:
    return execute()


@dataclass(repr=False)
class PanelRuntime:
    grant: PanelGrant
    packet: Registration
    queue: Queue
    clock: Callable[[], datetime]
    durable_launch: bool = field(default=False, kw_only=True)
    _stop: Event = field(default_factory=Event, init=False)
    _notice: Event = field(default_factory=Event, init=False)
    _attention: Event = field(default_factory=Event, init=False)
    _lock: Lock = field(default_factory=Lock, init=False)
    _started: bool = field(default=False, init=False)
    _observe: WorkerObserver = field(
        default_factory=lambda: _direct, init=False, compare=False
    )
    _held: tuple[Ticket, UUID, Lease] | None = field(default=None, init=False)

    def activate(
        self,
        pool: ThreadPoolExecutor,
        engine: Engine,
        bind: Binder,
        client: Client,
        revalidate: Callable[[UUID], None] | None,
        failure: Callable[[Exception], None],
        timing: Sink,
        checks: Callable[[str], ExitStack],
        *,
        observe: WorkerObserver = _direct,
    ) -> None:
        if self.grant.preview is not None:
            raise PermissionError("No worker on a sizing-only deployment.")

        def listen() -> None:
            # One private listener per panel. Correlate its turns independently
            # of the browser request, the task and the restored identity.
            with checks("resume"), monitor(timing, request_id=str(uuid4())):
                self._listen(engine, bind, client, revalidate, failure)

        with self._lock:
            if self._started or self._stop.is_set():
                raise PermissionError("Repeated panel activation.")
            # A restarted process can find a pending instruction immediately,
            # even before submit() returns to this thread.
            self._observe = observe
            self._started = True
            try:
                pool.submit(Context().run, listen)
            except Exception:
                self._started = False
                raise

    def close(self) -> None:
        self._stop.set()
        self._notice.set()

    def admit(
        self,
        worker: Worker,
        journal: Journal,
        *,
        checked_until: datetime | None = None,
    ) -> None:
        """Recheck the only checkpoint. An uncertain commit only signals pickup."""
        t = journal.ticket
        if (
            not self._started
            or self._stop.is_set()
            or self.durable_launch != (checked_until is not None)
            or t != worker.ticket
            or t.ticket != self.grant.ticket
            or journal.position
            or journal.steps
            or len(journal.checkpoints) != 1
            or journal.checkpoints[0].kind != "panel"
            or journal.checkpoints[0].evidence != t.binding
            or journal.checkpoints[0].head != journal.head
            or self.queue.status(worker.bridge, t.binding, journal.head) != "absent"
        ):
            raise PermissionError("Panel start requires independent reconciliation.")
        try:
            self.queue.accept(worker, journal.head, checked_until=checked_until)
        finally:
            # Keep only this lease. A resumed worker must bind a fresh bridge.
            with self._lock:
                self._held = (t, worker.agent, worker.lease)
                self._notice.set()

    def _listen(
        self,
        engine: Engine,
        bind: Binder,
        client: Client,
        revalidate: Callable[[UUID], None] | None,
        failure: Callable[[Exception], None],
    ) -> None:
        """Bound recovery of a durable start, never retry a model call."""
        from sqlalchemy.exc import DBAPIError, OperationalError
        from sqlalchemy.exc import TimeoutError as PoolTimeout

        from .experiment_bridge import LeaseElapsed, ReviewElapsed

        first: Pickup | None = None
        backoff = iter((1.0, 3.0))
        launch_stopped = False
        failures = 0

        def retry_start(error: Exception, *, wake: bool) -> bool:
            # Share one budget across both polls and launch recovery. Only
            # re-enter via a fresh durable read, never replay a command here.
            nonlocal failures
            delays = (2.0, 4.0) if wake else (1.0, 3.0)
            if launch_stopped or failures >= len(delays):
                return False
            if isinstance(error, DBAPIError):
                try:
                    state = getattr(error.orig, "sqlstate", None)
                except Exception:
                    return False
                if state is None:
                    if error.connection_invalidated is not True:
                        return False
                elif type(state) is not str or state not in ("55P03", "08003", "08006"):
                    return False
            elif not isinstance(error, (ConnectionError, TimeoutError, PoolTimeout)):
                if wake or not isinstance(error, (LeaseElapsed, ReviewElapsed)):
                    return False
            delay = delays[failures]
            if delay >= (self.grant.deadline - self.clock()).total_seconds():
                return False
            failures += 1
            self._notice.wait(delay)
            return True

        def pause() -> bool:
            delay = next(backoff, None)
            if delay is None:
                self._attention.set()
                failure(RuntimeError("Panel pickup requires reconciliation."))
                return False
            self._notice.wait(delay)
            return True

        while not self._stop.is_set():
            self._notice.clear()
            now = self.clock()
            if now >= (self.grant.deadline if first is None else first.start.until):
                return
            if now < self.packet.order.opens:
                self._notice.wait((self.packet.order.opens - now).total_seconds())
                continue
            try:
                item = self.queue.wake(
                    engine, self.packet, self.grant.release, self.clock
                )
            except Exception as error:
                failure(error)
                if first is not None:
                    if isinstance(error, PermissionError):
                        self._attention.set()
                        return
                    if not pause():
                        return
                elif not retry_start(error, wake=True):
                    self._attention.set()
                    return
                continue
            if item is None:
                if first is not None or launch_stopped:
                    self._attention.set()
                    return
                if self.durable_launch:
                    from .experiment_panel_launch import pickup

                    try:
                        if pickup(self, engine, bind, revalidate):
                            continue
                    except Exception as error:
                        failure(error)
                        # Even a failed launch may have committed. Keep the final
                        # independent acceptance read, never repeat a refusal.
                        if not retry_start(error, wake=False):
                            launch_stopped = True
                        continue
                # Only a successful idle poll of every applicable queue resets
                # startup retries. No work visible does not establish its absence.
                failures = 0
                self._notice.wait(30.0)
                continue
            if first is not None and (
                item.start != first.start
                or item.start.proof.admission_deadline
                != first.start.proof.admission_deadline
                or item.binding != first.binding
                or item.ticket_deadline != first.ticket_deadline
            ):
                self._attention.set()
                failure(PermissionError("Different durable panel acceptance."))
                return
            with self._lock:
                held = self._held if first is None else None
                if held is not None and (
                    held[0].binding != item.binding
                    or held[2].until != item.occupied_until
                    or self.clock() >= held[2].until
                ):
                    held = None
                self._held = None
            delay = min(item.occupied_until, item.start.until) - self.clock()
            if held is None and delay.total_seconds() > 0:
                # Pin acceptance before waiting out another worker's lease.
                first = first or item
                self._notice.wait(delay.total_seconds())
                continue
            if self._stop.is_set():
                return
            reconnect = first is not None
            first = first or item
            try:
                result = self._observe(
                    lambda: self._run(
                        engine,
                        item,
                        bind,
                        client,
                        revalidate,
                        held,
                        reconnect=reconnect,
                    )
                )
            except (ConnectionError, TimeoutError, OperationalError) as error:
                failure(error)
            except Exception as error:
                self._attention.set()
                failure(error)
                return
            else:
                if result is not None and result.status == "complete":
                    return
                if result is None or result.status != "reconcile":
                    self._attention.set()
                    return
                finding = result.finding
                if finding is not None and (
                    finding.closed
                    or finding.stage not in ("reserved", "answered", "skipped")
                ):
                    self._attention.set()
                    return
            # Discard any local lease, then wait out the current database fence.
            # A missing finding authorizes only a new, independent status read.
            if not pause():
                return

    def _run(
        self,
        engine: Engine,
        item: Pickup,
        bind: Binder,
        client: Client,
        revalidate: Callable[[UUID], None] | None,
        held: tuple[Ticket, UUID, Lease] | None,
        *,
        reconnect: bool = False,
    ) -> Result | None:
        from .experiment_bridge import Worker

        start = item.start
        trace.limit(start.until)
        proof = replace(start.proof, idle_deadline=start.until)

        def authorize() -> None:
            live = current_authorization()
            if (
                live is None
                or live != proof
                or live.admission_deadline != start.until
                or start.release != self.grant.release
            ):
                raise PermissionError("Different panel session.")
            start.require(self.clock())

        with authorization_scope(proof):
            authorize()
            if item.verification_required:
                if revalidate is None:
                    raise PermissionError("Panel revalidation unavailable.")
                with (
                    execution_budget((start.until - self.clock()).total_seconds()),
                    protected_session(
                        proof.owner, proof.session, proof.credential_digest
                    ),
                ):
                    revalidate(proof.owner)
                if current_authorization() is not proof:
                    raise PermissionError("Replaced panel proof.")
                authorize()
                self.queue.active(engine, self.packet, start.release, self.clock, item)
            lane = bind(proof.owner, proof.session, authorize, self._stop.is_set)
            authorize()
            if lane.study.panel != self.grant or self._stop.is_set():
                raise PermissionError("Different panel authority.")
            if reconnect:
                # Even a missing worker result might hide an issued contact.
                # Only accepted, unoccupied work reaches Queue.run, which
                # rechecks acceptance and independently replays the journal
                # before a new claim. The database still fences concurrent pickup.
                if held is not None or self.clock() < item.occupied_until:
                    raise PermissionError("Occupied panel recovery.")
                state = self.queue.status(
                    lane.study.bridge, item.binding, start.checkpoint
                )
                authorize()
                if state != "accepted" or self._stop.is_set():
                    return None
        # Recreate only the matching lease, never the request's authorization.
        previous = Worker(lane.study.bridge, *held) if held is not None else None
        if self.grant.renewed:
            from .experiment_panel_channel import audited_client

            client = audited_client(
                client, lane.study.bridge, self.grant, item, stopped=self._stop.is_set
            )
        return self.queue.run(
            engine,
            lane,
            client,
            previous=previous,
            revalidate=revalidate,
        )

    def pending(self, bridge: Bridge, binding: str) -> str:
        """An instruction can exist even if the checkpoint has not committed."""
        if not self.durable_launch:
            raise PermissionError("No startup reader.")
        q = self.queue
        q._session(bridge)
        with trace.step("query"):
            value = bridge.apply(
                "panel_pending", q.ticket, binding, q.history, q.deadline
            )
        if type(value) is not str or value not in (
            "absent",
            "inactive",
            "recovering",
            "reconcile",
            "accepted",
        ):
            raise PermissionError("Unconfirmed startup.")
        # The checkpoint or acceptance raced our earlier receipt read. A
        # subsequent read must independently verify the accepted checkpoint.
        return "recovering" if value == "accepted" else value

    def progress(
        self, bridge: Bridge, *, locate: bool = False
    ) -> dict[str, object] | None:
        """No study bodies, votes or browser-provided checkpoint identifiers."""
        with trace.step("binding"):
            scope = self.queue.scope
            if bridge.approval.scope != scope or bridge.registration != self.packet:
                raise PermissionError("Foreign panel reader.")
        trace.limit(self.queue.deadline)
        checking = (
            locate and self.durable_launch and (self.grant.inline or self.grant.blocks)
        )
        with trace.step("authorization"):
            bridge.current()
            if checking:
                self.queue._session(bridge)
        with trace.step("transaction"), bridge.factory(scope.owner) as tx:
            with trace.step("query"):
                registered = True
                if checking:
                    receipt = self.grant.receipt
                    if receipt is None or self.grant.preview is not None:
                        raise PermissionError("Inactive panel reader.")
                    registered = tx.evaluation.panel_registered(
                        scope,
                        trial=self.queue.trial,
                        order=self.packet.scope,
                        approval=self.queue.approval,
                        deadline=self.queue.deadline,
                        ticket=self.queue.ticket,
                        history=self.queue.history,
                        opens=self.packet.order.opens,
                        preview=receipt.preview_seal,
                        projection=self.grant.projection,
                        ledger=self.grant.ledger,
                        protocol=self.queue.protocol,
                        budget=self.packet.budget.model_dump_json(),
                    )
                rows = tx.evaluation.receipts(scope) if registered else ()
        with trace.step("authorization"):
            bridge.current()
            if checking:
                self.queue._session(bridge)
        if not registered:
            return None
        if checking and not rows:
            raise ValueError("Missing registered panel receipt.")
        with trace.step("parse"):
            return self._progress(bridge, rows, locate)

    def _progress(
        self, bridge: Bridge, rows: tuple[ReceiptFrame, ...], locate: bool
    ) -> dict[str, object] | None:
        scope = self.queue.scope
        lane = [(tag, i, meta) for tag, n, i, meta, _ in rows if n == 0]
        if not lane:
            if not locate and len(rows) == 1:
                tag, n, index, info, checksum = rows[0]
                if (
                    (tag, n, index) != ("packet", -1, 0)
                    or info.get("seal") != scope.seal
                    or checksum != scope.seal
                    or info.get("scope") != self.packet.scope
                    or type(index) is not int
                    or any(
                        type(info.get(k)) is not int or info[k] != 0
                        for k in ("tickets", "positions", "contacts")
                    )
                ):
                    raise PermissionError("Unconfirmed panel registration.")
                # Only this authenticated, empty registration has the
                # panel-registration-v2 cursor. Keep its read-only wire shape.
                pointer, _ = markers(self.packet)
                return dict(
                    status="blocked",
                    lane=1,
                    ticket=str(pointer.ticket),
                    head=pointer.binding,
                    contacts=0,
                    cursor=canonical_sha256(["panel-registration-v2", scope.seal]),
                )
            return None
        (header,) = (meta for tag, i, meta in lane if tag == "ticket" and i == 0)
        ticket = header["ticket"]
        key = str(self.queue.ticket)
        if not isinstance(ticket, dict) or ticket.get("ticket") != key:
            with trace.step("binding"):
                raise PermissionError("Different panel ticket.")
        first = [meta for tag, i, meta in lane if tag == "entry" and i == 1]
        binding = ticket["binding"]
        if not isinstance(binding, str):
            raise PermissionError("Unbound panel ticket.")
        status: str
        if first:
            (entry,) = first
            head = entry["head"]
            if (
                entry["kind"] != "panel"
                or entry["ticket"] != key
                or entry["evidence"] != binding
                or not isinstance(head, str)
            ):
                with trace.step("binding"):
                    raise PermissionError("Different panel checkpoint.")
            status = self.queue.status(bridge, binding, head)
        elif self.durable_launch:
            head = binding
            status = "absent"
        else:
            return None
        if self.durable_launch and status == "absent":
            status = self.pending(bridge, binding)
        if status in ("accepted", "recovering") and self._attention.is_set():
            # This listener stopped without confirming completion. Admission
            # remains durable and can never invite another client submission.
            status = "reconcile"
        if locate:
            return {"lane": 0} if status != "absent" else None
        if status in ("absent", "sealed"):
            # Require full verified reconstruction before a fresh action or completion.
            return None
        return dict(
            status="blocked",
            panel=status,
            lane=0,
            ticket=key,
            head=head,
            contacts=sum(tag == "contact" for tag, _, _ in lane),
            cursor=canonical_sha256(["panel-read-v2", scope.seal, key, head, status]),
        )
