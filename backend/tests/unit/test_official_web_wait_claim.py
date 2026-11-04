"""Receipt claims preserve original custody without impersonating old workers."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.research_reports.event_accounting_wait import (
    prepare_event_accounting_wait,
)
from game_market_intel.research_reports.official_web_wait_claim import (
    WebAccountingClaim,
)

if TYPE_CHECKING:
    from test_event_accounting_wait import probe
    from test_event_model_input import acquire, prepared, verified
else:
    from tests.unit.test_event_accounting_wait import probe
    from tests.unit.test_event_model_input import acquire, prepared, verified


WORKER = UUID(int=952)


def claim_data() -> dict[str, Any]:
    source = probe()
    value = prepared(source, acquire(source))
    wait = prepare_event_accounting_wait(
        source.captured, source.quote, source.checkpoint, value, now=source.now()
    )
    assert wait is not None
    data = wait.model_dump()
    data["lookups"] = (
        {
            "ordinal": 1,
            "lookup_id": UUID(int=951),
            "worker_id": WORKER,
            "claimed_at": source.now(),
            "lease_expires_at": source.now() + timedelta(seconds=120),
        },
    )
    return {"wait": data, "journals": tuple(row.model_dump() for row in value.web)}


def test_lookup_worker_is_distinct_from_original_binding_and_no_secret_is_added() -> (
    None
):
    data = claim_data()
    claim = WebAccountingClaim.model_validate(data)
    assert all(row.binding.worker_id != WORKER for row in claim.journals)
    assert claim.model_validate_json(claim.model_dump_json()) == claim
    assert claim.journals[0].model_dump() == data["journals"][0]
    claim.require_live(WORKER, now=claim.lookup.claimed_at)
    with pytest.raises(ValueError):
        claim.require_live(UUID(int=953), now=claim.lookup.claimed_at)
    with pytest.raises(ValueError):
        claim.require_live(WORKER, now=claim.lookup.lease_expires_at)
    assert set(claim.model_dump()) == {"wait", "journals"}
    assert "credential_digest" not in claim.model_dump_json()
    assert "api_key" not in claim.model_dump_json()
    assert repr(claim) == "WebAccountingClaim()"


@pytest.mark.parametrize(
    "field", ["request_sha256", "plan_sha256", "owner_user_id", "request_id"]
)
def test_cross_request_wait_cannot_claim_another_source(field: str) -> None:
    data = claim_data()
    data["wait"][field] = "e" * 64 if field.endswith("sha256") else UUID(int=954)
    with pytest.raises(ValueError):
        WebAccountingClaim.model_validate(data)


@pytest.mark.parametrize(
    "field", ["operation_id", "binding_sha256", "content_sha256", "endpoint"]
)
def test_sealed_reference_cannot_be_swapped(field: str) -> None:
    data = claim_data()
    data["wait"]["sources"][0][field] = (
        UUID(int=955)
        if field == "operation_id"
        else "extract"
        if field == "endpoint"
        else "e" * 64
    )
    with pytest.raises(ValueError):
        WebAccountingClaim.model_validate(data)


def test_missing_extra_or_reordered_journal_is_not_silently_accepted() -> None:
    original = claim_data()
    rows = original["journals"]
    for changed in (rows[:1], tuple(reversed(rows)), rows + rows[:1]):
        with pytest.raises(ValueError):
            WebAccountingClaim.model_validate({**original, "journals": changed})


def test_ended_lookup_cannot_authorize_another_read() -> None:
    data = claim_data()
    lookup = data["wait"]["lookups"][0]
    lookup.update(
        finished_at=lookup["claimed_at"] + timedelta(seconds=1), outcome="missing"
    )
    with pytest.raises(ValueError):
        WebAccountingClaim.model_validate(data)


def test_verified_fee_append_preserves_the_collected_source_seal() -> None:
    original = WebAccountingClaim.model_validate(claim_data())
    updated = tuple(verified(row) for row in original.journals)
    candidate = WebAccountingClaim.model_validate(
        {"wait": original.wait, "journals": updated}
    )
    assert candidate.wait == original.wait
    assert all(row.money is not None for row in candidate.journals)
    assert all(row.money is None for row in original.journals)
    assert [row.binding for row in candidate.journals] == [
        row.binding for row in original.journals
    ]
