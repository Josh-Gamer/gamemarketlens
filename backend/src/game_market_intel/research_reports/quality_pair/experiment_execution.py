"""Advance one fenced operation from input-only custody. No transparent retries."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from .experiment_protocol import Operation, Run, skip_input
from .experiment_replay import FixedMaterial, Result
from .experiment_stream import Observation, Request, Stream
from .experiment_worker import Action, Claim, Snapshot


class Port(Protocol):
    def prepare(self, claim: Claim, request: Request | None) -> None: ...
    def exchange(
        self, claim: Claim, action: Action, op: Operation | None, key: UUID | None
    ) -> Snapshot: ...
    def confirm(self, claim: Claim, op: Operation) -> UUID: ...
    def invoke(self, op: Operation, request: Request) -> str: ...
    def bind(
        self, claim: Claim, op: Operation, record: Observation, result: Result
    ) -> None: ...
    def seal(self, claim: Claim, item: FixedMaterial) -> None: ...
    def fail(self, claim: Claim) -> Snapshot: ...


def advance_execution(claim: Claim, stream: Stream, port: Port) -> Snapshot:
    run = claim.snapshot.run
    now = datetime.now(UTC)
    claim.lease.check(run.grant, now)
    if (
        claim.snapshot.closure
        or run.spec != stream.inputs.spec
        or not claim.permit.get_secret_value()
    ):
        raise ValueError("No active execution.")
    pending = run.history[-1] if run.pending else None
    if pending and pending.state not in ("bound", "reserved"):
        raise ValueError("Unknown invocation. Inspect before continuation.")
    prefix = (
        Run(spec=run.spec, grant=run.grant, history=run.history[:-1])
        if pending
        else run
    )
    bound = bool(pending and pending.state == "bound")
    index = len(prefix.history)
    if len(stream.steps) != index + int(bound):
        raise ValueError("Unreconciled local prefix.")
    if run.terminal and not pending:
        if stream.failed or run.history[-1].decision == "invalid":
            return port.fail(claim)
        item = stream.seal(run)
        port.seal(claim, item)
        end = port.exchange(claim, "publish", None, None)
        visible = item.result.delivery.first_visible
        if (
            not end.closure
            or not visible
            or end.run.history != run.history
            or end.run.grant.binding != run.grant.binding
            or end.run.grant.revoked
        ):
            raise ValueError("Unconfirmed publication.")
        end.closure.verify(
            end.run,
            item.result.editions,
            disposition="completed" if visible.state == "complete" else "partial",
        )
        return end
    if pending:
        op = pending.operation
    else:
        request = stream.request()
        if (request is not None) != prefix.required():
            raise ValueError("Request and receipt disagree.")
        from .experiment_protocol import SLOTS

        pin = request.pin if request else skip_input(run.head, SLOTS[index])
        op = prefix.next_operation(claim.lease, now, pin)
        port.prepare(claim, request)

    def commit(action: Action, key: UUID | None = None) -> Snapshot:
        saved = port.exchange(claim, action, op, key)
        after = saved.run
        state = {
            "reserve": "reserved",
            "dispatch": "unknown",
            "settle": "settled",
            "skip": "settled",
        }[action]
        if (
            saved.closure
            or after.grant != run.grant
            or after.spec != run.spec
            or not after.history
            or after.history[:-1] != prefix.history
            or after.history[-1].operation != op
            or after.history[-1].state != state
        ):
            raise ValueError("Transition requires independent readback.")
        return saved

    if not bound:
        request = stream.request()
        if request is None:
            if pending or prefix.required():
                raise ValueError("Cannot skip an invoked operation.")
            saved = commit("skip")
            stream.skip()
            return saved
        if op.input_sha256 != request.pin or op.slot != request.slot:
            raise ValueError("Wrong invocation.")
        if not pending:
            commit("reserve")
        commit("dispatch", port.confirm(claim, op))
        claim.lease.check(run.grant, datetime.now(UTC))
        body = port.invoke(op, request)
        record = Observation(ordinal=request.slot.ordinal, pin=request.pin, body=body)
        result = stream.accept(record)
        port.bind(claim, op, record, result)
    step = stream.steps[index]
    if step is None or step.input_sha256 != op.input_sha256:
        raise ValueError("No durable bound reply.")
    saved = commit("settle")
    last = saved.run.history[-1]
    if (last.output_sha256, last.decision) != (step.output_sha256, step.decision):
        raise ValueError("Settlement differs from the observed reply.")
    return saved
