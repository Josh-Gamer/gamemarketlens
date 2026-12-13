"""Independent offline audit of an in-flight private synthetic worker snapshot."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from hashlib import sha256

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.services.experiment_snapshot import Frame, Snapshot
from tools.verification.experiment_admission_probe import registration
from tools.verification.experiment_journal_audit import check


def audit(lines: list[str]) -> str:
    times = [
        s.removeprefix("fixture-window ")
        for s in lines
        if s.startswith("fixture-window ")
    ]
    (instant,) = times
    reg = registration(datetime.fromisoformat(json.loads(instant)))
    if reg.budget.daily is None:
        raise ValueError("Missing day ceiling.")
    receipt = reg.budget.daily.receipt
    policy = calibrated_cost_policy(synthetic=True)

    def verify(data: tuple[Frame, ...]) -> Snapshot:
        return Snapshot.read(
            reg, data, policy, seal=reg.seal, budget=reg.budget.key, day=receipt
        )

    rows: list[Frame] = []
    for line in lines:
        if line.startswith("fixture-snapshot "):
            tag, lane, idx, meta, body = json.loads(
                line.removeprefix("fixture-snapshot ")
            )
            rows.append(
                (
                    tag,
                    lane,
                    idx,
                    meta,
                    bytes.fromhex(body) if body is not None else None,
                )
            )
    frames = tuple(rows)
    result = verify(frames)
    (lane_data,) = result.slices
    (item,) = lane_data.records
    if (
        len(frames) != 13
        or len(result.events) != 2
        or len(lane_data.entries) != 4
        or len(lane_data.checks) != 4
        or item.state != "answered"
        or item.consumed != 15000
        or item.evidence != sha256(lane_data.entries[-1].content).hexdigest()
        or result.events[0].status != "in_progress"
        or result.events[1].status != "completed"
        or result.events[1].ordinal != 1
        or result.ordinary != {item.operation: 500000000}
    ):
        raise ValueError("Invalid original prefix.")
    count = 0
    for i, frame in enumerate(frames):
        tag, lane, idx, meta, body = frame
        modifications: dict[str, dict[str, object]] = {
            "contact": {"status": "failed"},
            "record": {"consumed": 0},
            "check": {"effective": 1},
            "ticket": {"head": "d" * 64},
        }
        change = modifications.get(tag, {})
        foreign = (
            tag,
            lane,
            idx,
            {**meta, **change},
            body + b"x" if body is not None else None,
        )
        for replacement in (
            (),
            (frame, frame),
            (foreign,),
            ((tag, lane, idx + 100000, meta, body),),
        ):
            try:
                verify((*frames[:i], *replacement, *frames[i + 1 :]))
            except ValueError:
                count += 1
                continue
            raise ValueError("Altered snapshot accepted.")
    if count != 52:
        raise ValueError("Missing negative case.")
    print("13 frames, one submission and one pending lookup, 52 negatives passed")
    return check(lines, contacts=True)


if __name__ == "__main__":
    if len(sys.argv) != 1 or sys.stdin.isatty():
        raise SystemExit("Use the synthetic probe transcript.")
    print("Reconciled final ledger", audit(sys.stdin.readlines()))
