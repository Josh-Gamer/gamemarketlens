"""Versioned country requests retain old bytes and one-call quota accounting."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.gamalytic_collection_receipt import (
    GamalyticProjectionOutcome,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.gamalytic_detail import (
    GamalyticDetailInvalid,
    GamalyticDetailRequest,
    GamalyticDetailSnapshot,
    project_gamalytic_detail,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import inputs
    from test_commercial_product_phases import commercial_policy
    from test_gamalytic_collection_receipt import DONE, binding, snapshot
    from test_gamalytic_collection_record import PUBLISHED, allowance, returned
else:
    from tests.unit.test_automatic_gamalytic_target import inputs
    from tests.unit.test_commercial_product_phases import commercial_policy
    from tests.unit.test_gamalytic_collection_receipt import DONE, binding, snapshot
    from tests.unit.test_gamalytic_collection_record import (
        PUBLISHED,
        allowance,
        returned,
    )


def request() -> GamalyticDetailRequest:
    return GamalyticDetailRequest(
        version="gamalytic-detail-request-v2",
        subject_id="subject-0",
        steam_app_id=12345,
    )


def test_old_snapshot_has_exact_historical_json_without_new_null_keys() -> None:
    old_request = GamalyticDetailRequest(subject_id="subject-0", steam_app_id=12345)
    body = b'{"steamId":"12345","name":"Fixture","itemType":"game"}'
    saved = project_gamalytic_detail(body, old_request, DONE)
    expected = {
        "version": "gamalytic-detail-snapshot-v1",
        "request": {
            "version": "gamalytic-detail-request-v1",
            "subject_id": "subject-0",
            "steam_app_id": 12345,
        },
        "name": "Fixture",
        "platform": "Steam",
        "retrieved_at": "2026-10-26T00:00:03Z",
        "provider_as_of": "not_supplied",
        "monetary_currency": "unverified",
        "response_sha256": hashlib.sha256(body).hexdigest(),
        "response_bytes": len(body),
        "description": None,
        "description_extent": "short_description",
        "estimates": [],
        "omissions": [
            {"field": field, "reason": "not_returned"}
            for field in (
                "copiesSold",
                "players",
                "owners",
                "avgPlaytime",
                "revenue",
                "totalRevenue",
                "description",
            )
        ],
    }
    assert saved.model_dump_json() == json.dumps(expected, separators=(",", ":"))
    assert GamalyticDetailSnapshot.model_validate_json(saved.model_dump_json()) == saved
    assert request().fields == old_request.fields + ",countryData"


def test_v2_preserves_valid_fields_and_exact_local_country_gaps() -> None:
    value = binding(request=request())
    saved = snapshot(
        value,
        ',"copiesSold":0,"countryData":{"us":21.123456789012345678,'
        '"cn":0,"gb":"unknown"}',
    )
    assert saved.version == "gamalytic-detail-snapshot-v2"
    countries = saved.countries
    assert countries and countries.state == "partial"
    assert countries.rows[0].percentage == Decimal("21.123456789012345678")
    assert countries.rows[1].percentage == 0
    assert countries.omissions[0].source_index == 2
    assert countries.omissions[0].reason == "invalid_percentage"
    assert saved.estimates[0].value == 0
    assert GamalyticDetailSnapshot.model_validate_json(saved.model_dump_json()) == saved


@pytest.mark.parametrize(
    "change", ["request", "version", "missing", "null", "old_extra"]
)
def test_saved_versions_cannot_borrow_country_authority(change: str) -> None:
    saved = snapshot(binding(request=request()), ',"countryData":{"us":10}')
    data = json.loads(saved.model_dump_json())
    if change in {"request", "old_extra"}:
        data["request"]["version"] = "gamalytic-detail-request-v1"
    if change in {"version", "old_extra"}:
        data["version"] = "gamalytic-detail-snapshot-v1"
    if change == "missing":
        del data["countries"]
    elif change == "null":
        data["countries"] = None
    with pytest.raises(ValidationError):
        GamalyticDetailSnapshot.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("metrics_allowed", [True, False])
def test_country_counts_are_bound_read_back_and_do_not_add_a_request(
    metrics_allowed: bool,
) -> None:
    original = binding()
    value = binding(
        request=request(),
        permission={
            **original.permission.model_dump(),
            "model_metrics": metrics_allowed,
        },
    )
    saved = snapshot(value, ',"copiesSold":0,"countryData":{"us":30,"cn":0}')
    receipt = returned(value, size=saved.response_bytes).project(
        value, saved, PUBLISHED
    )
    assert isinstance(receipt.outcome, GamalyticProjectionOutcome)
    assert receipt.outcome.model_country_count == (2 if metrics_allowed else 0)
    assert receipt.outcome.model_metric_count == (1 if metrics_allowed else 0)
    assert receipt.dispatched_request_units == 1
    assert receipt.spent_usd_nano == 0
    record = GamalyticCollectionRecord(
        binding=value,
        revision=4,
        receipt=receipt,
        allowance=allowance(value, "finished"),
        snapshot=saved,
    )
    assert (
        GamalyticCollectionRecord.model_validate_json(record.model_dump_json())
        == record
    )
    data = json.loads(record.model_dump_json())
    data["receipt"]["outcome"]["model_country_count"] = 9
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate_json(json.dumps(data))
    del data["receipt"]["outcome"]["model_country_count"]
    with pytest.raises(ValidationError):
        GamalyticCollectionRecord.model_validate_json(json.dumps(data))


def test_v1_receipt_keeps_its_prior_shape() -> None:
    value = binding()
    saved = snapshot(value, ',"copiesSold":0,"countryData":{"us":30}')
    receipt = returned(value, size=saved.response_bytes).project(
        value, saved, PUBLISHED
    )
    assert isinstance(receipt.outcome, GamalyticProjectionOutcome)
    assert set(receipt.outcome.model_dump()) == {
        "kind",
        "snapshot_sha256",
        "model_text_available",
        "model_metric_count",
    }


def test_policy_contract_changes_binding_without_adding_calls() -> None:
    old = inputs()
    data = commercial_policy().model_dump()
    data["gamalytic"]["detail_contract"] = "gamalytic-detail-v2"
    new = inputs(policy=UniformResearchPolicy.model_validate(data))
    old_call, new_call = old.bind().collection, new.bind().collection
    assert old_call and new_call
    assert old_call.request.version == "gamalytic-detail-request-v1"
    assert new_call.request.version == "gamalytic-detail-request-v2"
    assert old.execution.budget.plan_sha256 == old.execution.sha256
    assert new.execution.budget.plan_sha256 == new.execution.sha256
    assert old.execution.sha256 != new.execution.sha256
    assert old.execution.budget.model_dump(exclude={"plan_sha256"}) == (
        new.execution.budget.model_dump(exclude={"plan_sha256"})
    )
    assert old.execution.model_calls == new.execution.model_calls
    assert (
        old.current_policy.maximum_source_calls
        == new.current_policy.maximum_source_calls
    )
    assert new_call.context == old_call.context
    assert new_call.sha256 != old_call.sha256
    assert old.bind().collection == old_call


def test_countries_cannot_override_subject_identity() -> None:
    with pytest.raises(GamalyticDetailInvalid):
        project_gamalytic_detail(
            b'{"steamId":"999","itemType":"game","name":"Fixture","countryData":{"us":20}}',
            request(),
            DONE,
        )
