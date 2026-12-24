"""Process loss in an offline SC153 four-page comparison.

Use a separate fresh Linux fixture for each boundary. Prepare before opening
observation threads. Only a one-byte trigger crosses from parent to child.
The parent recovers from committed database state, never from a result queue.
"""

from __future__ import annotations

import asyncio
import multiprocessing
import os
import re
import socket
import sys
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from hashlib import sha256
from multiprocessing.process import BaseProcess
from pathlib import Path
from time import sleep
from types import SimpleNamespace
from typing import Any, Literal, Never, cast
from unittest.mock import patch
from uuid import UUID

from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.api.bff_study_collection import Recovery, wake
from game_market_intel.api.bff_study_config import Deployment
from game_market_intel.api.bff_study_host import (
    _CHECKS,
    Continuation,
    Host,
    _study_checks,
)
from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    protected_session,
)
from game_market_intel.research_reports.joint_contract import Stream
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    LOOKUP_LEASE_SECONDS,
)
from game_market_intel.services.experiment_bridge import Bridge, Worker
from game_market_intel.services.experiment_confirmation import Confirmations
from game_market_intel.services.experiment_control import Command
from game_market_intel.services.experiment_deployment import CitedPlan, Study
from game_market_intel.services.experiment_fresh_run import Run
from game_market_intel.services.experiment_reference_gate import resumable
from game_market_intel.services.experiment_statement import independent
from game_market_intel.services.experiment_successor import Position, Prior, Successor
from game_market_intel.services.experiment_supervisor import Client
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.storage.postgresql import (
    citation_recovery_catalog,
    comparison_resume_catalog,
)
from game_market_intel.storage.postgresql.evaluation_store import Method
from tools.experiment_reference_claim import _identity
from tools.experiment_source_probe import SourceProbe
from tools.experiment_source_timing import SourceInvitation
from tools.verification import offline_isolation as isolation

type Context = Callable[[], AbstractContextManager[object]]
type Start = Callable[[Bridge, Ticket, Worker | None, str | None], Run]
type Boundary = Literal["accepted", "renewed", "unknown", "saved", "restart"]
_EXIT = {"accepted": 81, "unknown": 82, "saved": 83, "renewed": 84, "restart": 0}
_PENDING = ("accepted", "renewed")


def _isolate(run: Run) -> str:
    b = run.worker.bridge
    factory = b.factory
    db = getattr(factory, "dbname", None)
    if (
        type(factory).__name__ != "_Isolated"
        or type(factory).__module__ != "experiment_observer_driver"
        or not isinstance(db, str)
        or not re.fullmatch("gmi_g16w_[0-9a-f]{12}", db)
        or not b.policy.synthetic
        or not run.resources.synthetic
        or run.resources.transport_factory is None
        or b.registration.comparison is None
        or run.worker.ticket.lane != 2
        or b.registration.effective_path(2) != (54, 55, 56, 57)
        or len(run.sources.journal.checkpoints) != 1
        or run.sources.journal.steps
        or run.sources.journal.position != 2
    ):
        raise PermissionError("SC153 synthetic comparison fixture required.")
    if socket.getaddrinfo is not isolation._raise_network_violation:
        raise PermissionError("Missing process isolation.")
    isolation.attest_offline_cli_guards()
    run.check()
    return db


def _cursor(run: Run) -> str:
    w = run.worker
    return canonical_sha256(
        [
            "comparison-v1",
            w.bridge.registration.seal,
            str(w.ticket.ticket),
            w.lease.head,
        ]
    )


def acceptance(run: Run) -> str:
    """Commit once via the application adapter before entering the scheduler."""
    _isolate(run)
    w, cursor = run.worker, _cursor(run)
    b, key = w.bridge, w.ticket.ticket
    if (
        b.apply("comparison_progress", None, None) != "absent"
        or b.apply("comparison_progress", key, cursor) != "ready"
        or b.apply("comparison_accept", *w.args(w.lease.head), cursor) is not True
        or b.apply("comparison_progress", key, cursor) != "running"
        or b.apply("comparison_progress", None, None) != "running"
    ):
        raise PermissionError("Comparison acceptance not confirmed.")
    return cursor


