"""Stored checkpoint formats and tamper rejection at the commercial boundary."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.automatic_gamalytic_input import (
    AutomaticGamalyticTargetInput,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_input import rejected, replace_bytes, snapshot
    from test_automatic_gamalytic_target import inputs
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_gamalytic_input import (
        rejected,
        replace_bytes,
        snapshot,
    )
    from tests.unit.test_automatic_gamalytic_target import inputs
    from tests.unit.test_strategy_core import NOW


def test_sql_spacing_key_order_and_utc_spelling_preserve_bound_input() -> None:
    case = inputs()
    value = snapshot(case)
    checkpoint = case.checkpoint.model_dump(mode="json")
    checkpoint["execution_started_at"] = (
        case.checkpoint.execution_started_at.isoformat()
    )
    content = json.dumps(dict(reversed(tuple(checkpoint.items()))), indent=2).encode()
    assert content.hex() != value["checkpoint"]
    replace_bytes(value, "checkpoint", content)
    captured = AutomaticGamalyticTargetInput.capture(value)
    assert captured.checkpoint == case.checkpoint
    assert (
        captured.prepare(
            case.context, case.current_policy, authorization=case.authorization, now=NOW
        )
        == case.bind()
    )


@pytest.mark.parametrize("change", ["duplicate", "missing", "invalid", "stale_hash"])
def test_checkpoint_shape_and_retained_byte_hash_remain_required(change: str) -> None:
    value = snapshot()
    raw = bytes.fromhex(value["checkpoint"])
    if change == "duplicate":
        raw = b'{"version":"product-job-checkpoint-v2",' + raw[1:]
    elif change == "missing":
        document = json.loads(raw)
        del document["version"]
        raw = json.dumps(document).encode()
    elif change == "invalid":
        raw = b"{"
    else:
        value["checkpoint"] = (raw + b" ").hex()
        rejected(value)
        return
    replace_bytes(value, "checkpoint", raw)
    rejected(value)


def test_valid_hash_and_clock_do_not_rebind_a_changed_request() -> None:
    case = inputs()
    value = snapshot(case)
    document = json.loads(bytes.fromhex(value["checkpoint"]))
    document["request_sha256"] = "0" * 64
    replace_bytes(value, "checkpoint", json.dumps(document).encode())
    captured = AutomaticGamalyticTargetInput.capture(value)
    with pytest.raises(ValueError):
        captured.prepare(
            case.context, case.current_policy, authorization=case.authorization, now=NOW
        )


def test_valid_hash_does_not_extend_phase_clock() -> None:
    case = inputs()
    value = snapshot(case)
    document = json.loads(bytes.fromhex(value["checkpoint"]))
    assert case.checkpoint.current is not None
    document["current"]["deadline_at"] = (
        case.checkpoint.current.deadline_at + timedelta(seconds=1)
    ).isoformat()
    replace_bytes(value, "checkpoint", json.dumps(document).encode())
    rejected(value)
