"""Publication binds actual collected sources to receipts and immutable originals."""

from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionReceipt,
)
from game_market_intel.research_reports.competition_bindings import collection_payload
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_bundle import (
    CompetitionBundle,
    SubjectHistory,
)
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.competition_plan import (
    CompetitionPlan,
    PlannedHistory,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.sources.itad_history import project_history
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from tools.verification.strategy_fixtures import originals, request_for

if TYPE_CHECKING:
    from test_competition_bundle import bundle
    from test_competition_collection_run import receipt
    from test_strategy_core import NOW
    from test_strategy_inputs import grants
else:
    from tests.unit.test_competition_bundle import bundle
    from tests.unit.test_competition_collection_run import receipt
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_inputs import grants


def prepared() -> tuple[CompetitionBundle, CompetitionCollectionRun, dict[str, bytes]]:
    raw = originals(NOW)[:1]
    request = request_for(raw, NOW)
    original_rows = {request.selections[0].report_id: raw[0]}
    source_grants = tuple(
        row.model_copy(update={"expires_at": NOW + timedelta(minutes=30)})
        for row in grants()
    )
    base = build_bundle(request, original_rows, source_grants, now=NOW)
    saved = JointReportExport.model_validate_json(raw[0])
    assert saved.pricing is not None
    history = HistoryRequest(
        binding=saved.pricing.binding,
        window_start=NOW - timedelta(days=31),
        window_end=NOW,
    )
    old = bundle()
    use = HistoryUse.model_validate_json(
        old.histories[0]
        .snapshot.use.model_copy(update={"request_sha256": history.sha256})
        .model_dump_json()
    )
    snapshot = project_history(b"[]", history, use, NOW)
    value = old.model_dump(mode="json")
    value.update(
        base=base.model_dump(mode="json"),
        histories=[
            SubjectHistory(subject_id="subject-0", snapshot=snapshot).model_dump(
                mode="json"
            )
        ],
    )
    collected = CompetitionBundle.model_validate_json(json.dumps(value))
    source_run = receipt()
    plan_value = source_run.plan.model_dump(mode="json")
    plan_value["model_plan"]["source_grants"] = [
        row.model_dump(mode="json") for row in source_grants
    ]
    plan_value.update(
        profiles=[row.use.model_dump(mode="json") for row in collected.all_profiles],
        histories=[PlannedHistory(request=history, use=use).model_dump(mode="json")],
        deadline_seconds=CompetitionBudget(
            len(collected.all_profiles), 1
        ).strategy_seconds,
    )
    current_plan = CompetitionPlan.model_validate_json(json.dumps(plan_value))
    result = source_run.model_dump(mode="json")
    result.update(
        report_id=request.selections[0].report_id,
        plan=current_plan.model_dump(mode="json"),
        created_at=(NOW - timedelta(seconds=5)).isoformat(),
        collection_receipts=[
            CollectionReceipt(
                call=call,
                state="settled",
                observation=CollectionObservation(
                    status_code=200,
                    received_bytes=2,
                    body_complete=True,
                    elapsed_ms=1,
                ),
                spent_usd_nano=0,
            ).model_dump(mode="json")
            for call in current_plan.calls
        ],
    )
    return (
        collected,
        CompetitionCollectionRun.model_validate_json(json.dumps(result)),
        original_rows,
    )


@pytest.mark.parametrize("automatic", [False, True])
def test_canonical_payload_binds_source_graph_without_mutating_inputs(
    automatic: bool,
) -> None:
    collected, run, originals = prepared()
    if automatic:
        budget = AutomaticProductBudget(
            policy_revision=1, plan_sha256="a" * 64, profiles=6, histories=1
        )
        run = AutomaticCollectionRun.model_validate(
            {
                **run.model_dump(),
                "automatic_budget": budget,
                "deadline_at": run.created_at
                + timedelta(seconds=budget.collection_seconds),
            }
        )
    before = (collected.model_dump_json(), run.model_dump_json(), dict(originals))
    payload = collection_payload(
        collected, run, expected_base=collected.base, originals=originals, now=NOW
    )
    assert CompetitionBundle.model_validate_json(payload) == collected
    assert hashlib.sha256(payload).hexdigest() == collected.sha256
    assert (collected.model_dump_json(), run.model_dump_json(), originals) == before
    assert run.state == "collecting" and run.bundle_sha256 is None


@pytest.mark.parametrize(
    "change",
    [
        "unsettled",
        "reserved",
        "released_profile",
        "profile_status",
        "profile_truncated",
        "history_status",
        "history_permission",
        "profile_permission",
        "report",
        "closed",
        "deadline",
        "older_snapshot",
        "later_receipt",
        "expired_model",
    ],
)
def test_payload_rejects_missing_exact_source_and_publication_authority(
    change: str,
) -> None:
    collected, run, originals = prepared()
    value = run.model_dump(mode="json")
    if change == "unsettled":
        value["collection_receipts"][-1].update(
            state="dispatched", observation=None, spent_usd_nano=None
        )
    elif change == "reserved":
        value["collection_receipts"][-1].update(
            state="reserved", observation=None, spent_usd_nano=None
        )
    elif change == "released_profile":
        value["collection_receipts"][2].update(
            state="released", observation=None, spent_usd_nano=None
        )
    elif change in {"profile_status", "history_status"}:
        index = 2 if change == "profile_status" else -1
        value["collection_receipts"][index]["observation"]["status_code"] = 503
    elif change == "profile_truncated":
        value["collection_receipts"][2]["observation"]["body_complete"] = False
    elif change in {"profile_permission", "history_permission", "expired_model"}:
        # Bind the changed plan and inventory coherently; the original collected
        # snapshot must still not inherit a different grant or expiry.
        if change == "profile_permission":
            value["plan"]["profiles"][0]["export"] = False
        elif change == "history_permission":
            value["plan"]["histories"][0]["use"]["export"] = False
        else:
            value["plan"]["model_plan"]["expires_at"] = NOW.isoformat()
            for grant in value["plan"]["model_plan"]["source_grants"]:
                grant["expires_at"] = NOW.isoformat()
            for profile in value["plan"]["profiles"]:
                profile["expires_at"] = NOW.isoformat()
            value["plan"]["histories"][0]["use"]["expires_at"] = NOW.isoformat()
        plan = CompetitionPlan.model_validate_json(json.dumps(value["plan"]))
        for row, call in zip(value["collection_receipts"], plan.calls, strict=True):
            row["call"] = call.model_dump(mode="json")
    elif change == "report":
        value["report_id"] = "report-ffffffffffff"
    elif change == "closed":
        value.update(state="failed", closed_at=NOW.isoformat())
    elif change == "deadline":
        value["deadline_at"] = NOW.isoformat()
    elif change == "older_snapshot":
        value["created_at"] = (NOW + timedelta(seconds=1)).isoformat()
        value["updated_at"] = value["created_at"]
    else:
        assert change == "later_receipt"
        value["updated_at"] = (NOW + timedelta(seconds=1)).isoformat()
    changed = CompetitionCollectionRun.model_validate_json(json.dumps(value))
    with pytest.raises(ValueError):
        collection_payload(
            collected,
            changed,
            expected_base=collected.base,
            originals=originals,
            now=NOW,
        )


@pytest.mark.parametrize("change", ["missing_original", "changed_original", "base"])
def test_payload_requires_the_owner_read_original_and_expected_base(
    change: str,
) -> None:
    collected, run, originals = prepared()
    expected = collected.base
    if change == "missing_original":
        originals.clear()
    elif change == "changed_original":
        originals[run.report_id] += b" "
    else:
        expected = expected.model_copy(
            update={"limitations": (*expected.limitations, "Different expected base.")}
        )
    with pytest.raises(ValueError):
        collection_payload(
            collected, run, expected_base=expected, originals=originals, now=NOW
        )


def test_payload_does_not_accept_forged_nested_snapshot_hash() -> None:
    collected, run, originals = prepared()
    assert collected.discovery is not None
    forged = collected.model_copy(
        update={
            "discovery": collected.discovery.model_copy(
                update={"content_sha256": "f" * 64}
            )
        }
    )
    with pytest.raises(ValueError):
        collection_payload(
            forged, run, expected_base=collected.base, originals=originals, now=NOW
        )