class _Replace(BaseException):
    """Unwind the old instance without submitting a proposal."""


def _service(
    run: Run,
    engines: tuple[Engine, ...],
    wires: list[Stream],
    boundary: Boundary,
    trigger: tuple[int, int],
) -> None:
    original = Bridge.apply

    def inject(b: Bridge, method: Method, *args: object, **kw: Any) -> object:
        if boundary == "unknown" and method == "source_result":
            if wires != ["steam_reviews"] or args[3] != 200 or args[5] is not True:
                raise ValueError("No completed mock transport.")
            os._exit(_EXIT[boundary])
        actual = original(b, method, *args, **kw)
        if boundary == "renewed" and method == "renew":
            w = run.worker
            if wires or args[:4] != (*w.target, w.agent, w.lease.fence):
                raise ValueError("Unexpected pre-turn renewal.")
            os._exit(_EXIT[boundary])
        if method == "source_save":
            if wires != ["steam_reviews"] * 4 or args[6] != 54:
                raise ValueError("Wrong synthetic turn.")
            if boundary == "saved":
                os._exit(_EXIT[boundary])
            if boundary == "restart":
                raise _Replace
        return actual

    try:
        for engine in engines:
            engine.dispose(close=False)
        os.close(trigger[1])
        if os.read(trigger[0], 1) != b"1":
            raise ValueError("Missing launch.")
        os.close(trigger[0])
        # Never submit to the first phase's executor inherited across fork.
        with _study_checks("advance"):
            acceptance(run)
            if boundary == "accepted":
                os._exit(_EXIT[boundary])
            with patch.object(Bridge, "apply", inject):
                asyncio.run(run.step(collect_only=True))
    except _Replace:
        for engine in engines:
            engine.dispose()
        return
    except BaseException as exc:
        # Only the class and code location, never the original exception.
        tb = exc.__traceback__
        while tb is not None:
            frame = tb.tb_frame.f_code
            location = Path(frame.co_filename).name
            if re.fullmatch(r"[a-z_]+\.py", location):
                print("FAIL child location", location, tb.tb_lineno, flush=True)
            tb = tb.tb_next
        if re.fullmatch("[A-Za-z]{1,60}", type(exc).__name__):
            print("FAIL child type", type(exc).__name__, flush=True)
        os._exit(90)
    os._exit(91)


# One metadata-only observation. Distinguish an issued request with no result
# from a zero-cost completed request and a separately sealed local projection.
_AUDIT = text("""
SELECT a.resume_epoch,l.fence,l.until_at-clock_timestamp(),
  ARRAY(SELECT c.slot FROM gmi.evaluation_source_calls c
        WHERE c.sample=:sample ORDER BY c.slot),
  (SELECT count(*) FROM gmi.evaluation_source_calls c
   JOIN gmi.evaluation_source_results x USING(permit)
   WHERE c.sample=:sample AND x.complete AND x.status=200
     AND x.cost_nano=0 AND x.observed>=c.issued),
  (SELECT count(*) FROM gmi.evaluation_projections d
   WHERE d.ticket=a.ticket OR d.sample=:sample
   HAVING count(*)=0 OR bool_and(d.ticket=a.ticket AND d.sample=:sample
     AND d.prior=a.head AND d.slot=54 AND d.checksum=sha256(d.content))),
  EXISTS(SELECT FROM gmi.evaluation_source_proposals z
         WHERE z.ticket=a.ticket AND z.prior=a.head AND z.kind='strategy'),
  EXISTS(SELECT FROM gmi.evaluation_source_endorsements y WHERE y.prior=a.head),
  (SELECT count(*) FROM gmi.evaluation_entries e
   WHERE e.ticket=a.ticket AND e.kind='strategy' AND e.prior=a.head),
  (SELECT count(*) FROM gmi.evaluation_positions v WHERE v.ticket=a.ticket),
  (SELECT count(*) FROM gmi.evaluation_source_results r
   JOIN gmi.evaluation_source_calls c USING(permit) WHERE c.sample=:sample),
  a.session_deadline,a.auth_until,a.ready_at,a.trigger_before,a.picked_at
FROM gmi.evaluation_comparison_tasks a
JOIN gmi.evaluation_leases l USING(ticket)
WHERE a.ticket=:ticket AND a.head=:head AND a.request_hash=:cursor
  AND a.worker=:worker AND a.generation=:generation
  AND (a.resume_epoch IS NULL AND l.fence=:before
         AND (l.worker=a.worker)=(l.fence=a.generation)
       OR a.resume_epoch=:before+1 AND l.fence=a.resume_epoch+:renewals)
  AND (NOT :untouched OR (
       NOT EXISTS (SELECT FROM gmi.source_turns WHERE operation_id=a.ticket)
       AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan WHERE sample=:sample)))
  AND current_database()=:db AND inet_server_addr()=inet '127.0.0.1'
  AND gmi.security_contract_version()=:contract
  AND current_setting('transaction_read_only')='on'
""")


