"""Recompute the synthetic probe independently from its attributed inputs."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from hashlib import md5, sha256
from uuid import UUID

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Record,
    Totals,
    audit,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    Order,
    Pending,
    quote_key,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    Rules,
    pricing,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import MAXIMUM


def _id(value: str) -> UUID:
    # Match the disposable SQL fixture's deterministic UUIDs only.
    return UUID(bytes=md5(value.encode("ascii"), usedforsecurity=False).digest())


def _sha(value: str) -> str:
    return sha256(value.encode("ascii")).hexdigest()


def fixture(opens: datetime, closes: datetime) -> Order:
    rules = Rules(
        version="paired-assessment-v1",
        study=_id("study"),
        control="a" * 40,
        candidate="b" * 40,
        control_config=digest("old"),
        candidate_config=digest("new"),
        review_protocol=digest("review"),
        quote=pricing(),
        max_seconds=10800,
        max_per_sample=MAXIMUM,
    )
    return Order(
        version="serial-control-v1",
        owner=_id("owner"),
        rules=rules,
        approval=_sha("study"),
        quote=quote_key(),
        opens=opens,
        closes=closes,
        selections=tuple(
            Pending(
                sample=_id(f"study/sample/{i}"),
                target=digest(["fixture", i]),
                steam=i,
                evidence_rights=digest("synthetic"),
                unseen=digest(i),
            )
            for i in (1, 2)
        ),
        research_nano=11315704000,
        review_nano=9182736000,
        total_nano=20498440000,
    )


def invoice(
    order: Order, lane: int, pos: int, at: datetime, dispatch: datetime
) -> Record:
    """Derive slot, request, response and price without reading the SQL result."""
    op = _id(f"study/{lane}/{pos}")
    idx = lane or 1 + ((pos - 1) // 9) % 2
    slot = pos if lane else 24 + (pos - 1) % 9 + 9 * ((pos - 1) // 18)
    skip = slot in (9, 10, 17, 18, 19, 20, 21, 22, 23, 26, 29, 32, 35, 38, 41)
    return Record(
        study=order.rules.study,
        owner=order.owner,
        approval=order.approval,
        sample=order.selections[idx - 1].sample,
        operation=op,
        slot=slot,
        pin=order.approval,
        request=None
        if skip
        else _sha(str(_id("study/ticket/" + str(lane))) + "/" + str(pos)),
        issued=None if skip else at,
        dispatched=None if skip else dispatch,
        response=None if skip else _sha("resp_" + op.hex),
        state="skipped" if skip else "answered",
        consumed=0 if skip else 15000,
        evidence=order.approval,
        postings=(),
        bill=None
        if skip
        else dict(
            model="gpt-6-luna",
            service_tier="default",
            usage=dict(
                input_tokens=100,
                output_tokens=10,
                total_tokens=110,
                input_tokens_details=dict(cached_tokens=0, cache_write_tokens=0),
                output_tokens_details=dict(reasoning_tokens=0),
            ),
        ),
    )


def verify(lines: list[str]) -> Totals:
    rows = []
    times: dict[UUID, tuple[datetime, datetime]] = {}
    order = None
    for line in lines:
        kind, _, value = line.partition(" ")
        if kind == "fixture-row":
            rows.append(Record.model_validate_json(value))
        elif kind == "fixture-clock":
            op, a, b = json.loads(value)
            if UUID(op) in times:
                raise ValueError("Duplicate observation.")
            times[UUID(op)] = (datetime.fromisoformat(a), datetime.fromisoformat(b))
        elif kind == "fixture-window":
            if order is not None:
                raise ValueError("Duplicate roster.")
            opened, closed = json.loads(value)
            order = fixture(
                datetime.fromisoformat(opened), datetime.fromisoformat(closed)
            )
    if not order or len(times) != 52 or len(rows) != 82:
        raise ValueError("Incomplete ledger readback.")
    pins = []
    for lane, count in ((1, 23), (2, 23), (0, 36)):
        for pos in range(1, count + 1):
            op_id = _id(f"study/{lane}/{pos}")
            clock = times.pop(op_id, None)
            entry = invoice(order, lane, pos, *(clock or (order.opens, order.opens)))
            if (clock is None) != (entry.state == "skipped"):
                raise ValueError("Dispatch record differs.")
            pins.append(entry.binding())
    report = audit(
        order,
        tuple(rows),
        custody=tuple(pins),
        expected=order.key,
        policy=calibrated_cost_policy(synthetic=True),
    )
    if (
        not report.complete
        or report.held
        or report.unknown
        or report.settled != 52
        or report.dispatched != 52
        or report.skipped != 30
        or report.spent != 780000
        or times
    ):
        raise ValueError("Unreconciled postings.")
    return report


if __name__ == "__main__":
    if len(sys.argv) != 1 or sys.stdin.isatty():
        raise SystemExit("Pipe only an offline experiment_ledger_probe result.")
    print(verify(sys.stdin.readlines()))
