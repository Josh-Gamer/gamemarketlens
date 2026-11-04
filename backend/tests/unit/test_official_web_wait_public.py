"""The explicit wait is metadata, never a new job state or permission."""

import json
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.product_jobs import PublicProductJob
from game_market_intel.storage.postgresql.official_web_wait_public import public_status
from game_market_intel.storage.postgresql.product_job_reads import PUBLIC

if TYPE_CHECKING:
    from test_product_jobs import NOW, snapshot
else:
    from tests.unit.test_product_jobs import NOW, snapshot


def waiting() -> dict[str, object]:
    value = snapshot(
        state="recovering",
        fence=2,
        phase="sources",
        execution_started_at=NOW,
        execution_deadline=NOW + timedelta(seconds=2580),
    ).public_status()
    value["waiting_for"] = "source_accounting"
    return value


def test_wait_projection_retains_original_state_and_no_execution_authority() -> None:
    raw = waiting()
    value = PublicProductJob.model_validate_json(json.dumps(raw))
    assert value.state == "recovering" and not value.terminal
    assert value.model_dump(mode="json") == raw
    del raw["waiting_for"]
    assert (
        PublicProductJob.model_validate_json(json.dumps(raw)).model_dump(mode="json")
        == raw
    )


@pytest.mark.parametrize(
    "change",
    [
        {"state": "processing"},
        {"state": "awaiting_auth"},
        {"kind": "translation"},
        {"cancellation_requested_at": NOW.isoformat()},
        {"execution_started_at": None, "execution_deadline": None, "phase": None},
        {"waiting_for": "unknown"},
    ],
)
def test_wait_projection_refuses_contradictory_or_unbound_state(
    change: dict[str, object],
) -> None:
    with pytest.raises(ValueError):
        PublicProductJob.model_validate_json(json.dumps({**waiting(), **change}))


def test_exact_public_successor_refuses_repeated_or_foreign_definition() -> None:
    changed = public_status(PUBLIC)
    with pytest.raises(ValueError):
        public_status(changed)
    with pytest.raises(ValueError):
        public_status("SELECT true")
