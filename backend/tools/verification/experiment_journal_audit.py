"""Independent decoding of the disconnected lease race's synthetic output only."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from pydantic import BaseModel

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.quality_pair import core
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Record,
    audit_budget,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import output_caps
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Reply,
    Request,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import (
    Check,
    reconcile,
)
from tools.verification.experiment_admission_probe import registration
from tools.verification.experiment_ledger_audit import _id


class _Result(BaseModel):
    ordinal: int


def fixture(i: int) -> tuple[Request, Reply]:
    """Known packets for a custody test. They do not run a research workflow."""
    if not 1 <= i <= 3:
        raise ValueError("Not a probe position.")
    op = _id(f"op{i}")
    packet = core.wire("Isolated probe", str(i), _Result, output_caps()[i - 1])
    req = Request.research(packet, op, i)
    obs = ModelExecutionObservation(
        binding=req.binding(op, i),
        response_id=f"resp_fixture{i}",
        status="completed",
        response_sha256=sha256(f"observation{i}".encode()).hexdigest(),
    )
    reply = Reply(
        remote=obs,
        value={"ordinal": i},
        bill=dict(
            model=core.MODEL,
            service_tier="default",
            usage=dict(
                input_tokens=100,
                output_tokens=10,
                total_tokens=110,
                input_tokens_details={"cached_tokens": 0, "cache_write_tokens": 0},
                output_tokens_details={"reasoning_tokens": 0},
            ),
        ),
    )
    return req, reply


def check(lines: list[str], *, contacts: bool = False) -> str:
    def data(prefix: str) -> list[str]:
        return [s.removeprefix(prefix).strip() for s in lines if s.startswith(prefix)]

    [window] = data("fixture-window ")
    [clock] = data("fixture-clock ")
    [head] = data("fixture-head ")
    record = registration(datetime.fromisoformat(json.loads(window)))
    ticket = Ticket.model_validate_json(clock)
    rows = tuple(Record.model_validate_json(s) for s in data("fixture-row "))
    entries = []
    for item in data("fixture-entry "):
        obj = json.loads(item)
        obj["content"] = bytes.fromhex(obj["content"])
        obj["ticket"] = ticket.ticket if obj["ticket"] == str(ticket.ticket) else None
        obj["recorded"] = datetime.fromisoformat(obj["recorded"])
        if obj["worker"] is not None:
            obj["worker"] = UUID(obj["worker"])
        entries.append(Entry.model_validate(obj))
    policy = calibrated_cost_policy(synthetic=True)
    trail = Journal.read(
        record.order,
        ticket,
        tuple(entries),
        rows,
        expected=record.scope,
        head=head,
        policy=policy,
    )
    if (
        ticket.ticket != _id("ticket")
        or ticket.lane != 1
        or ticket.stopped is None
        or len(trail.steps) != 3
        or len(entries) != 11
        or record.budget.daily is None
        or ticket.binding != "a" * 64
    ):
        raise ValueError("Wrong ticket.")
    pins = []
    for i, step in enumerate(trail.steps, 1):
        request, response = fixture(i)
        if (
            step.request != request
            or step.reply != response
            or step.state != "done"
            or step.sent is None
            or step.sent.generation != 2
            or step.prepared.generation != (1 if i == 1 else 2)
        ):
            raise ValueError("Different synthetic documents or worker.")
        row = step.ledger
        expected = row.model_copy(
            update={
                "operation": _id(f"op{i}"),
                "pin": "e" * 64,
                "slot": i,
                "request": sha256(request.model_dump_json().encode()).hexdigest(),
                "response": sha256(response.remote.response_id.encode()).hexdigest(),
                "bill": response.bill,
                "state": "answered",
                "consumed": 15000,
                "evidence": sha256(response.model_dump_json().encode()).hexdigest(),
            }
        )
        pins.append(expected.binding())
    if contacts:
        gates = tuple(Check.model_validate_json(line) for line in data("fixture-risk "))

        def verify(items: tuple[Check, ...]) -> dict[UUID, int]:
            return reconcile(
                record.order,
                record.budget,
                ticket,
                rows,
                items,
                seal=record.budget.key,
                day_receipt=record.budget.daily.receipt
                if record.budget.daily
                else None,
            )

        if len(gates) != 10 or verify(gates) != {r.operation: 500000000 for r in rows}:
            raise ValueError("Wrong independent risk readback.")
        for index, g in enumerate(gates):
            missing = (*gates[:index], *gates[index + 1 :])
            changed = g.model_copy(update={"effective": g.effective + 1})
            for variant in (missing, (*gates[:index], changed, *gates[index + 1 :])):
                try:
                    verify(variant)
                except ValueError:
                    continue
                raise ValueError("Missing or changed cost gate accepted.")
        print("10 independent cost gates, 20 missing or altered checks rejected")
    totals = audit_budget(
        record.order,
        rows,
        expected=record.scope,
        custody=tuple(pins),
        policy=policy,
        budget=record.budget,
        seal=record.budget.key,
        day_receipt=record.budget.daily.receipt,
        ordinary={r.operation: 500000000 for r in rows},
    )
    if totals.spent != 45000 or totals.held or totals.settled != 3 or totals.complete:
        raise ValueError("Incorrect test balances.")
    return totals.receipt


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--contacts"]) or sys.stdin.isatty():
        raise SystemExit("Supply the isolated probe transcript on stdin.")
    print(
        "11 entries, 3 attributed settlements, 45000 nanos, no residual hold",
        check(sys.stdin.readlines(), contacts=bool(sys.argv[1:])),
    )