def observe_pending(b: Bridge) -> None:
    """Check the independent invitation while the synthetic Worker is busy.

    No authenticated transition takes place here. The Worker still checks
    its own session and locks before each transition. A concurrent second
    business guard in the poller would contend for the same account.
    """
    if not b.policy.synthetic or b.repair is not None or b.permit is None:
        raise PermissionError("Missing comparison observation scope.")
    b.permit()
    b.approval.check(b.registration, b.clock(), b.release())
    b.policy.check_execution()


@dataclass(repr=False)
class Handoff:
    owner: Engine
    db: str
    original: Run
    start: Start
    operator: Engine
    host: Host | None = field(default=None, init=False)
    adopted: Run | None = field(default=None, init=False)
    runtime: Engine
    wires: list[Stream]
    boundary: Boundary
    invitation: SourceInvitation | None = field(default=None, init=False)
    trigger_before: datetime | None = field(default=None, init=False)
    process: BaseProcess
    trigger: int
    contacts: int = field(default=0, init=False)
    _pending: bool = field(default=False, init=False)
    _launched: bool = field(default=False, init=False)
    _recovered: bool = field(default=False, init=False)

    def _progress(self) -> str:
        w = self.original.worker
        state = w.bridge.apply(
            "comparison_progress", w.ticket.ticket, _cursor(self.original)
        )
        if not isinstance(state, str):
            raise PermissionError("No independent comparison status.")
        return state

    def _audit(
        self, *, sealed: bool = False, restored: Recovery | None = None
    ) -> tuple[int, float]:
        w = self.original.worker
        link = w.bridge.registration.continuation
        contract = (
            citation_recovery_catalog.CONTRACT
            if link and link.lookup_retry and link.lookup_retry.citation_retry
            else comparison_resume_catalog.CONTRACT
        )
        with self.owner.connect() as c:
            c.exec_driver_sql("SET TRANSACTION READ ONLY")
            row = c.execute(
                _AUDIT,
                dict(
                    sample=w.bridge.registration.targets[1].sample,
                    ticket=w.ticket.ticket,
                    head=w.lease.head,
                    cursor=_cursor(self.original),
                    worker=w.agent,
                    generation=w.lease.fence,
                    before=w.lease.fence + int(self.boundary != "accepted"),
                    renewals=int(
                        self.boundary in _PENDING
                        or (sealed and self.boundary == "restart")
                    ),
                    untouched=self.contacts == 0,
                    db=self.db,
                    contract=contract,
                ),
            ).one()
        epoch, fence, remaining, slots, ok, docs = row[:6]
        offer, vote, marks, paid, replies = row[6:11]
        absolute, until, ready, trigger, picked = row[11:]
        stop = min(self.trigger_before, until) if self.trigger_before else None
        if (
            (ready is None) != (stop is None)
            or trigger != stop
            or (picked is not None) != (self._recovered or restored is not None)
            or (picked is not None and not ready <= picked < trigger)
            or restored is not None
            and (
                restored.proof.deadline != absolute
                or restored.proof.idle_deadline != until
                or restored.trigger_before != trigger
            )
        ):
            raise PermissionError("Independent comparison pickup differs.")
        complete = self.contacts == 4
        if (
            slots != list(range(54, 54 + self.contacts))
            or replies != ok
            or ok != (4 if complete else 0)
            or docs != int(complete)
            or offer is not self._recovered
            or vote is not sealed
            or marks != int(sealed)
            or paid
            or (epoch is not None) != self._recovered
            or (epoch is not None and fence < epoch)
        ):
            raise PermissionError("Independent comparison inventory differs.")
        return int(fence), float(remaining.total_seconds())

    def _stop(self) -> None:
        if self.trigger < 0:
            raise PermissionError("Repeated trigger.")
        os.write(self.trigger, b"1")
        os.close(self.trigger)
        self.trigger = -1
        self.process.join(timeout=90)
        if self.process.exitcode != _EXIT[self.boundary]:
            raise RuntimeError("Worker did not exit at the declared boundary.")
        if self.boundary not in _PENDING:
            self.contacts = 1 if self.boundary == "unknown" else 4

    def _deny(self, *, ordinary: Recovery | None = None) -> None:
        w = self.original.worker
        try:
            if ordinary is None:
                w.bridge.claim(w.ticket, w.lease.head, resume=_cursor(self.original))
            else:
                w.bridge.claim(w.ticket, w.lease.head)
        except DBAPIError as exc:
            code = getattr(exc.orig, "sqlstate", None)
            if ordinary is None:
                if code != "P0002":
                    raise
            else:
                # A stale session or still-live lease is not evidence that
                # a direct claim was refused by the accepted-task guard.
                diag = getattr(exc.orig, "diag", None)
                if (
                    code != "P0001"
                    or getattr(diag, "message_primary", None)
                    != "Comparison requires guarded pickup"
                ):
                    raise
            _, seconds = self._audit(restored=ordinary)
            if ordinary is not None and seconds > 0:
                raise PermissionError("Unexpected replacement lease.")
        else:
            raise PermissionError("Unexpected recovery claim.")

    def expire_pending(self) -> None:
        """Only before a fresh independent observer. No old signal is reused."""
        if self.boundary not in _PENDING or self._pending:
            raise PermissionError("Wrong pending fixture.")
        self._stop()
        _, seconds = self._audit()
        if self._progress() != "running" or not 0 < seconds <= LOOKUP_LEASE_SECONDS:
            raise PermissionError("No active pre-dispatch lease.")
        self._no_proof()
        self._deny()
        sleep(seconds)
        _, remaining = self._audit()
        if remaining > 0 or self._wake() is not True:
            raise PermissionError("Expected natural expiry without pickup.")
        self._pending = True

    def observer_current(self) -> None:
        """Check the independent invitation without refreshing a lost client."""
        b = self.original.worker.bridge
        if not self._pending:
            b.current()
            return
        observe_pending(b)

    def _wake(self) -> Recovery | bool | None:
        packet = self.original.worker.bridge.registration
        # No original request, cookie or session proof on the new service.
        with authorization_scope():
            return wake(
                self.runtime,
                packet.order.owner,
                packet.order.rules.study,
                packet.seal,
                packet.deployment,
            )

    def _no_proof(self) -> None:
        status = self._wake()
        if status is not None and status is not True:
            raise PermissionError("Unexpected comparison recovery authority.")

    def observe(self, invite: SourceInvitation, probe: SourceProbe) -> None:
        """Called by the independent observer, before starting the service."""
        if (
            self.invitation is not None
            or threading.current_thread() is not threading.main_thread()
            or not invite.claimed
            or invite.finished.is_set()
            or invite.scope != probe.scope
            or (self.boundary in _PENDING) != self._pending
        ):
            raise PermissionError("Wrong comparison observation.")
        invite.check()
        if not self._pending:
            self._stop()
        _, seconds = self._audit()
        self._no_proof()
        if self.boundary != "unknown":
            if self.wires or (self._pending and seconds > 0):
                raise PermissionError("No intact recovery point.")
            if not self._pending:
                if self._progress() != "observing":
                    raise PermissionError("Missing independent observation.")
                self._deny()
            self._ready(invite, probe)
            # For the expired lease use the independent metadata readback.
            # Polling with the old session would refresh the security check.
            self._audit()
            if not self._pending and self._progress() != "observing":
                raise PermissionError("Readiness alone granted recovery.")
        self.invitation = invite

    def _ready(self, invite: SourceInvitation, probe: SourceProbe) -> None:
        w = self.original.worker
        with self.operator.begin() as op:
            op.exec_driver_sql(
                "SET TRANSACTION ISOLATION LEVEL READ COMMITTED, READ WRITE"
            )
            op.exec_driver_sql("SET LOCAL TIME ZONE 'UTC'")
            actor = op.execute(
                text("""
                SELECT encode(sha256(convert_to(session_user::text,'UTF8')),'hex')
                WHERE current_database()=:db AND inet_server_addr()=inet '127.0.0.1'
                  AND pg_has_role(session_user,'gmi_operator_runtime','USAGE')
                  AND NOT has_table_privilege(session_user,'gmi.evaluation_drafts',
                                              'SELECT')
                """),
                {"db": self.db},
            ).scalar_one()
            _, now = _identity(op, reader=False, actor=actor)
            stop = probe.signal_pickup(
                op,
                invite,
                accepted_generation=w.lease.fence,
                checked_until=now + timedelta(seconds=10),
            )
            if self.boundary == "restart" and self._wake() is not True:
                raise PermissionError("Uncommitted readiness was visible.")
        self.trigger_before = stop

    def _race(self, restored: Recovery) -> Run:
        barrier = threading.Barrier(2, timeout=10)
        t = self.original.worker.ticket

        def compete() -> Run | None:
            with authorization_scope(restored.proof), _study_checks("advance"):
                barrier.wait()
                try:
                    run = self.start(
                        self.original.worker.bridge, t, None, restored.cursor
                    )
                    if current_authorization() is not restored.proof:
                        raise PermissionError("Changed claimant authorization.")
                    return run
                except DBAPIError as exc:
                    if getattr(exc.orig, "sqlstate", None) != "P0002":
                        raise
                    return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks = [pool.submit(compete) for _ in range(2)]
            winners = [v for job in tasks if (v := job.result()) is not None]
        if len(winners) != 1:
            raise PermissionError("Expected exactly one recovery claimant.")
        return winners[0]

    def _confirm(self, restored: Recovery | bool | None, previous: object) -> Recovery:
        w = self.original.worker
        if (
            not isinstance(restored, Recovery)
            or restored.ticket != w.ticket.ticket
            or restored.cursor != _cursor(self.original)
            or restored.proof is previous
            or restored.proof != previous
            or restored.proof.idle_deadline is None
            or restored.proof.admission_deadline > w.ticket.deadline
            or self.trigger_before is None
            or restored.trigger_before > self.trigger_before
        ):
            raise PermissionError("Unconfirmed queue identity.")
        self._no_proof()
        self._audit(restored=restored)
        return restored

    def launch(self) -> Run | None:
        """Trigger only on the authorized observation signal, including recovery."""
        invite = self.invitation
        if self._launched or invite is None or invite.finished.is_set():
            raise PermissionError("Invalid recovery launch.")
        self._launched = True
        before, _ = self._audit()
        if self.boundary == "unknown":
            if self._progress() not in ("running", "unknown"):
                raise PermissionError("Unexpected unresolved status.")
            self._no_proof()
            self._deny()
            return None

        if self.boundary == "restart":
            return self._restart(before)
        w = self.original.worker
        restored = self._confirm(self._wake(), current_authorization())
        # The surrounding fixture still represents the original request.
        # Neither its proof nor its check executor can supply a recovery.
        proof = restored.proof

        def current() -> None:
            if (
                current_authorization() is not proof
                or invite.finished.is_set()
                or w.bridge.clock() >= restored.trigger_before
            ):
                raise PermissionError("No active recovery trigger.")

        with authorization_scope(proof), _study_checks("advance"):
            current()
            if restored.verification_required:
                with protected_session(
                    proof.owner, proof.session, proof.credential_digest
                ):
                    w.bridge.authorize()
                current()
            if self._progress() != "resumable":
                raise PermissionError("No verified recovery position.")
            if self._pending:
                current()
                self._deny(ordinary=restored)
                print(
                    "expired lease, ordinary claim denied, revalidation required:",
                    restored.verification_required,
                    flush=True,
                )
            current()
            return self._continue(restored, before)

    def _continue(self, restored: Recovery, before: int) -> Run:
        run = self._race(restored)
        w = run.worker
        _isolate(run)
        if (
            w.ticket != self.original.worker.ticket
            or w.agent == self.original.worker.agent
            or w.lease.fence != before + 1
            or _cursor(run) != _cursor(self.original)
            or self._progress() != "running"
            or asyncio.run(run.step(collect_only=True)) != "wait"
        ):
            raise PermissionError("Unconfirmed comparison recovery.")
        if self._pending:
            self.contacts = 4
        if self.wires != (["steam_reviews"] * 4 if self._pending else []):
            raise PermissionError("Unexpected dispatch after replacement.")
        self._recovered = True
        self._audit()
        if self._progress() != "proposed":
            raise PermissionError("Missing independent proposal.")
        return run

    def _restart(self, before: int) -> Run:
        """Cold Host startup. The former process left only a saved projection."""
        w = self.original.worker
        host = self.host = _replacement(self, before)

        def revalidate(owner: UUID) -> None:
            if owner != w.bridge.registration.order.owner:
                raise PermissionError("Wrong rehearsal account.")
            w.bridge.authorize()

        host.activate(self.runtime, revalidate)
        # Single executor. First join the listener, then the work it enqueued.
        # Both jobs absorb failures, so require the durable independent proof.
        for _ in range(2):
            host._comparisons.submit(lambda: None).result(timeout=20)
        run = self.adopted
        if (
            run is None
            or host.control.collecting()
            or self.wires
            or self._progress() != "proposed"
        ):
            raise PermissionError("Comparison host did not resume.")
        self._recovered = True
        self._audit()
        return run

    def seal(self, proposal: Run) -> Run:
        """Only after independent approval. Control must retain then renew."""
        host, proof = self.host, current_authorization()
        if (
            host is None
            or proof is None
            or proposal is not self.adopted
            or not self._recovered
            or self.boundary != "restart"
        ):
            raise PermissionError("Unexpected comparison completion.")
        w = self.original.worker
        b = w.bridge
        seal = b.registration.seal
        expected = canonical_sha256(["comparison-seal-v1", _cursor(self.original)])
        view = host.handle(
            Command(experiment="controlled-pair-v1", action="read", registration=seal),
            proof.owner,
            proof.session,
            b.current,
            lambda: False,
        )
        if view.get("collection") != "approved" or view.get("cursor") != expected:
            raise PermissionError("No independent comparison approval.")
        result = host.handle(
            Command(
                experiment="controlled-pair-v1",
                action="advance",
                registration=seal,
                ticket=w.ticket.ticket,
                expected=expected,
            ),
            proof.owner,
            proof.session,
            b.current,
            lambda: False,
        )
        renewed = self.adopted
        if (
            result != {"status": "recorded"}
            or renewed is None
            or renewed is proposal
            or renewed.worker.lease.fence != proposal.worker.lease.fence + 1
            or renewed.worker.agent == proposal.worker.agent
            or renewed.worker.lease.permit == proposal.worker.lease.permit
            or replace(renewed.worker.bridge, authorize=b.authorize) != b
            or self.wires
        ):
            raise PermissionError("Host failed to renew and seal.")
        # The following draft belongs to the authenticated lab driver.
        b.current()
        return replace(renewed, worker=replace(renewed.worker, bridge=b))

    def verify_seal(self) -> None:
        """Compare the actual Worker checkpoint against the independent books."""
        if not self._recovered or self._progress() != "sealed":
            raise PermissionError("No completed recovery.")
        self._audit(sealed=True)


