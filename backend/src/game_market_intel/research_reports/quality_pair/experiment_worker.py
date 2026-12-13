"""Resumable single-permit worker for the fixed-input, synthetic protocol.

Each exchange is one committed transaction. A transport exception ends this
worker. Only a fresh claim may resume from custody. Dispatch without an
independent observation never grants a second invocation.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, SecretStr

from .claim_graph import Frozen
from .experiment_protocol import SLOTS, Closure, Lease, Operation, Run, skip_input
from .experiment_replay import Replay, Result


class Snapshot(Frozen):
    run: Run
    closure: Closure | None


class Claim(Frozen):
    snapshot: Snapshot
    lease: Lease
    permit: SecretStr = Field(repr=False)


type Action = Literal["reserve", "dispatch", "settle", "skip", "publish"]
type Exchange = Callable[[Claim, Action, Operation | None, UUID | None], Snapshot]
type Confirm = Callable[[Operation], UUID]
type Observe = Callable[[Operation, Result], None]


def advance(
    claim: Claim,
    replay: Replay,
    exchange: Exchange,
    confirm: Confirm,
    observe: Observe,
) -> Snapshot:
    """Advance one slot, or atomically publish the six verified editions.

    The independent observer commits its evidence on a separate connection.
    Dependency injection here is for isolated adapters only, never a choice
    of executable, transport or price supplied by an experiment declaration.
    """
    run = claim.snapshot.run
    grant = run.grant
    now = datetime.now(UTC)
    claim.lease.check(grant, now)
    if (
        run.spec.executor != "restricted-replay-v1"
        or claim.snapshot.closure
        or not claim.permit.get_secret_value()
    ):
        raise ValueError("Inactive claim.")
    pending = run.history[-1] if run.pending else None
    prefix = (
        Run(spec=run.spec, grant=grant, history=run.history[:-1]) if pending else run
    )
    replay.verify(prefix, complete=False)
    if prefix.terminal:
        replay.verify(prefix)
        visible = replay.delivery.first_visible
        if not visible or visible.state not in ("complete", "partial"):
            raise ValueError("No publishable pair.")
        saved = exchange(claim, "publish", None, None)
        if (
            not saved.closure
            or saved.run.spec != prefix.spec
            or saved.run.grant.binding != grant.binding
            or saved.run.grant.revoked
            or saved.run.history != prefix.history
        ):
            raise ValueError("Publication readback differs.")
        saved.closure.verify(
            saved.run,
            replay.editions,
            disposition="completed" if visible.state == "complete" else "partial",
        )
        return saved
    index = len(prefix.history)
    step = replay.steps[index]
    op = prefix.next_operation(
        claim.lease,
        now,
        step.input_sha256 if step else skip_input(prefix.head, SLOTS[index]),
    )
    if pending and pending.operation != op:
        raise ValueError("Held operation differs from saved inputs.")

    def commit(action: Action, key: UUID | None = None) -> Snapshot:
        current = exchange(claim, action, op, key)
        after = current.run
        if (
            current.closure
            or after.spec != prefix.spec
            or after.grant != grant
            or not after.history
            or after.history[:-1] != prefix.history
            or after.history[-1].operation != op
        ):
            raise ValueError("Unexpected experiment receipt.")
        row = after.history[-1]
        if action == "reserve" and row.state != "reserved":
            raise ValueError("Missing reservation.")
        if action == "dispatch" and row.state != "unknown":
            raise ValueError("Missing dispatch marker.")
        if action in ("settle", "skip"):
            replay.verify(after, complete=False)
        return current

    if not step:
        if pending:
            raise ValueError("Held unplanned call.")
        return commit("skip")
    if not pending:
        commit("reserve")
    if not pending or pending.state == "reserved":
        # The out-of-band capability is disclosed only after reserve commits.
        commit("dispatch", confirm(op))
        observe(op, step)
    elif pending.state != "bound":
        raise ValueError("Unknown or released operation cannot be replayed.")
    return commit("settle")
