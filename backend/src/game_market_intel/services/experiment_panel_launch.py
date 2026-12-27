"""Authenticated blind-panel startup. An intent alone can never send a request.

The web operation commits only the explicit instruction, with its original
cursor and session deadline. A service process independently reconciles the
books and the checkpoint before the ordinary durable panel worker can run.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    checking_session,
    completing_only,
    execution_budget,
    protected_session,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)

from . import experiment_request_trace as trace
from .experiment_confirmation import Confirmations
from .experiment_control import View
from .experiment_panel_admission import _authority, verify_history
from .experiment_statement import PanelMarkAppeared, independent
from .experiment_timing import Timing, transaction

if TYPE_CHECKING:
    from sqlalchemy import Engine

    from .experiment_control import Command
    from .experiment_panel_queue import Intent
    from .experiment_panel_runtime import Binder, PanelRuntime
    from .experiment_successor import Position, Successor


def _active(runtime: PanelRuntime) -> None:
    grant = runtime.grant
    if (
        not runtime.durable_launch
        or not runtime._started
        or runtime._stop.is_set()
        or runtime._attention.is_set()
        or not grant.allocated
        or grant.preview is not None
        or grant.ticket != runtime.queue.ticket
        or grant.seal != runtime.packet.seal
    ):
        raise PermissionError("No active startup authority.")


def submit(
    runtime: PanelRuntime,
    lane: Successor,
    command: Command,
    launch_until: datetime | None = None,
) -> None:
    """Commit the exact instruction without loading the two old studies."""
    q, b = runtime.queue, lane.study.bridge
    with Timing(1).turn():
        with transaction("launch_snapshot"):
            _active(runtime)
            if (
                command.registration != runtime.grant.seal
                or b.registration != runtime.packet
            ):
                raise PermissionError("Different panel instruction.")
            _authority(lane, runtime.grant)
            proof = q._session(b)
            snap = b.snapshot()
            view = View.initial_panel(lane, snap)
            view.require(command)
            part = snap.slices[-1]
            if part.entries or part.head != part.ticket.binding:
                raise PermissionError("Panel already started.")
            # SQL rechecks the ticket, empty head and absence of new charges
            # in the locked write. Independent replay precedes claim.
        with trace.step("commit"), transaction("launch_intent"):
            _active(runtime)
            # The web authorization guard rebinds a fresh immutable proof
            # on each check. Preserve all identity pins and the earlier limit.
            latest = q._session(b)
            if latest != proof:
                raise PermissionError("Changed startup session.")
            idle = min(proof.admission_deadline, latest.admission_deadline)
            if launch_until is not None:
                idle = min(idle, launch_until)
            trace.limit(idle, q.deadline)
            if b.clock() >= idle:
                raise PermissionError("Expired instruction.")
            try:
                result = b.apply(
                    "panel_launch",
                    q.ticket,
                    part.ticket.binding,
                    view.cursor,
                    q.history,
                    q.deadline,
                    idle,
                )
                if result is not True:
                    raise PermissionError("Unconfirmed intent.")
            finally:
                runtime._notice.set()


class _ClaimConflict(PermissionError):
    """Only a new independent read can confirm another launch generation."""


def _claimed_by_peer(item: Intent, fresh: Intent | None) -> bool:
    # intent() checks the exact ticket, session, still-clean books, absence
    # of acceptance and conditional eligibility. Never infer a race by code.
    return (
        item.generation == 0
        and fresh is not None
        and fresh.proof.admission_deadline == item.proof.admission_deadline
        and fresh
        == replace(
            item,
            verification_required=False,
            generation=1,
            occupied_until=fresh.occupied_until,
        )
    )


def pickup(
    runtime: PanelRuntime,
    engine: Engine,
    bind: Binder,
    revalidate: Callable[[UUID], None] | None,
) -> bool:
    """Re-read both durable queues after waiting out a competing claimant."""
    with Timing(1).turn(), transaction("launch_wake"):
        item = runtime.queue.intent(
            engine, runtime.packet, runtime.grant.release, runtime.clock
        )
    if item is None:
        return False
    delay = min(item.until, item.occupied_until) - runtime.clock()
    if delay.total_seconds() > 0:
        runtime._notice.wait(delay.total_seconds())
    else:
        try:
            runtime._observe(lambda: recover(runtime, engine, item, bind, revalidate))
        except (_ClaimConflict, PanelMarkAppeared):
            with transaction("launch_wake"):
                fresh = runtime.queue.intent(
                    engine, runtime.packet, runtime.grant.release, runtime.clock
                )
                if not _claimed_by_peer(item, fresh):
                    raise
    return True


def recover(
    runtime: PanelRuntime,
    engine: Engine,
    item: Intent,
    bind: Binder,
    revalidate: Callable[[UUID], None] | None,
) -> None:
    """Restore only the session whose instruction survived the disconnect."""
    if (
        current_authorization() is not None
        or checking_session() is not None
        or completing_only()
        or item.until
        != min(
            runtime.grant.deadline, item.ticket_deadline, item.proof.admission_deadline
        )
    ):
        raise PermissionError("Dedicated launch worker required.")
    trace.limit(item.until)
    proof = replace(item.proof, idle_deadline=item.until)

    def authorize() -> None:
        _active(runtime)
        if (
            current_authorization() is not proof
            or proof.admission_deadline != item.until
            or not item.recorded <= item.occupied_until <= runtime.clock() < item.until
        ):
            raise PermissionError("Inactive launch session or occupied lease.")

    with authorization_scope(proof), Timing(1).turn():
        with transaction("launch_session"):
            authorize()
            if item.verification_required:
                if revalidate is None:
                    raise PermissionError("Panel revalidation unavailable.")
                with (
                    execution_budget((item.until - runtime.clock()).total_seconds()),
                    protected_session(
                        proof.owner, proof.session, proof.credential_digest
                    ),
                ):
                    revalidate(proof.owner)
                authorize()
                fresh = runtime.queue.intent(
                    engine, runtime.packet, runtime.grant.release, runtime.clock
                )
                if _claimed_by_peer(item, fresh):
                    return
                if (
                    fresh != replace(item, verification_required=False)
                    or fresh.proof.admission_deadline != item.proof.admission_deadline
                ):
                    raise PermissionError("Changed launch after verification.")
            lane = bind(proof.owner, proof.session, authorize, runtime._stop.is_set)
            b = lane.study.bridge
            authorize()
            if (
                lane.study.panel != runtime.grant
                or b.registration != runtime.packet
                or runtime.queue._session(b) is not proof
            ):
                raise PermissionError("Different launch authority.")
        with transaction("launch_replay"):
            state = lane.position()
        _accept(runtime, item, lane, state)


def _accept(
    runtime: PanelRuntime, item: Intent, lane: Successor, state: Position
) -> None:
    q = runtime.queue
    with transaction("launch_books"):
        gate, vote, snap = state.panel_gate, state.vote, state.snapshot
        if (
            gate is None
            or vote is None
            or gate.grant != runtime.grant
            or gate.panel != vote.panel
            or gate.snapshot != snap
            or vote.phase(snap) != "advance"
            or View.initial_panel(lane, snap).cursor != item.cursor
        ):
            raise PermissionError("Unconfirmed launch replay.")
        b = replace(lane.study.bridge, panel_gate=gate)
        j, step = vote.journal, vote.step
        t = j.ticket
        if (
            j != state.journal
            or j.steps
            or j.position
            or t.binding != item.binding
            or t.deadline != item.ticket_deadline
            or not t.opens <= item.recorded < t.deadline
            or runtime.pending(b, t.binding) != "recovering"
        ):
            raise PermissionError("Different startup journal.")
        if j.checkpoints:
            # A predecessor committed exactly the initial checkpoint. No
            # model preparation or reservation can precede durable admission.
            if item.generation == 0:
                raise _ClaimConflict("New checkpoint during launch.")
            if (
                not isinstance(step, Action)
                or step.kind != "skip"
                or q.status(b, t.binding, j.head) != "absent"
            ):
                raise PermissionError("Unreconciled predecessor.")
            verify_history(b, gate.grant, gate.fingerprint)
            gate._books(snap, independent(b, snap), step, b.policy, b.clock())
        elif isinstance(step, Checkpoint) and step.kind == "panel":
            gate.review(b, step)
        else:
            raise PermissionError("No initial panel checkpoint.")

    with trace.step("claim"), transaction("launch_claim"):
        limit = min(item.until, gate.until, t.deadline)
        if b.clock() < gate.observed_at:
            raise PermissionError("Future launch observation.")
        if b.clock() >= limit:
            raise TimeoutError("Launch observation expired.")
        agent = uuid4()
        try:
            result = b.apply(
                "panel_launch_claim",
                t.ticket,
                t.binding,
                agent,
                item.cursor,
                q.history,
                q.deadline,
                item.generation,
                acceptance_until=limit,
            )
        except DBAPIError as error:
            if getattr(error.orig, "sqlstate", None) != "P0002":
                raise
            raise _ClaimConflict("Unconfirmed panel claim.") from error
        worker = b._worker(t, j.head, agent, result)
        if worker.lease.fence != item.generation + 1:
            raise PermissionError("Wrong launch generation.")
        limit = min(limit, worker.lease.until)
        Confirmations(b).active(b.registration.seal, t)
        if b.clock() >= limit:
            raise TimeoutError("Launch claim expired.")
    if isinstance(step, Checkpoint):
        with trace.step("checkpoint"), transaction("launch_checkpoint"):
            changed = worker.checkpoint(step, until=limit)
        with transaction("launch_readback"):
            confirmed = vote.confirm(b, snap, changed, False)
    else:
        with transaction("launch_readback"):
            confirmed = worker.read()
            if confirmed != j:
                raise PermissionError("Changed checkpoint.")
    with trace.step("acceptance"), transaction("launch_accept"):
        if b.clock() >= limit:
            raise TimeoutError("Launch evidence expired.")
        runtime.admit(worker, confirmed, checked_until=limit)