def _replacement(h: Handoff, before: int) -> Host:
    """Adapt only the synthetic deployment and its prior-lane fixture.

    Live Host.bind and Successor intentionally reject synthetic transports.
    Supply only the fields used by the comparison adapter and its view.
    The control, session, database authority and Worker remain real.
    """
    original = h.original
    s, w = original.sources, original.worker
    b = w.bridge
    reg = b.registration
    previous = current_authorization()
    if (
        h.boundary != "restart"
        or h.host is not None
        or previous is None
        or h.contacts != 4
        or _isolate(original) != h.db
        or b.repair is not None
        or not s.plan.history.synthetic
    ):
        raise PermissionError("Expected synthetic replacement.")
    recipe = s.plan.model_dump_json().encode()
    config = Deployment(sha256(recipe).hexdigest(), recipe, reg.pack(), reg.deployment)

    class Lane(Successor):
        def position(self) -> Position:
            bridge = self.study.bridge
            bridge.current()
            gate = bridge.reference_gate
            if gate is None or self.plan != s.plan:
                raise PermissionError("Unbound comparison plan.")
            Confirmations(bridge).active(reg.seal, w.ticket)
            snap = bridge.snapshot()
            ledger = independent(bridge, snap)
            evidence = gate.auditor.read()
            journal = gate._books(snap, ledger, evidence, bridge.clock())
            trace = bridge.source_trace(w.ticket, None)
            if (
                journal != s.journal
                or evidence.sources != self.review
                or evidence.observed != gate.expected
                or len(trace.receipts) != 4
                or not resumable(snap, journal, trace)
            ):
                raise PermissionError("Not the saved comparison.")
            prior = SimpleNamespace(
                head=s.previous[0], report=s.earlier[0], decision=gate.expected.key
            )
            return Position(snap, cast(Prior, prior), journal, trace, gate)

        def claim(
            self,
            state: Position,
            current: Worker | None,
            resources: JointCollectorResources,
            client: Client,
            *,
            resume: str | None = None,
        ) -> Run:
            prior = h.adopted
            if resources is not original.resources or h.wires:
                raise PermissionError("Wrong synthetic transport.")
            if prior is None:
                if current is not None or resume != _cursor(original):
                    raise PermissionError("Wrong cold claim.")
            elif (
                current is None
                or resume is not None
                or not h._recovered
                or current.agent != prior.worker.agent
                or current.lease != prior.worker.lease
                or current.lease.fence != before + 1
            ):
                raise PermissionError("No verified handoff for sealing.")
            run = h.start(self.study.bridge, w.ticket, current, resume)
            if (
                _isolate(run) != h.db
                or run.snapshot != state.snapshot
                or run.sources.journal != state.journal
                or run.worker.ticket != w.ticket
                or run.worker.agent == w.agent
                or run.worker.lease.fence != before + (1 if prior is None else 2)
                or _cursor(run) != _cursor(original)
            ):
                raise PermissionError("Changed replacement lease.")
            h.adopted = run
            return run

    class Replacement(Host):
        def _recover(self, item: Recovery) -> None:
            if current_authorization() is not item.proof:
                raise PermissionError("No fresh queue proof.")
            h._confirm(item, previous)
            super()._recover(item)

        def bind(
            self,
            owner: UUID,
            session: UUID,
            authorize: Callable[[], None],
            cancelled: Callable[[], bool],
        ) -> Study:
            proof = current_authorization()
            if (
                proof is None
                or previous != proof
                or (owner, session) != (reg.order.owner, proof.session)
                or proof.owner != owner
                or self.config != config
                or self.resources is not original.resources
                or self.trial != reg.trial
            ):
                raise PermissionError("Different comparison identity.")

            def check() -> None:
                authorize()
                if (
                    cancelled()
                    or current_authorization() is not proof
                    or self.clock() >= proof.admission_deadline
                ):
                    raise PermissionError("Inactive comparison authorization.")
                if proof is not previous:
                    b.authorize()

            bridge = replace(b, authorize=check)
            bridge.current()
            return cast(Study, SimpleNamespace(bridge=bridge))

    def unavailable() -> Never:
        raise PermissionError("No model transport in comparison rehearsal.")

    def channels(study: Study) -> Lane:
        study.bridge.current()
        if study.bridge.registration != reg:
            raise PermissionError("Different comparison registration.")
        plan = cast(CitedPlan, SimpleNamespace(following=s.plan))
        return Lane(study, plan, s.plan, s.evidence.sources)

    return Replacement(
        config,
        reg.trial,
        b.factory,
        b.clock,
        original.resources,
        unavailable,
        Continuation(
            lambda packet: s.evidence.sources if packet == reg else unavailable(),
            channels,
        ),
    )


@contextmanager
def prepare(
    prepared: Run,
    *,
    owner: Engine,
    runtime: Engine,
    context: Context,
    start: Start,
    wires: list[Stream],
    crash_at: Boundary = "saved",
    extra_engines: tuple[Engine, ...] = (),
) -> Iterator[Handoff]:
    """End phase one's check pool before forking the isolated comparison."""
    if (
        sys.platform != "linux"
        or threading.current_thread() is not threading.main_thread()
    ):
        raise PermissionError("Linux fixture main thread required.")
    db = _isolate(prepared)
    engines = tuple(dict.fromkeys((owner, runtime, *extra_engines)))
    if (
        crash_at not in _EXIT
        or wires
        or not extra_engines
        or len({e.url.username for e in (owner, runtime, extra_engines[0])}) != 3
        or owner.url.username != "gmi_g16w_admin_" + db[-12:]
        or current_authorization() is None
        or any(
            e.url.drivername != "postgresql+psycopg"
            or e.url.host != "127.0.0.1"
            or e.url.port != 5432
            or e.url.database != db
            for e in engines
        )
    ):
        raise PermissionError("Expected disconnected PostgreSQL rehearsal.")
    # The first source phase has joined all of its synchronous password
    # checks, but its context can still own an idle executor thread. Drain
    # only that pool. No work is cancelled and no other thread is stopped.
    prior = _CHECKS.get()
    if prior is not None:
        prior.shutdown(wait=True)
    for engine in engines:
        engine.dispose()
    # Linux may retire the native task just after Thread.join() returns.
    for _ in range(10):
        if len(list(Path("/proc/self/task").iterdir())) == 1:
            break
        sleep(0.01)
    if (
        threading.active_count() != 1
        or len(list(Path("/proc/self/task").iterdir())) != 1
    ):
        raise PermissionError("Single-threaded Linux fixture required.")
    read, write = os.pipe()
    child = multiprocessing.get_context("fork").Process(
        target=_service, args=(prepared, engines, wires, crash_at, (read, write))
    )
    handoff = Handoff(
        owner,
        db,
        prepared,
        start,
        extra_engines[0],
        runtime,
        wires,
        crash_at,
        child,
        write,
    )
    try:
        child.start()
        os.close(read)
        read = -1
        # The independent observer may itself run an asynchronous seal.
        # Give it a fresh pool without rebinding the caller's session.
        with _study_checks("advance"):
            yield handoff
    finally:
        if handoff.host is not None:
            handoff.host.close()
        if read >= 0:
            os.close(read)
        if handoff.trigger >= 0:
            os.close(handoff.trigger)
        if child.pid is not None:
            child.join(timeout=3)
            if child.is_alive():
                child.terminate()
                child.join(timeout=5)
            if child.is_alive():
                child.kill()
                child.join(timeout=5)
            child.close()
